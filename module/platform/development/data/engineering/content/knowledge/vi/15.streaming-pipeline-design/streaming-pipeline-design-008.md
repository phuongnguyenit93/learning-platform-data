# Thiết kế sink có thể khử trùng hoặc ghi idempotent

Một pipeline streaming có thể đọc lại dữ liệu sau khi lỗi, gặp rebalance hoặc chạy replay lịch sử. Sink có thể đã ghi thành công nhưng phía gửi chưa nhận được xác nhận. Nếu việc gửi lại tạo thêm tác động, cùng một sự kiện có thể làm tăng tổng hai lần hoặc tạo hai bản ghi nghiệp vụ.

Thiết kế sink cần xác định danh tính của sự kiện, danh tính tác động và ranh giới ghi bền vững. Một bộ lọc trùng trong bộ nhớ hoặc một câu lệnh upsert chưa đủ để bảo đảm toàn bộ đường ghi có thể chạy lại an toàn.

Bài học trình bày các mẫu sink cho bảng sự kiện, aggregate, trạng thái mới nhất, file/lakehouse và API bên ngoài. Mã giả mô tả các yêu cầu nguyên tử và phục hồi; khi hiện thực phải ánh xạ sang giao thức, mức nhất quán và khả năng giao dịch của hệ thống cụ thể.

## 1. Phân biệt khử trùng và tính idempotent

### 1.1. Khử trùng nhận diện cùng một sự kiện hoặc thao tác

Khử trùng xác định một lần giao có đại diện cho công việc đã được xử lý không. Nếu cùng Event ID được giao ba lần, hệ thống có thể lưu một sự kiện logic và ghi nhận hai lần giao lại.

Điều kiện quan trọng là danh tính phải ổn định và đúng phạm vi. Hai giao dịch thật có cùng số tiền, khách hàng và timestamp không tự là bản sao.

### 1.2. Idempotent là thuộc tính của một tác động

Một thao tác idempotent có thể được áp dụng lại theo cùng danh tính/quy tắc mà không tạo thêm tác động nghiệp vụ ngoài kết quả đã định.

Ví dụ:

| Thao tác | Khi gửi lại cùng công việc |
|---|---|
| Ghi một sự kiện theo khóa duy nhất, cùng payload | Có thể giữ đúng một bản nếu sink cưỡng chế khóa và xử lý trùng phù hợp |
| Đặt một giá trị trạng thái có phiên bản | Có thể giữ đúng bản có thẩm quyền nếu kiểm tra phiên bản |
| `total = total + amount` | Tự nó sẽ tăng thêm mỗi lần thực hiện |
| Append một file tên ngẫu nhiên | Có thể tạo nhiều bản chứa cùng dữ liệu |
| Gọi API với mã thao tác được bên nhận nhận diện | Có thể an toàn trong phạm vi hợp đồng của API |

Một thao tác ghi đè theo khóa có thể idempotent với cùng giá trị nhưng vẫn làm sai nếu một bản cũ được ghi đè sau bản mới. Vì vậy, còn cần xét thứ tự và phiên bản.

### 1.3. Bảo đảm của engine có phạm vi

Engine có thể khôi phục state và tiến độ nguồn nhất quán. Một lệnh ghi vào database hoặc API độc lập vẫn có thể đã commit trước khi checkpoint của engine được xác nhận.

Không suy ra toàn bộ hệ thống có tác động đúng một lần chỉ từ một nhãn bảo đảm ở broker hoặc runtime. Cần theo đường đi tới nơi tác động được ghi bền vững.

Một thiết kế đầu cuối có thể chấp nhận giao nhận ít nhất một lần nhưng giữ tác động nghiệp vụ một lần nhờ danh tính và giao thức sink. Điều cần kiểm chứng là trạng thái cuối cùng sau các điểm lỗi, không chỉ số lần handler được gọi.

## 2. Bắt đầu từ tác động muốn bảo vệ

Trước khi chọn cách ghi, hãy viết rõ:

```text
Đơn vị công việc:
    sự kiện, snapshot, delta hay yêu cầu tác động ngoài?

Danh tính:
    trường nào giữ nguyên qua retry/replay?

Đích:
    khóa nào xác định một bản ghi hoặc kết quả?

Ràng buộc:
    chỉ một bản sự kiện, không tăng tổng lặp, không lùi revision...

Phục hồi:
    nếu commit đã xảy ra nhưng mất xác nhận thì làm gì?
```

Một sink có thể phục vụ nhiều tác động. Ghi sự kiện vào bảng raw và cộng vào tổng là hai tác động khác nhau. Nếu dùng một dấu “event đã xử lý” chung cho mọi bước, một bước thành công có thể khiến bước còn thiếu bị bỏ qua khi retry.

### 2.1. Ba khóa có thể cùng xuất hiện

| Loại khóa | Ví dụ | Vai trò |
|---|---|---|
| Danh tính sự kiện | `(source, event_id)` | Nhận diện cùng sự kiện logic |
| Khóa thực thể/aggregate | `(merchant_id, amount_unit)` | Nơi nhiều sự kiện cùng đóng góp |
| Danh tính tác động | `(effect_scope, source, event_id)` | Nhận diện công việc cụ thể tại một sink/phép tính |

`effect_scope` có thể là tên phép tính có ý nghĩa, như tổng thanh toán của merchant dưới định nghĩa đã công bố. Nó không nên tự đổi sau mỗi attempt, instance khởi động hoặc bản build nếu ý định nghiệp vụ vẫn là cùng một tác động.

Nếu công thức thật sự đổi và cần tính lại, phải có kế hoạch thay thế/điều chỉnh kết quả. Chỉ đổi scope để mọi sự kiện được cộng lại vào cùng bảng tổng cũ sẽ tạo cộng thừa.

### 2.2. Danh tính phải ổn định qua gửi lại

Không thêm `attempt`, thời điểm xử lý hoặc `replay_run_id` vào Event ID chỉ để mỗi lần gửi có một khóa mới. Các trường đó phục vụ vận hành, không biến cùng sự kiện thành một nghiệp vụ mới.

Vị trí nguồn hữu ích để truy vết, nhưng một sự kiện có thể được ghi lại ở offset hoặc file khác. Nếu mục tiêu là khử trùng sự kiện nghiệp vụ xuyên các lần ghi, cần danh tính phù hợp với phạm vi đó.

Ngược lại, một khóa thực thể như `order_id` có thể quá rộng. Một đơn hàng có thể có nhiều sự kiện thanh toán hợp lệ; dùng order ID làm khóa duy nhất của mọi thanh toán sẽ làm mất dữ liệu.

## 3. Bộ dữ liệu thực hành

Có tám lần giao từ `source = checkout`, tất cả thuộc merchant M1. Event ID duy nhất trong phạm vi nguồn này theo hợp đồng. Mọi số tiền dùng cùng một đơn vị giả định cho học tập, không gán tên loại tiền.

Nguồn phát các sự kiện thanh toán bất biến. Cùng Event ID phải giữ cùng nội dung nghiệp vụ; sửa dữ liệu cần đi qua hợp đồng điều chỉnh riêng.

| Lần giao | Event ID | Đơn hàng | `amount` | Ý nghĩa |
|---|---|---|---:|---|
| d1 | e201 | O1 | 100 | Sự kiện mới |
| d2 | e202 | O1 | 40 | Thanh toán khác hợp lệ của cùng O1 |
| d3 | e201 | O1 | 100 | Bản sao cùng nội dung của d1 |
| d4 | e203 | O2 | 60 | Sự kiện mới |
| d5 | e202 | O1 | 40 | Bản sao cùng nội dung của d2 |
| d6 | e204 | O3 | 30 | Sự kiện mới |
| d7 | e205 | O4 | 20 | Sự kiện mới |
| d8 | e203 | O2 | 65 | Cùng danh tính nhưng khác nội dung, là xung đột |

Chính sách bài tập giữ các sự kiện mới đã được chấp nhận, không tự thay payload bất biến khi gặp xung đột. d8 được cách ly và cần phân giải; nó không làm tăng hoặc sửa tổng tự động.

Kết quả theo hợp đồng ở thời điểm đó:

```text
5 sự kiện mới được chấp nhận
2 lần giao bản sao không tạo tác động thêm
1 xung đột cần xử lý

Số thanh toán được tính: 5
Tổng tiền: 100 + 40 + 60 + 30 + 20 = 250
```

Nếu cộng mọi lần giao kể cả d8, tổng là 455. Nếu chỉ bỏ d8 nhưng vẫn cộng hai bản sao, tổng là 390. Hai kết quả đều khác tác động mong muốn 250.

O1 có hai sự kiện hợp lệ e201 và e202. Sink chỉ cho một hàng trên `order_id` sẽ không thể biểu diễn đầy đủ chúng dưới mô hình bảng sự kiện đang xét.

## 4. Nhận diện bản sao và xung đột payload

### 4.1. Cùng khóa chưa đủ để coi là thành công đã có

Một kiểm tra trùng cần phân biệt:

```text
Không có danh tính trước đó:
    thử chấp nhận sự kiện mới theo ràng buộc nguyên tử

Có cùng danh tính, cùng nội dung nghiệp vụ:
    đã áp dụng hoặc đã lưu cùng sự kiện

Có cùng danh tính, khác nội dung nghiệp vụ:
    xung đột, không âm thầm bỏ qua hoặc ghi đè
```

Với d8, câu lệnh “insert nếu chưa có, nếu trùng thì coi thành công” mà không kiểm tra nội dung sẽ che một vấn đề dữ liệu. Tổng không tăng chưa có nghĩa hệ thống đã giải quyết xong xung đột.

### 4.2. So sánh phần payload có ý nghĩa

`attempt`, `observed_at` hoặc trace ID có thể khác giữa hai lần giao mà vẫn là cùng sự kiện. Cần xác định các trường nghiệp vụ phải bằng nhau, cùng cách chuẩn hóa kiểu dữ liệu, đơn vị và schema.

Có thể lưu fingerprint để tăng hiệu quả so sánh, nhưng phải có hợp đồng về nội dung được băm và cách xử lý phiên bản. Không băm toàn bộ envelope rồi mặc định mọi fingerprint khác nhau là sự kiện mới.

Danh tính không nên chỉ dựa vào một giá trị băm không có quy tắc kiểm chứng phù hợp. Ràng buộc khóa và dữ liệu đủ để phân giải xung đột vẫn là phần của thiết kế.

### 4.3. Thời điểm ghi không phải danh tính

Gán `created_at = now()` mới mỗi retry có thể khiến các hàng trông khác nhau dù cùng tác động. Nếu cột thời gian kích hoạt trigger hoặc luồng thay đổi phía sau, ghi lại nó còn có thể tạo thêm tác động ngoài ý muốn.

Có thể tách thời gian nghiệp vụ, thời gian chấp nhận lần đầu và thời gian quan sát mỗi lần giao. Log các attempt riêng thay vì làm thay đổi bản sự kiện chuẩn chỉ để đo retry.
## 5. Mẫu A: bảng sự kiện chuẩn có ràng buộc duy nhất

Một sink có thể lưu mỗi sự kiện logic một lần, rồi tính báo cáo từ bảng chuẩn đó. Ràng buộc duy nhất phải được nơi lưu trữ cưỡng chế, không chỉ kiểm tra trước bằng một truy vấn từ ứng dụng.

Schema SQL ở mức ý tưởng:

```sql
CREATE TABLE payment_events (
    source              VARCHAR(100) NOT NULL,
    event_id            VARCHAR(100) NOT NULL,
    merchant_id         VARCHAR(100) NOT NULL,
    order_id            VARCHAR(100) NOT NULL,
    amount_unit         VARCHAR(100) NOT NULL,
    amount              DECIMAL(20, 2) NOT NULL,
    payload_fingerprint VARCHAR(200) NOT NULL,
    PRIMARY KEY (source, event_id)
);
```

Kích thước trường, kiểu số và cú pháp phải phù hợp hệ quản trị cùng hợp đồng dữ liệu thực. Đây không phải đề xuất cấu hình chung cho mọi loại giao dịch.

### 5.1. Ràng buộc phải chịu được hai writer cùng lúc

Một trình tự không đủ an toàn:

```text
Writer A: kiểm tra chưa có e201
Writer B: kiểm tra chưa có e201
Writer A: insert e201
Writer B: insert e201
```

Nếu chỉ dựa vào hai lần kiểm tra, cả hai có thể cùng tin rằng đang tạo hàng mới. Cần unique constraint, thao tác tạo có điều kiện hoặc cơ chế nguyên tử tương đương ở đích.

Khi gặp khóa đã có, ứng dụng cần đọc/đối chiếu nội dung theo mức nhất quán phù hợp. Nếu cùng payload, trả kết quả đã có; nếu khác, xử lý xung đột. Cách bắt lỗi constraint và trạng thái transaction sau lỗi phụ thuộc hệ quản trị.

### 5.2. Tổng hợp từ bảng chuẩn tránh cộng mọi lần giao

Một truy vấn đối soát có thể là:

```sql
SELECT
    merchant_id,
    amount_unit,
    COUNT(*) AS payment_count,
    SUM(amount) AS amount_sum
FROM payment_events
GROUP BY merchant_id, amount_unit;
```

Với năm sự kiện được chấp nhận của bài, M1 có count 5 và sum 250. d8 không tự thay e203 vì mô hình sự kiện bất biến yêu cầu phân giải riêng.

Một bảng vật hóa hoặc mô hình SQL theo lô có thể tạo kết quả phục vụ từ tập chuẩn. Khi đó cần công bố độ mới: lưu sự kiện một lần chưa tự chứng minh bảng aggregate phụ trợ đã cập nhật tức thời.

Nếu lưu ở một hệ không hỗ trợ unique constraint theo cách trên, cần một thiết kế khác để tạo tập sự kiện chuẩn. Không chỉ tạo tên cột `event_id` rồi mặc định kho lưu trữ sẽ tự khử trùng.

## 6. Mẫu B: ledger khử trùng và cập nhật tổng trong cùng giao dịch

Nếu yêu cầu là cập nhật tổng tăng dần ngay khi nhận sự kiện, dấu “đã áp dụng” và tác động tổng phải được bảo vệ cùng nhau.

Có thể dùng một ledger với khóa:

```text
(effect_scope, source, event_id)
```

Ledger giữ đủ dữ liệu để xác nhận payload và trạng thái tác động. Bảng tổng dùng khóa `(merchant_id, amount_unit)`.

Một bảng sự kiện chuẩn có thể đồng thời đóng vai trò ledger nếu phạm vi và giao thức phù hợp. Không bắt buộc sao chép cùng dữ liệu vào nhiều bảng chỉ để có tên “dedup”.

### 6.1. Mã giả cho một giao dịch nguyên tử

```text
apply_payment(event):
    validate_identity_and_business_payload(event)
    effect_key = (stable_effect_scope, event.source, event.event_id)

    begin transaction

    inserted = insert_effect_if_absent_atomically(
        effect_key,
        event.business_payload_fingerprint,
        event.merchant_id,
        event.amount_unit,
        event.amount
    )

    if inserted:
        add_to_merchant_total_atomically(
            merchant_id = event.merchant_id,
            amount_unit = event.amount_unit,
            count_delta = 1,
            amount_delta = event.amount
        )
        result = APPLIED
    else:
        stored = read_authoritative_effect(effect_key)
        if same_business_payload(stored, event):
            result = ALREADY_APPLIED
        else:
            abort transaction
            return CONFLICT

    commit transaction
    return result
```

`insert_effect_if_absent_atomically` phải dựa trên ràng buộc tại đích chịu được cạnh tranh. `add_to_merchant_total_atomically` cần tạo/cập nhật tổng đúng khi chưa có hàng và khi nhiều sự kiện khác nhau cùng tới.

Hai thao tác phải thuộc cùng giao dịch có các bảo đảm cần thiết. Mã giả không thể được thay bằng hai lệnh ghi độc lập vào hai hệ không cùng giao dịch rồi vẫn giữ kết luận tương tự.

Mức isolation, xử lý tranh chấp và retry toàn giao dịch phải theo database sử dụng. Không tiếp tục dùng một transaction đã bị abort theo cách mà hệ quản trị không cho phép.

### 6.2. Không lưu marker thành công trước tác động ở ngoài giao dịch

Một thiết kế sai có thể làm:

```text
commit ledger: e204 đã xử lý
    -> lỗi trước khi tổng tăng 30
```

Lần đọc lại thấy marker và bỏ qua e204, nên tổng thiếu 30. Đảo thứ tự cũng không đủ:

```text
commit tổng tăng 30
    -> lỗi trước khi ledger được lưu
```

Lần đọc lại không thấy marker và tổng tăng thêm lần nữa. Giao dịch chung hoặc một giao thức khác có thể chứng minh tương đương là phần quyết định.

Một khóa phân tán riêng lẻ cũng chưa thay thế được điều này. Nếu khóa hết hạn trong khi writer cũ còn ghi, writer mới có thể bắt đầu. Cần xem cả quyền ghi, fencing và ranh giới dữ liệu được commit.

### 6.3. Phục hồi khi mất xác nhận commit

Một tình huống phụ độc lập với số lần giao gốc: trước e204, tổng đã là 200 với ba sự kiện e201, e202, e203. Giao dịch e204 đã commit, tổng lên 230, nhưng client mất kết nối trước khi biết kết quả.

Khi gửi lại e204:

- Ledger đã có đúng effect key và cùng payload.
- Không cộng thêm 30.
- Trả kết quả `ALREADY_APPLIED` theo giao thức.
- e205 sau đó bổ sung 20, đưa tổng tới 250.

Nếu cộng lại e204, tổng cuối có thể thành 280 và count thành 6 cho năm sự kiện, dù Event ID trong nguồn không đổi.

Khi kết quả commit chưa rõ, có thể tra cứu theo effect key hoặc retry an toàn dựa trên ràng buộc. Một lần đọc từ replica đang trễ không nhất thiết đủ để kết luận giao dịch trước không tồn tại. Dùng đường đọc và giao thức có mức nhất quán phù hợp; không bỏ unique constraint vì đã có một lần kiểm tra “chưa thấy”.

### 6.4. Bảng điểm lỗi của mẫu giao dịch

| Điểm lỗi | Trạng thái cần có để phục hồi đúng |
|---|---|
| Trước giao dịch | Chưa có tác động; có thể thử lại |
| Sau insert ledger nhưng trước commit | Ledger và tổng chưa được coi là hoàn tất độc lập |
| Sau update tổng nhưng giao dịch rollback | Cả dấu áp dụng và tác động bị rollback theo giao thức |
| Sau commit, trước xác nhận tới client | Retry cùng key trả kết quả đã áp dụng |
| Sau sink commit, trước source checkpoint/commit | Nguồn có thể giao lại; sink vẫn không áp dụng thêm |
| Cùng key nhưng payload khác | Không cộng hoặc ghi đè âm thầm; có bằng chứng xung đột |

Bảng giả định database và ứng dụng thực hiện đúng mức giao dịch/độ bền đã chọn. Nếu mô hình xác nhận cho phép mất một phần dữ liệu sau failover, cần tính điều đó vào bảo đảm đầu cuối; không suy ra độ bền chỉ từ việc thư viện trả về thành công.

### 6.5. Giới hạn của ledger cục bộ

Nếu cùng handler còn gọi API độc lập, commit ledger và tổng trong database không tự bao gồm API đó. Không trả một kết quả “mọi tác động đã xong” nếu chỉ một phần nằm trong giao dịch.

Có thể cần tách mỗi tác động, dùng outbox hoặc một bộ điều phối có trạng thái. Danh tính của từng công việc đích phải được giữ qua các lần gửi lại.

## 7. Mẫu C: cập nhật trạng thái mới nhất có revision

Bảng trạng thái có ngữ nghĩa khác bảng sự kiện. Nhiều sự kiện hợp lệ có thể cùng cập nhật một hàng thực thể.

Ví dụ độc lập, một thực thể S1 có các lần giao:

```text
revision 8: trạng thái mới
revision 7: trạng thái cũ đến sau
revision 8: bản sao cùng nội dung
revision 8: nội dung khác, cần phân giải
```

Một quy tắc cho ảnh trạng thái đầy đủ có thẩm quyền:

```text
incoming.revision > stored.revision:
    ghi toàn bộ snapshot mới theo điều kiện nguyên tử

incoming.revision == stored.revision:
    nếu cùng nội dung -> đã có
    nếu khác nội dung -> xung đột

incoming.revision < stored.revision:
    không cho bản cũ ghi đè trạng thái hiện tại
```

Điều kiện so sánh và cập nhật phải được cưỡng chế tại đích, không chỉ đọc revision rồi ghi vô điều kiện. Hai writer có thể cùng đọc bản cũ trước khi một bên ghi bản mới.

### 7.1. Upsert không tự có điều kiện phiên bản

Một upsert thường chỉ nói rằng tạo nếu chưa có hoặc cập nhật hàng đã có. Nếu cập nhật bằng mọi giá trị tới sau, revision 7 vẫn có thể làm lùi revision 8.

Cần xác định rõ key, điều kiện cập nhật, hành vi revision bằng nhau và payload được thay. Không ghép count mới với sum cũ từ hai snapshot khác nhau nếu các trường thuộc cùng một kết quả nhất quán.

### 7.2. Trạng thái mới nhất không thay mọi bước chuyển

Quy tắc giữ revision lớn nhất phù hợp khi snapshot chứa đủ trạng thái cần dùng. Nếu mỗi sự kiện là một bước bắt buộc và bước 8 cần kết quả bước 7, cần kiểm tra phiên bản kỳ vọng, giữ đệm hoặc phân giải khoảng trống.

Cũng không dùng quy tắc “timestamp cũ thì bỏ” để loại các thanh toán độc lập trong bộ dữ liệu. Một sự kiện thanh toán mới đến muộn vẫn có thể cần đóng góp vào tổng lịch sử.

### 7.3. Snapshot aggregate theo cửa sổ

Với tổng theo cửa sổ, khóa có thể gồm định nghĩa metric, các chiều nhóm, đơn vị và ranh giới cửa sổ. Mỗi snapshot mang giá trị đầy đủ cùng phiên bản có ý nghĩa.

Sink giữ bản có thẩm quyền mới nhất cho cùng khóa, không cộng các snapshot như delta. Một lần giao lại snapshot cũ không được làm lùi trạng thái đã hoàn tất hoặc kết quả đã đối soát.

Phiên bản cần được phục hồi nhất quán. Timestamp máy chạy hoặc một bộ đếm khởi tạo lại từ đầu sau lỗi chưa tự tạo thứ tự đúng giữa nhiều writer. Khi job đối soát và job trực tuyến cùng có thể ghi, cần giao thức quyền ghi/phiên bản được điều phối.
## 8. Mẫu D: ghi file hoặc bảng lakehouse có manifest/commit

### 8.1. Append file tên ngẫu nhiên dễ tạo bản sao

Một batch được ghi vào file F1, rồi tiến trình lỗi trước khi checkpoint xác nhận. Khi đọc lại, job ghi cùng dữ liệu vào F2 tên mới. Nếu cả hai file đều được bảng truy vấn nhìn thấy, dữ liệu bị lặp.

Dùng tên file xác định từ batch có thể hỗ trợ nhận diện retry, nhưng chưa đủ nếu ghi bị dở, hai writer cạnh tranh hoặc nội dung batch thay đổi giữa hai lần có cùng tên.

Một batch ID chỉ có ý nghĩa khi phạm vi đầu vào, nội dung và phiên bản phép tính của nó được xác định ổn định. Không chỉ lấy số batch cục bộ có thể quay về 0 sau khi tạo checkpoint mới rồi coi nó duy nhất vĩnh viễn.

### 8.2. Công bố một tập file qua ranh giới commit

Một mô hình ở mức trách nhiệm có thể là:

```text
ghi file vào vùng staging
    -> xác nhận file hoàn chỉnh và dữ liệu/checksum phù hợp
    -> commit một manifest hoặc snapshot có định danh batch
    -> reader chỉ đọc tập file đã được công bố
```

Khi retry, hệ thống kiểm tra batch đã commit chưa và xử lý theo định danh đó. File staging chưa được manifest tham chiếu không nên tự trở thành dữ liệu đang phục vụ.

Tính nguyên tử của thao tác công bố và hành vi ghi cạnh tranh phải do nền tảng/giao thức cung cấp. Không giả định mọi object store có phép rename thư mục nguyên tử như một filesystem cục bộ.

Có thể cần dọn file mồ côi sau lỗi, nhưng chỉ dọn khi biết chúng không được snapshot còn hiệu lực tham chiếu. Xóa tùy ý file nhìn giống staging có thể phá một lần commit đang hoàn tất.

### 8.3. Ranh giới batch và danh tính sự kiện khác nhau

Cơ chế commit batch có thể ngăn cùng batch retry được công bố hai lần. Nó chưa tự loại một sự kiện nghiệp vụ bị nguồn ghi ở hai batch khác nhau, như e201 và bản sao của nó.

Nếu cần tập sự kiện duy nhất, vẫn phải có khử trùng hoặc merge theo danh tính sự kiện với các bảo đảm phù hợp. Cũng cần xử lý xung đột payload, không chỉ giữ một hàng tùy ý.

### 8.4. MERGE và upsert cần hợp đồng cạnh tranh

Một phép merge theo Event ID có thể là phần của giải pháp. Tuy nhiên, không phải mọi bảng hoặc engine đều cưỡng chế unique key như database quan hệ.

Hai job cùng merge từ trạng thái ban đầu chưa có key có thể tạo kết quả khác tùy giao thức commit, mức isolation, cách phát hiện xung đột và điều kiện retry. Cần dùng khả năng được nền tảng hỗ trợ, giới hạn writer khi cần và kiểm chứng sau commit.

Dữ liệu đầu vào cho merge cũng cần được chuẩn hóa thành một quyết định trên mỗi key theo hợp đồng. Nếu một batch có hai hàng cùng key nhưng khác payload, không để lựa chọn ngẫu nhiên của engine quyết định sự kiện chuẩn.

### 8.5. Thay thế một phạm vi phải có dữ liệu đầy đủ cho phạm vi đó

Nếu replay chỉ đọc e204 và e205 rồi ghi đè toàn bộ tổng merchant M1 bằng 50, nó làm mất đóng góp 200 của các sự kiện khác. Một candidate thay thế phải đầy đủ cho khóa/phạm vi bị thay theo mốc đầu vào đã chốt.

Có thể tính lại một partition thời gian đầy đủ và công bố snapshot mới, hoặc hợp nhất sự kiện chuẩn rồi xây dựng lại tổng. Không cộng toàn bộ kết quả replay vào tổng cũ nếu nó chứa các sự kiện đã được tính.

Các mô hình SQL/Spark hoặc dbt phía sau nên đọc dữ liệu đã được công bố theo cùng giao thức, không quét cả file staging lẫn file chính rồi vô tình tính chồng.

## 9. Mẫu E: API bên ngoài và outbox

### 9.1. Khóa idempotency phải được bên nhận thực thi

Nếu API hỗ trợ idempotency key, cần biết:

- Key có phạm vi theo tài khoản, endpoint hay loại thao tác nào.
- Cùng key và cùng payload được trả kết quả ra sao.
- Cùng key nhưng payload khác bị xử lý thế nào.
- Key/kết quả được giữ bao lâu.
- Hành vi khi request đang chạy hoặc kết quả commit chưa rõ.

Gửi một header có tên `Idempotency-Key` không tạo ra bảo đảm nếu phía nhận không kiểm tra nó. Cũng không dùng key mới mỗi retry cho cùng ý định thao tác.

Nếu thời hạn ghi nhớ của API là hữu hạn, retry sau thời hạn có thể tạo tác động mới. Cần giới hạn thời gian retry, lưu sổ thao tác/tra cứu kết quả hoặc có cơ chế đối soát thích hợp.

### 9.2. Outbox gắn quyết định phát với giao dịch nguồn

Một giao dịch database có thể ghi dữ liệu nghiệp vụ và một hàng outbox chứa công việc cần gửi. Publisher đọc outbox và gửi tới đích với danh tính ổn định.

Outbox giúp không mất quyết định gửi khi lỗi xảy ra giữa commit dữ liệu và gọi đích. Nó không tự làm đích chỉ nhận một lần:

```text
publisher gửi thành công
    -> lỗi trước khi đánh dấu outbox đã gửi
    -> publisher gửi lại sau khôi phục
```

Vì vậy, bên nhận vẫn cần lũy đẳng/khử trùng hoặc một giao thức tương đương. Dấu “đã gửi” không phải bằng chứng chắc chắn bên nhận đã hoàn tất tác động nghiệp vụ nếu hai bên có các bước xác nhận khác nhau.

### 9.3. Inbox hoặc ledger ở bên nhận

Một bên nhận có thể dùng bảng inbox/ledger theo Message ID và cập nhật dữ liệu nghiệp vụ trong cùng giao dịch. Đây là cùng nguyên tắc ở mẫu B, áp dụng tại ranh giới tiếp nhận.

Nếu bên nhận đánh dấu inbox rồi gọi một hệ thứ ba độc lập, ranh giới tác động lại mở rộng. Không dùng một chuỗi bảng “đã nhận” để che việc chưa có bảo đảm cho tác động cuối cùng.

### 9.4. Khi không có idempotency hoặc tra cứu kết quả

Nếu tác động ngoài không hỗ trợ nhận diện và không thể biết request trước đã thành công, không thể chỉ dùng retry tự động để chứng minh tác động đúng một lần.

Có thể cần thiết kế lại giao thức, thêm bộ điều phối có quyền tra cứu, hạn chế tự động khi kết quả chưa rõ hoặc đối soát thủ công theo hợp đồng. Cần diễn đạt giới hạn thật của sink thay vì hứa hẹn dựa trên trạng thái của producer.

## 10. Quản lý thời hạn giữ danh tính

### 10.1. Dedup có thời hạn thì bảo vệ có thời hạn

Một tình huống học tập, toàn bộ thời điểm thuộc **2026-05-01/02 UTC**:

```text
2026-05-01 10:00:00: e204 lần đầu được chấp nhận
Thời hạn ledger: 24 giờ từ lần chấp nhận đầu, không gia hạn
2026-05-02 10:00:00: đạt hạn
2026-05-02 10:01:00: replay e204
```

Nếu marker đã hết hiệu lực và không còn lớp bảo vệ khác, lần replay có thể được coi là mới. Ghi tổng bằng phép cộng lúc đó có thể cộng lại 30.

Một state dedup trực tuyến ngắn hạn có thể đủ cho retry thông thường nhưng không đủ cho replay lịch sử dài. Cần khớp thời hạn với phạm vi trùng có thể xảy ra hoặc giữ danh tính dài hạn ở tập sự kiện chuẩn/sink.

Nếu dùng ledger có các trạng thái đang chạy/chưa rõ, không chỉ xóa chúng theo TTL rồi giả định chưa có tác động. Phần tác động bên ngoài có thể đã tồn tại và cần đối soát trước khi quyết định chạy lại.

### 10.2. Tăng thời hạn không lấy lại marker đã mất

Đổi từ 24 giờ lên bảy ngày không tự khôi phục các danh tính đã bị dọn trong sáu ngày trước đó. Cần kế hoạch chuyển tiếp, tái dựng hoặc giới hạn phạm vi replay.

Ngược lại, giảm thời hạn là thay đổi bảo đảm nghiệp vụ, không chỉ giảm bộ nhớ. Cần biết bản sao sau hạn đi đâu và có thể tạo tác động nào.

### 10.3. Danh tính tác động khi thay định nghĩa phép tính

Nếu một chỉ số mới cần tính lại toàn bộ lịch sử, có thể dùng một bảng kết quả hoặc scope mới với state sạch rồi công bố thay thế có kiểm chứng. Không tái sử dụng tổng cũ và chỉ tạo effect key mới để cộng tất cả lần nữa.

Nếu sửa một sự kiện đã áp dụng, cần sự kiện điều chỉnh hoặc giao thức thay thế có thể truy vết. Dùng cùng ID với payload khác trong mô hình bất biến là xung đột, không phải lối tắt cập nhật.

## 11. Phối hợp source progress, checkpoint và sink

Một thông điệp đã được đọc chưa có nghĩa tác động đã bền vững. Nếu commit nguồn trước khi sink được bảo vệ, lỗi ở giữa có thể làm mất tác động. Nếu ghi sink trước rồi chưa commit nguồn, đọc lại có thể xảy ra và sink cần xử lý lại an toàn.

Với stateful engine, checkpoint còn cần gắn state và đầu ra theo giao thức. Khi runtime cung cấp sink giao dịch/commit theo checkpoint, cần dùng đúng vòng đời và các giới hạn của nó.

Nếu sink không tham gia được, có thể dựa vào idempotency ở đích để chấp nhận phát lại. Khi đó phải giữ danh tính, thời hạn và logic so sánh đúng qua khôi phục.

### 11.1. Xử lý song song phải có ranh giới tiến độ liên tiếp

Ví dụ độc lập, offset 100 đã hoàn tất, 101 còn chưa bền vững và 102 đã hoàn tất. Theo quy ước offset tiếp theo cần đọc, không commit 103 chỉ vì bản cao nhất đã xong.

Nếu mọi phần trước 100 đã được bảo vệ, frontier an toàn là 101 cho tới khi phần đó hoàn tất. Offset 102 có thể được đọc lại; sink cần chịu được điều đó.

Không dùng map `seen` trong RAM để bảo vệ những lần giao lại sau khi tiến trình chết. Nếu state dedup do engine quản lý, nó vẫn cần ranh giới checkpoint phù hợp với tác động sink; nếu không, một bên có thể nhớ sự kiện trong khi bên kia chưa có tác động hoặc ngược lại.

### 11.2. Rebalance và writer cũ

Consumer mất quyền có thể còn request đang chạy. Cùng một event ID giúp ngăn tác động lặp, nhưng hai sự kiện khác nhau hoàn tất đảo thứ tự vẫn có thể làm lùi trạng thái nếu sink không kiểm tra revision.

Có thể cần fencing/epoch quyền ghi khi hai task không được phép đồng thời tác động cùng state. Token phải được cơ chế có thẩm quyền và sink thực thi; một biến số trong log không chặn request cũ.

Fencing, khử trùng và điều kiện phiên bản giải quyết các rủi ro khác nhau. Một sink tổng hợp có thể cần nhiều hơn một lớp tùy mô hình.
## 12. Kiểm chứng theo điểm lỗi và cạnh tranh ghi

Một bài kiểm chứng có giá trị cần gây được lỗi ở ranh giới mà bảo đảm dựa vào, rồi kiểm tra dữ liệu cuối cùng sau phục hồi. Chạy handler hai lần liên tiếp trong cùng process chỉ bao phủ một phần nhỏ các tình huống.

| Tình huống cần diễn tập | Bằng chứng cần đối chiếu |
|---|---|
| Cùng sự kiện được giao liên tiếp | Một tác động, trạng thái trả về phù hợp |
| Hai writer cùng gửi một effect key | Ràng buộc nguyên tử ngăn hai lần áp dụng |
| Cùng key nhưng payload khác | Có xung đột được ghi nhận, không âm thầm thành công |
| Lỗi trước commit | Không có marker thành công tách rời tác động |
| Commit thành công nhưng mất xác nhận | Retry cùng key không tạo thêm tác động |
| Sink thành công rồi source chưa checkpoint | Đọc lại không tăng hoặc mất dữ liệu |
| Snapshot cũ tới sau snapshot mới | Không lùi revision hoặc trạng thái |
| Replay sau thời hạn dedup | Hành vi đúng phạm vi bảo vệ đã công bố |
| Batch/file được ghi nhưng chưa công bố | Reader không đọc dữ liệu dở hoặc cả hai bản retry |
| Outbox gửi thành công rồi chưa đánh dấu | Bên nhận không áp dụng lại tác động |

Với bộ dữ liệu gốc, kết quả cần là năm sự kiện đã áp dụng, hai bản sao và một xung đột. Merchant M1 có count 5 và sum 250. Các tình huống lỗi bổ sung không làm tăng số sự kiện nghiệp vụ kỳ vọng.

Nếu kiểm tra cả nhiều writer, cần thật sự tạo thời điểm cạnh tranh, không chỉ cho writer B chạy sau khi A đã hoàn tất. Cũng cần chạy qua đường xác nhận/đọc đúng mức nhất quán mà ứng dụng sẽ dùng.

Các kiểm chứng trên là đề xuất cho môi trường phát triển. Bài không báo cáo rằng database, API hoặc sink cụ thể đã được chạy hay đã đạt các bảo đảm đó.

### 12.1. Kiểm tra tính đầy đủ và tính duy nhất riêng

Một bảng chỉ có unique key vẫn có thể thiếu nhiều sự kiện. Một bảng có đủ số hàng vẫn có thể chứa nhầm payload hoặc hai lỗi bù trừ số học.

Cần đối chiếu tập danh tính nguồn, tập đã chấp nhận, tập xung đột và đầu ra. Tổng tiền là một kiểm tra hữu ích nhưng không thay so sánh theo danh tính và nội dung.

Với bài tập:

```text
8 lần giao
    = 5 lần chấp nhận sự kiện mới
    + 2 lần giao bản sao
    + 1 lần giao xung đột
```

Đây là phân loại hành động theo lần giao trong phạm vi đã nêu. Một hệ thống thực có thể còn lỗi schema, công việc đang chờ hoặc kết quả chưa rõ; chúng phải có trạng thái riêng nếu chưa thể xếp vào kết quả cuối cùng.

### 12.2. Đối soát aggregate với ledger hoặc tập sự kiện chuẩn

Nếu bảng tổng được tạo bằng mẫu giao dịch, có thể định kỳ so với tổng từ ledger/tập sự kiện đã áp dụng trong cùng scope. Chênh lệch cần giải thích theo phạm vi dữ liệu, đơn vị, công thức và mốc chốt.

Không cộng ledger của mọi effect scope để suy ra một metric. Một sự kiện có thể hợp lệ đóng góp vào nhiều phép tính khác nhau; các scope đó không phải bản sao cần bỏ tùy ý.

Nếu ledger chỉ lưu fingerprint và không đủ trường để tái tính tổng, cần nguồn dữ liệu chuẩn khác có thể đối chiếu. Thiết kế lưu trữ nên biết nó sẽ chứng minh và khôi phục điều gì.

Các mô hình SQL, Spark hoặc dbt ở kho dữ liệu có thể thực hiện kiểm tra khóa, xung đột và tổng hợp đối soát. Cần dùng cùng định nghĩa sự kiện và đơn vị với sink trực tuyến, đồng thời giữ lineage để tìm được lần ghi gây khác biệt.

## 13. Quan sát sink theo tác động

| Nhóm | Ví dụ dữ liệu theo dõi | Ý nghĩa |
|---|---|---|
| Lưu lượng | Lần giao, sự kiện mới, effect key | Phân biệt vận chuyển và tác động nghiệp vụ |
| Kết quả | Applied, already applied, conflict, pending, uncertain | Biết công việc nào đã được giải quyết |
| Giao dịch | Commit, rollback, retry cạnh tranh, thời gian chờ | Phát hiện nút thắt hoặc lỗi ở ranh giới nguyên tử |
| Phiên bản | Snapshot cũ bị từ chối, revision bằng nhau khác payload | Phát hiện sai thứ tự hoặc xung đột writer |
| Thời hạn | Tuổi ledger, marker sắp hết hạn, replay ngoài phạm vi | Đánh giá khoảng bảo vệ thực tế |
| Đầu ra file | Batch đã commit, file mồ côi, snapshot đang phục vụ | Tránh đọc staging hoặc công bố hai lần |
| API | Mã thao tác, kết quả chưa rõ, thời hạn idempotency | Điều phối retry và đối soát |
| Chất lượng | Tập ID thiếu/thừa, tổng theo khóa, xung đột chưa xử lý | Chứng minh dữ liệu cuối đúng hợp đồng |

Nếu tỷ lệ `ALREADY_APPLIED` tăng sau rebalance, đó có thể là giao lại được bảo vệ đúng. Cần xem nguyên nhân và tải tăng, nhưng không mặc định mỗi bản giao lại là lỗi dữ liệu.

Ngược lại, không ghi `APPLIED` ngay khi bắt đầu request. Chỉ ghi trạng thái đã áp dụng khi có bằng chứng theo giao thức; nếu mất xác nhận, lưu `UNCERTAIN` hoặc trạng thái tương đương để tra cứu/đối soát.

Không đưa Event ID không giới hạn hoặc payload vào nhãn metric. Dùng log/tracing có kiểm soát, effect key và tham chiếu nguồn để điều tra từng trường hợp mà không làm hệ thống quan sát quá tải hoặc lộ dữ liệu.

### 13.1. Giới hạn tải và chi phí danh tính

Ledger và unique index có chi phí lưu, ghi và tranh chấp. Một aggregate merchant rất nóng có thể làm nhiều giao dịch cùng chờ một hàng tổng, dù mỗi Event ID khác nhau.

Có thể cân nhắc chia phần aggregate theo một cấu trúc có thể hợp nhất, batching hoặc xây dựng kết quả từ bảng sự kiện chuẩn. Mọi thay đổi vẫn phải bảo vệ danh tính và tránh tính chồng các phần.

Không tăng tốc bằng cách bỏ unique constraint hoặc tách marker khỏi giao dịch mà không thay bằng một giao thức khác có thể chứng minh được. Throughput cao hơn không bù được một tổng sai sau lỗi.

Ledger có thể chứa dữ liệu nhạy cảm và tham chiếu tới raw. Cần quyền tối thiểu, mã hóa phù hợp, thời hạn lưu và khả năng phục hồi tương ứng với vai trò của nó.

## 14. Runbook khi nghi ngờ sink bị lặp hoặc thiếu

1. **Khoanh phạm vi.** Xác định effect scope, sink, khoảng nguồn, phiên bản logic và các khóa có dấu hiệu sai.
2. **Giữ bằng chứng.** Giữ ledger, snapshot, log commit, effect key và các thao tác có kết quả chưa rõ. Không xóa marker để thử lại mù.
3. **Xác định ranh giới lỗi.** Phân biệt giao lại nguồn, cạnh tranh writer, mất xác nhận, TTL hết hạn, payload xung đột hay công bố batch trùng.
4. **Đối soát theo danh tính.** So tập sự kiện chuẩn và tập tác động, rồi kiểm tra count/sum hoặc revision theo khóa.
5. **Chọn cách sửa có thẩm quyền.** Có thể tái tính vào staging rồi thay phạm vi đầy đủ, hoặc tạo điều chỉnh có định danh; phối hợp với writer đang sống.
6. **Công bố và kiểm chứng.** Ngăn bản cũ ghi đè, xác nhận kết quả đích và giữ liên kết tới lần sửa.
7. **Cập nhật kiểm chứng.** Thêm đúng điểm lỗi đã gặp vào diễn tập phát triển và quan sát vận hành.

Nếu phát hiện marker và tác động không khớp vì thiết kế cũ không nguyên tử, không chỉ xóa marker hoặc cộng thêm số tiền dự đoán. Cần biết tác động nào thực sự đã có trước khi quyết định chạy lại.

Nếu một xung đột cùng ID được xác nhận là dữ liệu nguồn cần sửa, thực hiện theo mô hình điều chỉnh/phiên bản đã chọn. Không thay payload bất biến âm thầm vì các bản sao cũ vẫn có thể quay lại và tạo thêm xung đột.

## 15. Bài tập tự thực hành

Dùng tám lần giao ở mục 3. Các ví dụ revision, TTL và lỗi giao dịch là tình huống độc lập, không cộng chúng vào dữ liệu gốc nếu câu hỏi không yêu cầu.

### Bài 1: Đếm sự kiện và tác động

Phân loại d1–d8 thành mới, bản sao và xung đột. Tính count/sum mong muốn. Vì sao không dùng order ID làm khóa duy nhất cho bảng sự kiện thanh toán của bài?

### Bài 2: Check-then-insert

Hai writer cùng kiểm tra chưa có e201 rồi cùng insert. Điều gì phải được nơi lưu trữ cưỡng chế để không tạo hai hàng? Nếu một writer gặp khóa đã tồn tại, nó còn phải kiểm tra điều gì ngoài việc trả thành công?

### Bài 3: Marker và tổng tách giao dịch

So sánh hai lỗi: marker commit trước rồi tổng chưa tăng; tổng tăng trước rồi marker chưa commit. Mỗi lỗi có thể làm thiếu hay thừa sau retry như thế nào? Nêu ranh giới cần bảo vệ.

### Bài 4: Commit mất xác nhận

Trong ví dụ phụ, tổng trước e204 là 200. Giao dịch e204 commit nhưng client timeout; sau đó e204 được gửi lại và e205 được xử lý. Tính tổng/count đúng của tập năm sự kiện, rồi nêu kết quả nếu e204 bị cộng lại một lần.

### Bài 5: Snapshot trạng thái

Sink đã có revision 8. Nó nhận revision 7, rồi revision 8 cùng payload, rồi revision 8 khác payload. Nêu hành động cho từng trường hợp theo mô hình ảnh trạng thái đầy đủ. Upsert vô điều kiện có đủ không?

### Bài 6: File và batch

Một batch đã ghi file staging nhưng chưa có manifest commit thì job lỗi. Reader có nên quét file staging như dữ liệu chính không? Cơ chế commit batch có tự loại cùng Event ID xuất hiện trong hai batch khác nhau không?

### Bài 7: Outbox và API

Publisher gửi API thành công rồi chết trước khi đánh dấu outbox. Sau phục hồi nó gửi lại. Vì sao chỉ có outbox chưa đủ để chứng minh tác động một lần? Cần hỏi gì về hợp đồng idempotency của API?

### Bài 8: Thời hạn ledger

Marker e204 được giữ 24 giờ cố định từ 2026-05-01 10:00 UTC. Replay tới lúc 2026-05-02 10:01 UTC. Nếu không có lớp bảo vệ khác, điều gì có thể xảy ra? Tăng TTL sau khi marker đã mất có tự sửa được khoảng lịch sử không?

### Bài 9: Định danh scope

Một bản build mới không đổi ý nghĩa metric nhưng tự đổi `effect_scope`, rồi đọc lại toàn bộ lịch sử và cộng vào cùng bảng tổng cũ. Vì sao số build không nên tự trở thành danh tính tác động mới? Nếu cần đổi công thức metric thật sự, cần một kế hoạch nào?
## 16. Tự đối chiếu

**Bài 1.** d1, d2, d4, d6, d7 là sự kiện mới; d3 và d5 là bản sao; d8 là xung đột. Count bằng 5, sum bằng 250. O1 có e201 và e202 đều hợp lệ, nên chỉ giữ một hàng cho O1 sẽ mất một sự kiện thanh toán.

**Bài 2.** Cần ràng buộc duy nhất hoặc thao tác tạo có điều kiện nguyên tử chịu được cạnh tranh. Khi khóa đã có, cần xác nhận cùng nội dung nghiệp vụ theo hợp đồng. Cùng ID nhưng khác payload không tự là một lần thành công đã có.

**Bài 3.** Marker đã commit nhưng tác động chưa có làm retry bị bỏ qua và gây thiếu. Tác động đã commit nhưng marker chưa có làm retry áp dụng thêm và gây thừa. Hai phần cần cùng giao dịch hoặc một giao thức phục hồi có thể chứng minh hiệu quả tương đương.

**Bài 4.** Retry e204 thấy tác động đã áp dụng nên không cộng thêm; sau e205, count 5 và sum 250. Nếu e204 bị áp dụng thêm, count có thể thành 6 và sum 280 cho cùng tập năm sự kiện. Mất xác nhận không chứng minh commit chưa xảy ra.

**Bài 5.** Revision 7 không được ghi đè 8. Revision 8 cùng nội dung là đã có; revision 8 khác nội dung là xung đột. Upsert vô điều kiện không đủ vì nó có thể ghi bản cũ hoặc nội dung xung đột. Điều kiện phải được cưỡng chế nguyên tử tại đích và phù hợp mô hình snapshot.

**Bài 6.** Reader chỉ nên đọc tập dữ liệu đã được công bố theo giao thức; không tự coi staging là chính. Commit batch ngăn một số lần công bố lặp của cùng batch, nhưng không tự khử trùng sự kiện nghiệp vụ có mặt trong hai batch khác nhau. Cần danh tính sự kiện hoặc phép hợp nhất phù hợp.

**Bài 7.** Outbox giữ quyết định cần gửi nhưng publisher vẫn có thể gửi lại sau khi kết quả đã thành công. Cần biết API có thực thi key ổn định, phạm vi key, thời hạn giữ, xử lý cùng key khác payload và khả năng tra cứu kết quả chưa rõ ra sao. Đổi key mỗi retry sẽ làm mất bảo vệ cho cùng tác động.

**Bài 8.** Lần replay nằm ngoài hạn marker nên có thể bị coi là mới và cộng thêm 30. Tăng TTL không tự lấy lại marker đã bị xóa. Cần nguồn danh tính dài hạn, tái dựng có kiểm soát hoặc phạm vi replay/đối soát được bảo vệ bởi lớp khác.

**Bài 9.** Cùng ý định tác động không trở thành nghiệp vụ mới chỉ vì mã được build lại. Scope mới có thể làm toàn bộ lịch sử vượt kiểm tra và cộng lại vào tổng cũ. Nếu định nghĩa metric đổi thật, có thể tính vào state/đích mới rồi công bố thay thế theo phạm vi đầy đủ, hoặc tạo điều chỉnh có định danh và bằng chứng, thay vì cộng mù lịch sử.

## 17. Những quyết định cần ghi trong hợp đồng sink

Một hợp đồng sink cần xác định công việc đang ghi là sự kiện, trạng thái, snapshot hay delta; danh tính nào ổn định qua retry; ràng buộc nào được nơi lưu trữ cưỡng chế; và đầu ra nào đã bền vững khi client mất xác nhận.

Tiếp đó là phạm vi giao dịch, cách xử lý payload xung đột, phiên bản cũ, writer hết quyền và thời hạn giữ danh tính. Đối với file/lakehouse cần giao thức công bố tập dữ liệu; đối với API cần hiểu đúng bảo đảm của bên nhận. Đường phục hồi phải gắn các quyết định đó với source progress và checkpoint.

Trong bộ dữ liệu, năm sự kiện tạo tổng 250 dù có hai bản sao và một xung đột. Kết quả đó không đến chỉ từ tên gọi “upsert” hay “exactly once”, mà từ danh tính đúng, ranh giới ghi được bảo vệ và khả năng giải thích mọi lần giao sau lỗi.