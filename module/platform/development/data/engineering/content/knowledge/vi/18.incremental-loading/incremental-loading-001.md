# Xác định khóa thay đổi, watermark và phạm vi dữ liệu cần xử lý

Tải tăng dần chỉ xử lý phần dữ liệu cần thiết thay vì dựng lại toàn bộ bảng sau mỗi lần chạy. Lợi ích này chỉ đáng tin khi pipeline xác định được thay đổi nào mới xuất hiện, đầu ra nào chịu ảnh hưởng và mốc nào đã được bảo vệ để tiếp tục sau lỗi.

Một cột `updated_at` hoặc một câu lệnh MERGE chưa tự tạo ra cơ chế tải tăng dần đúng. Nếu nguồn có bản ghi đến muộn, nhiều hàng cùng timestamp, cập nhật hồi tố hoặc xóa vật lý, bộ lọc đơn giản có thể bỏ sót dữ liệu. Nếu tiến độ được lưu trước tác động đích, lần khởi động lại có thể không còn đọc những thay đổi bị thiếu.

Bài học trình bày cách phân biệt các loại khóa và mốc tiến độ, chốt khoảng đọc hữu hạn và suy ra phạm vi cần cập nhật. Dữ liệu và SQL là ví dụ học tập, không phải kết quả đã thực thi trên một công cụ cụ thể.

## 1. Trả lời ba câu hỏi trước khi viết bộ lọc

```text
Nhận diện thay đổi:
    điều gì giúp biết bản ghi nguồn nào chưa được giải quyết?

Nhận diện tác động:
    thay đổi đó thuộc thực thể nào và mới/cũ ra sao?

Nhận diện phạm vi tính lại:
    những hàng, nhóm, khoảng thời gian hoặc bảng phụ thuộc nào phải sửa?
```

Ba câu hỏi có thể dùng những trường khác nhau. Một change ID nhận diện lần ghi trong log; order ID nhận diện hàng đích; business version quyết định ảnh trạng thái có thẩm quyền; ngày tạo đơn quyết định nhóm báo cáo bị ảnh hưởng.

Không dùng một trường tiện có sẵn để thay toàn bộ các vai trò. Offset cao không tự làm phiên bản nghiệp vụ cũ trở thành mới, còn ngày nghiệp vụ cũ không có nghĩa thay đổi đã được xử lý trước đây.

## 2. Các loại khóa cần ghi rõ

| Loại khóa | Mục đích | Ví dụ |
|---|---|---|
| Khóa thực thể đích | Xác định hàng cần cập nhật | `(source, order_id)` |
| Danh tính thay đổi/lần ghi | Nhận diện phần log hoặc công việc đã thấy | Change ID, địa chỉ topic/partition/offset |
| Khóa thứ tự trích xuất | Sắp xếp và tiếp tục đọc trong phạm vi nguồn | Change sequence hoặc một cursor có hợp đồng |
| Version nghiệp vụ | Phân biệt bản sửa mới/cũ của cùng thực thể | `order_version` tăng theo order |
| Khóa nhóm/partition phục vụ | Xác định vùng kết quả cần tính lại | Ngày tạo đơn, merchant hoặc cửa sổ metric |

### 2.1. Khóa thực thể không tự là khóa tăng dần

Một ID đơn hàng có thể ổn định trong nhiều tháng trong khi trạng thái của nó đổi nhiều lần. Chỉ đọc `order_id > last_id` thường chỉ phù hợp một phạm vi dữ liệu append có bảo đảm riêng; nó không phát hiện cập nhật của đơn cũ.

Ngược lại, một change sequence mới có thể trỏ tới order ID đã tồn tại. Đây là lý do log thay đổi và bảng trạng thái hiện tại có grain khác nhau.

### 2.2. Version chỉ so trong miền được xác định

Version của O1 so với version trước của O1, không dùng nó để xếp thứ tự O1 và O2. Nếu version tăng theo một change key có hiệu lực thay vì toàn order, khóa so sánh phải theo đúng mô hình đó.

Một lần replay có thể tạo địa chỉ log mới nhưng vẫn mang version nghiệp vụ cũ. Tiến độ trích xuất vẫn đi qua lần ghi đó; tác động đích có thể được bỏ vì không còn mới.

### 2.3. Namespace và tính ổn định

Nếu ID chỉ duy nhất trong nguồn/tenant, giữ namespace trong key. Nếu key được serialize khác nhau giữa các hệ hoặc có null, cần chuẩn hóa theo hợp đồng trước khi merge.

Không sinh một business ID mới cho mỗi lần retry. Metadata attempt/run ID phục vụ quan sát, không biến cùng thực thể hoặc cùng thay đổi thành một nghiệp vụ mới.

## 3. Watermark trong tải tăng dần là mốc nào?

### 3.1. Mốc tiến độ đã xác nhận

Trong bài, watermark trích xuất là một mốc có thể dùng để xác định phần nguồn đã được giải quyết theo giao thức. Để tránh nhập nhằng, ví dụ log dùng tên `committed_next_seq`: vị trí tiếp theo cần đọc sau phần đã xác nhận.

```text
committed_next_seq = 101
```

Nghĩa là lần chạy kế tiếp bắt đầu từ sequence 101 theo hợp đồng log của ví dụ. Nó không có nghĩa sự kiện mới nhất xảy ra lúc 101 hoặc version của mọi order là 101.

Một hệ thống khác có thể lưu “sequence cuối đã xử lý” thay vì “sequence tiếp theo”. Cả hai cách đều dùng được nếu nhất quán; không trộn điều kiện `>` của quy ước này với `>=` của quy ước kia.

### 3.2. Tách mốc dưới, mốc trên và cursor phân trang

Một lần chạy hữu hạn thường có:

```text
L: điểm bắt đầu từ tiến độ đã xác nhận của lần trước
U: giới hạn trên được chốt cho lần chạy hiện tại
P: cursor nội bộ khi phân trang trong [L, U)
```

U không tự là mốc đã commit. Việc đã đọc một page cũng chưa tự có nghĩa mọi tác động của page đã bền vững. Có thể cần sổ run hoặc checkpoint riêng để mô tả phần đang chạy.

Giữ U cố định giúp biết lần chạy kết thúc ở đâu. Nếu liên tục kéo U theo đầu nguồn đang tăng, một công việc có thể không bao giờ đạt trạng thái hoàn tất dù vẫn xử lý được dữ liệu.

### 3.3. Không đồng nhất với watermark event time

Watermark của một operator streaming thường biểu diễn tiến độ event time để phát/dọn state theo chính sách. Watermark trích xuất trong bài xác định phần nguồn đã tải hoặc giải quyết.

Một pipeline có thể có cả hai, nhưng chúng không có cùng đơn vị hay bảo đảm. Không dùng mốc event time đã đóng cửa sổ để kết luận mọi thay đổi nguồn tới offset nào đó đã được ghi đích, hoặc dùng offset để suy một độ trễ thời gian mà chưa có dữ kiện.

## 4. Điều kiện nguồn quyết định cách chọn cursor

Trước khi chọn trường, cần biết nguồn là bảng hiện tại, change log bất biến, file manifest hay API phân trang. Các nguồn này không có cùng khả năng.

| Nguồn/khả năng | Điều phải xác nhận |
|---|---|
| Log thay đổi | Vị trí nào ổn định, cách biết prefix đã hoàn tất, thời hạn lưu |
| Bảng hiện tại có updated_at | Khi nào timestamp cập nhật, có đổi cho mọi sửa, ảnh hưởng commit muộn |
| Snapshot nhất quán | Cách giữ cùng snapshot qua nhiều page hoặc nhiều truy vấn |
| File/object mới | Manifest, tính hoàn chỉnh, thay thế file và danh tính nội dung |
| API cursor | Cursor còn hiệu lực bao lâu, ổn định qua thay đổi dữ liệu hay không |
| Xóa | Có tombstone/delete event, soft delete hay cần đối soát tập khóa |

Một sequence được cấp trước commit không mặc định là thứ tự commit nhìn thấy được. Một khóa tự tăng chỉ tăng về số học chưa đủ để đảm bảo sau này không có hàng sequence thấp xuất hiện khi checkpoint đã vượt nó.

Một timestamp ứng dụng cũng chưa chắc phản ánh commit order hoặc thời điểm dữ liệu đọc được. Cần kiểm tra ngữ nghĩa của nguồn, không chọn cursor chỉ vì nó có thể sắp xếp.

## 5. Bộ dữ liệu thực hành: log thay đổi đã có bảo đảm

Nguồn giả định có một log bất biến của `checkout`. `change_seq` là vị trí nguồn. Bài cho bảo đảm: end position được nguồn xác nhận đánh dấu một prefix ổn định, không có thay đổi sequence thấp hơn end xuất hiện muộn sau đó. Bảo đảm này là dữ kiện của mô hình, không suy ra cho mọi cột tự tăng ở database thật.

Mọi ngày trong bảng là ngày UTC năm 2026. `amount` dùng cùng đơn vị số tiền giả định, không gán loại tiền. Upsert là ảnh giá trị thay thế; version tăng theo order. Giữ marker version khi xóa.

### 5.1. State đích trước lần chạy

| Order | Version | Created date | Status | Amount |
|---|---:|---|---|---:|
| O1 | 1 | 2026-05-01 | PAID | 100 |
| O2 | 1 | 2026-05-01 | PAID | 80 |

Tiến độ đích đã xác nhận tương ứng với `committed_next_seq = 101`. Tổng amount của các đơn PAID trước lần chạy là 180.

Không có O3 hoặc O4 trong state khởi đầu của bài. Không tự thêm lịch sử khác vào phạm vi.

### 5.2. Thay đổi trong log

| Seq | Order | Version | Op | Created date | Status sau thay đổi | Amount |
|---:|---|---:|---|---|---|---:|
| 101 | O1 | 2 | upsert | 2026-05-01 | PAID | 120 |
| 102 | O2 | 2 | upsert | 2026-05-01 | CANCELLED | 80 |
| 103 | O3 | 1 | upsert | 2026-05-02 | PAID | 50 |
| 104 | O4 | 1 | upsert | 2026-05-02 | PAID | 40 |
| 105 | O1 | 3 | upsert | 2026-05-01 | PAID | 110 |
| 106 | O2 | 1 | upsert | 2026-05-01 | PAID | 80 |
| 107 | O3 | 2 | delete | 2026-05-02 | Đã xóa | — |

Seq 106 là phát lại dữ liệu nghiệp vụ cũ vào một vị trí log mới. Nó không được ghi đè O2 version 2 CANCELLED. Dấu `—` ở delete không phải amount 0; không còn amount hoạt động của O3 sau xóa.

Lúc bắt đầu lần chạy, nguồn xác nhận end position U bằng 108. Đây là vị trí tiếp theo sau phần cuối của phạm vi, không phải một bản ghi seq 108 đã có trong bảng.

### 5.3. Đề thực hành

Hãy xác định khoảng trích xuất, khóa đích, quy tắc version, tập order chịu ảnh hưởng và các ngày tạo đơn cần tính lại metric. Tính state cuối và metric số đơn/tổng amount của các đơn đang PAID theo ngày tạo.

Sau đó phân tích nếu lỗi xảy ra sau khi sink đã áp dụng seq 103 nhưng chưa lưu tiến độ mới. Việc đọc lại cần an toàn ra sao và khi nào có thể đưa `committed_next_seq` lên 108?

## 6. Chốt phạm vi đọc hữu hạn

Với L bằng 101 và U bằng 108, khoảng đọc là:

```text
[101, 108)
```

SQL minh họa:

```sql
SELECT
    change_seq,
    order_id,
    order_version,
    op,
    order_created_date,
    order_status,
    amount
FROM source_change_log
WHERE change_seq >= :start_next_seq
  AND change_seq < :fixed_end_next_seq
ORDER BY change_seq;
```

Bộ dữ liệu có bảy bản ghi seq 101–107. Với nguồn thật, không lấy hiệu vị trí làm số sự kiện nếu nguồn có khoảng không nhìn thấy hoặc đơn vị vị trí khác; fixture này cố ý liên tiếp để tự đối chiếu.

Nếu seq 108 hoặc cao hơn xuất hiện sau khi U đã chốt, nó thuộc lần chạy sau. Không cập nhật U giữa các page nếu run được thiết kế hữu hạn theo snapshot/prefix ban đầu.

Trước khi đọc, cần xác nhận L vẫn còn trong thời hạn lưu. Nếu dữ liệu từ L đã mất, không tự nhảy tới U rồi báo không còn lag; cần một quy trình tái dựng/đối soát hoặc xác nhận khoảng không thể khôi phục.
## 7. Từ khoảng trích xuất tới tập thay đổi có thể áp dụng

### 7.1. Giữ địa chỉ nguồn và khóa đích riêng

Mỗi hàng trong staging của lần chạy nên giữ `change_seq`, source namespace, order ID, version, op, payload và run/input boundary. `change_seq` nhận diện vị trí đã đọc; `(source, order_id)` xác định state đích.

Nếu cùng batch được trích xuất lại sau lỗi, các địa chỉ nguồn gốc cần còn nguyên để đối chiếu. Run ID mới không làm các thay đổi cũ trở thành nghiệp vụ mới.

Cần kiểm tra key không thiếu, version hợp lệ, op được hỗ trợ và amount/date đúng kiểu theo hợp đồng. Delete không bị xem là lỗi amount chỉ vì nó không mang một amount hoạt động mới.

Nếu cùng khóa/version có nội dung khác nhau, giữ bằng chứng và phân giải theo chính sách. Thêm một tie-breaker kỹ thuật để chọn một payload ngẫu nhiên không tạo ra thẩm quyền nghiệp vụ.

### 7.2. Tập order chịu ảnh hưởng

Từ bảy thay đổi, tập khóa cần xem xét là:

```text
A = {O1, O2, O3, O4}
```

Một order có thể xuất hiện nhiều lần trong batch. Không gọi bảy bản ghi log là bảy order mới.

Đối với đích chỉ cần state cuối, có thể rút gọn batch thành ảnh trạng thái cao version nhất trên mỗi order sau khi kiểm tra xung đột. Với fixture:

| Order | Thay đổi cao version nhất trong batch |
|---|---|
| O1 | Version 3, PAID, amount 110 tại seq 105 |
| O2 | Version 2, CANCELLED, amount 80 tại seq 102 |
| O3 | Version 2, delete tại seq 107 |
| O4 | Version 1, PAID, amount 40 tại seq 104 |

Seq lớn nhất của O2 là 106 nhưng nó mang version 1 cũ. Lấy “hàng cuối theo seq cho mỗi order” sẽ chọn sai nếu không có quy tắc version.

Rút gọn như trên chỉ phù hợp mục tiêu giữ ảnh trạng thái cuối theo hợp đồng thay thế. Nếu cần audit từng chuyển trạng thái, phát tác động của mọi bước hoặc cập nhật state dựa trên delta, phải giữ và áp các quy tắc tương ứng. Không dùng việc current-state có thể rút gọn để bỏ lịch sử raw.

### 7.3. So với state đã có tại đích

Batch cao version nhất vẫn cần so với phiên bản tại đích, nhất là khi retry hoặc có writer khác:

```text
incoming_version > stored_version:
    áp dụng ảnh thay thế hoặc marker xóa

incoming_version = stored_version và cùng nội dung:
    không tạo tác động thêm

incoming_version = stored_version nhưng khác nội dung:
    xung đột, không ghi đè âm thầm

incoming_version < stored_version:
    bỏ tác động cũ, vẫn giải quyết vị trí nguồn theo giao thức
```

Điều kiện kiểm tra và ghi cần được bảo vệ tại sink bằng cơ chế nguyên tử/giao dịch phù hợp. Đọc version rồi ghi vô điều kiện có thể bị một writer khác chen vào giữa.

Đối với delete, phải giữ mốc version khi hàng không còn trong tập hoạt động. Nếu chỉ xóa hàng rồi quên mọi version, replay một upsert cũ có thể làm hàng sống lại.

## 8. Phạm vi đọc, phạm vi state và phạm vi kết quả khác nhau

### 8.1. Phạm vi đọc là một đoạn log

Khoảng `[101,108)` giúp xác định công việc đầu vào hữu hạn. Nó không nói trực tiếp bảng aggregate cần sửa những ngày nào.

Một thay đổi mới hôm nay có thể thuộc order tạo từ tháng trước. Ngày trích xuất không thể tự thay ngày nhóm nghiệp vụ của metric.

### 8.2. Phạm vi state là các thực thể chịu ảnh hưởng

Với current order state, chỉ cần áp dụng hoặc tái tạo đúng các order trong A nếu mọi điều kiện và ngữ cảnh đã đủ. Không cần đọc lại mọi order chỉ để biết O1 đã đổi version.

Tuy nhiên, A không nhất thiết chứa toàn bộ dữ kiện cần tính lại state từ đầu. Nếu nguồn là delta, một hàng thay đổi mới có thể cần trạng thái trước. Nếu là join, có thể cần các hàng đối diện hoặc lịch sử dimension. Ranh giới trích xuất và ngữ cảnh tính toán phải được tách rõ.

Fixture dùng ảnh trạng thái thay thế và marker delete nên có thể suy state cuối của mỗi khóa từ version có thẩm quyền cùng đích ban đầu.

### 8.3. Phạm vi aggregate là các nhóm bị ảnh hưởng

Metric của bài là count và sum các order **đang PAID**, nhóm theo `order_created_date` UTC. Tập ngày cần tính lại:

```text
G = {2026-05-01, 2026-05-02}
```

O1/O2 ảnh hưởng nhóm ngày 01-05; O3/O4 ảnh hưởng nhóm ngày 02-05. Không chỉ refresh ngày chạy job hoặc ngày change log được tiếp nhận.

Một cách an toàn về ngữ nghĩa là:

1. Xác định G từ khóa nhóm trước và sau của các state thay đổi.
2. Áp dụng state có thẩm quyền.
3. Đọc toàn bộ state hiện tại thuộc G theo snapshot phù hợp.
4. Tính lại aggregate của G, kiểm chứng và thay/công bố đúng phạm vi.

Không aggregate chỉ những order nằm trong batch rồi ghi đè toàn bộ ngày nếu ngày đó còn các order không đổi. Candidate thay thế phải đầy đủ cho nhóm bị thay.

### 8.4. Khóa nhóm có thể thay đổi

Trong fixture, ngày tạo đơn không đổi. Với nguồn cho phép đổi chiều phân tích, cần giữ cả giá trị cũ và mới để suy phạm vi.

Tình huống độc lập: một order được sửa ngày nhóm từ D1 sang D2. Phải loại đóng góp khỏi D1 và thêm vào D2. Chỉ nhìn payload mới rồi refresh D2 sẽ để lại đóng góp cũ ở D1.

Đối với delete, state trước thường là nơi cung cấp các chiều của nhóm phải sửa. Nếu bản delete không chứa đầy đủ chiều và state trước đã bị xóa, có thể mất dữ kiện để dọn aggregate cũ. Cần xác định phạm vi trước khi mất thông tin hoặc giữ lineage đủ để tái tạo.

### 8.5. Nhóm trở thành rỗng vẫn cần được cập nhật

Nếu tất cả order PAID của một ngày đều bị hủy/xóa, truy vấn GROUP BY sau thay đổi có thể không trả hàng nào cho ngày đó. Chỉ upsert các hàng candidate hiện diện sẽ để lại aggregate cũ.

Cần một hợp đồng cho hàng rỗng: xóa nhóm cũ, ghi count/sum 0 có trạng thái phù hợp hoặc thay toàn phạm vi G. Không diễn giải việc candidate không có hàng là “không cần làm gì”.

## 9. Tự đối chiếu state và metric của fixture

### 9.1. Áp dụng từng thay đổi

Tổng trong bảng chỉ tính các order đang PAID. Ký hiệu D2 nghĩa là không có order hoạt động nhưng giữ marker delete version 2.

| Mốc | Quyết định | O1 | O2 | O3 | O4 | Count PAID | Tổng PAID | Vị trí xử lý kế tiếp |
|---|---|---|---|---|---|---:|---:|---:|
| Ban đầu | State tương ứng tiến độ đã lưu | v1 PAID/100 | v1 PAID/80 | — | — | 2 | 180 | 101 |
| Seq 101 | O1 v2 thay amount 100 bằng 120 | v2 PAID/120 | v1 PAID/80 | — | — | 2 | 200 | 102 |
| Seq 102 | O2 v2 chuyển CANCELLED | v2 PAID/120 | v2 CANCELLED/80 | — | — | 1 | 120 | 103 |
| Seq 103 | Thêm O3 v1 PAID/50 | v2 PAID/120 | v2 CANCELLED/80 | v1 PAID/50 | — | 2 | 170 | 104 |
| Seq 104 | Thêm O4 v1 PAID/40 | v2 PAID/120 | v2 CANCELLED/80 | v1 PAID/50 | v1 PAID/40 | 3 | 210 | 105 |
| Seq 105 | O1 v3 thay 120 bằng 110 | v3 PAID/110 | v2 CANCELLED/80 | v1 PAID/50 | v1 PAID/40 | 3 | 200 | 106 |
| Seq 106 | Bỏ O2 v1 vì thấp hơn v2 | v3 PAID/110 | v2 CANCELLED/80 | v1 PAID/50 | v1 PAID/40 | 3 | 200 | 107 |
| Seq 107 | Xóa O3, giữ D2 | v3 PAID/110 | v2 CANCELLED/80 | D2 | v1 PAID/40 | 2 | 150 | 108 |

Thay đổi mới về vị trí nguồn có thể không đổi metric: seq 106 vẫn cần được giải quyết để frontier đi tiếp, nhưng không được tác động lên state O2.

### 9.2. Kết quả theo nhóm ngày tạo

Sau khi cập nhật state và tính lại đầy đủ G:

| Ngày tạo UTC | Order đang PAID | Count | Amount sum |
|---|---|---:|---:|
| 2026-05-01 | O1 | 1 | 110 |
| 2026-05-02 | O4 | 1 | 40 |

O2 vẫn có trạng thái CANCELLED/80 trong mô hình current state, nhưng không góp vào metric PAID. O3 có marker delete v2, không góp 50 nữa.

Tổng 150 là tổng amount hiện tại của các order PAID trong snapshot này, không phải tổng mọi upsert hoặc dòng log. Tổng amount của các state chưa xóa nếu tính cả CANCELLED là 230; đó là một phép tính khác, không được gắn cùng tên metric.

### 9.3. Khóa kiểm chứng cuối

```text
State có thẩm quyền:
    O1: version 3, active PAID, amount 110
    O2: version 2, active CANCELLED, amount 80
    O3: version 2, deleted, không có amount hoạt động
    O4: version 1, active PAID, amount 40

Metric:
    2026-05-01 -> count 1, sum 110
    2026-05-02 -> count 1, sum 40

Tiến độ xử lý hết phạm vi:
    next_seq = 108
```

Chỉ khi state, các đầu ra bắt buộc và việc ghi tiến độ đã được xác nhận theo giao thức thì `committed_next_seq` mới được công bố là 108. Một vòng lặp đã fetch tới seq 107 chưa tự chứng minh điều đó.

## 10. Lỗi sau khi sink đã ghi nhưng tiến độ chưa lưu

### 10.1. Điểm lỗi sau seq 103

Giả sử seq 101–103 đã cập nhật đích, nên state hiện tại là O1 v2 PAID/120, O2 v2 CANCELLED/80 và O3 v1 PAID/50. Tổng PAID đã là 170.

Tiến độ bền vững vẫn 101 vì chưa lưu ranh giới mới. Khởi động lại từ 101 làm ba thay đổi được đọc lại:

```text
Seq 101: O1 cùng version 2 và cùng payload -> không đổi state.
Seq 102: O2 cùng version 2 và cùng payload -> không đổi state.
Seq 103: O3 cùng version 1 và cùng payload -> không đổi state.
```

Sau đó xử lý seq 104–107 cho kết quả cuối 150. Không cộng lại amount của ba bản đọc lại, không gán version mới chỉ vì lần chạy có run ID khác.

Bài đang mô tả sink đã giữ state/version đúng. Nếu aggregate được ghi tách rời, việc state an toàn khi đọc lại chưa đủ để chứng minh aggregate cũng nhất quán. Phải có ranh giới chung hoặc cơ chế tái tính/công bố lại từ state chuẩn.

### 10.2. Chỉ lưu tiến độ sau kết quả được bảo vệ

Nếu đưa `committed_next_seq` lên 108 trước khi áp dụng seq 107, lỗi ở giữa có thể làm O3 còn PAID/50 nhưng lần chạy sau không đọc lại delete. Lag nguồn có thể trông bằng 0 trong khi đích sai.

Nếu sink commit xong rồi lưu tiến độ thất bại, đọc lại có thể xảy ra. Thiết kế idempotent/conditional theo version giúp xử lý trường hợp này; hoặc một giao dịch/checkpoint có thể phối hợp tiến độ và đầu ra trong phạm vi được hỗ trợ.

Không tự giả định giao dịch database bao gồm offset ở broker hoặc một API nguồn bên ngoài. Khi không có transaction chung, cần sổ run, danh tính ổn định, cách kiểm tra kết quả chưa rõ và giao thức phục hồi được mô tả cụ thể.

### 10.3. Nhiều đầu ra cần mốc hoàn thành riêng

Một run có thể đã tải raw nhưng chưa cập nhật current state; current state đã đúng nhưng mart chưa công bố. Một biến watermark chung không nên được dùng để che các giai đoạn đó.

Có thể lưu tiến độ trích xuất và trạng thái các bước riêng, với input snapshot/run ID liên kết. Nếu extract watermark đã tiến vì raw đã bền vững, bước biến đổi phải đọc từ raw theo sổ công việc của nó, không mất batch chỉ vì source không còn trả lại.

Trong ví dụ, quy ước `committed_next_seq` là ranh giới hoàn thành toàn phạm vi đầu ra bắt buộc đã nêu. Khi chia nhiều stage ở hệ thật, đặt tên rõ cho từng watermark và trách nhiệm tương ứng.
## 11. Khi nguồn chỉ có timestamp cập nhật

Không phải nguồn nào cũng cung cấp một log có prefix ổn định như fixture. Một lựa chọn thường gặp là đọc bảng hiện tại theo `updated_at`, nhưng cần kiểm tra các giới hạn của nó trước khi dùng làm watermark.

### 11.1. Cùng timestamp có thể có nhiều hàng

Tình huống độc lập: ba hàng có cùng `updated_at = 2026-05-01 10:00:00 UTC`, với ID 10, 20 và 30. Page đầu trả ID 10 và 20.

Nếu page kế tiếp dùng `updated_at > 10:00:00`, ID 30 bị bỏ. Một cursor ghép có thể phân trang theo thứ tự từ điển:

```sql
SELECT entity_id, updated_at, payload
FROM source_snapshot
WHERE updated_at < :fixed_upper_time
  AND (
      updated_at > :page_last_time
      OR (
          updated_at = :page_last_time
          AND entity_id > :page_last_id
      )
  )
ORDER BY updated_at, entity_id;
```

Cần thêm giới hạn page bằng cú pháp của hệ quản trị. Tham số là dữ liệu được truyền có kiểu, không nối chuỗi từ input vào SQL. Trang đầu dùng điều kiện biên dưới của run, chưa có cursor page trước.

Cặp `(updated_at, entity_id)` chỉ tạo thứ tự phân trang nếu ID là duy nhất trong tập đọc và kiểu/collation được hiểu đúng. Nó không khiến ID trở thành thứ tự nghiệp vụ và không thay version khi áp dụng đích.

### 11.2. Cursor ghép không sửa được mọi hàng xuất hiện muộn

Giả sử sau page đầu, một hàng ID 15 mới trở nên nhìn thấy nhưng vẫn có timestamp 10:00:00. Cursor `(10:00:00, 20)` sẽ không đọc ID 15 ở page sau.

Điều này có thể xảy ra nếu timestamp được gán trước commit hoặc nguồn cho phép backdate. Cursor ghép giải quyết tie giữa những hàng ổn định đã thuộc tập đang đọc, không tự bảo đảm tập đó không còn được bổ sung phía sau cursor.

Một snapshot nhất quán giúp các page đọc cùng một trạng thái nguồn. Tuy nhiên, một giao dịch commit sau snapshot với timestamp cũ hơn watermark mới vẫn có thể bị bỏ ở lần chạy sau nếu hợp đồng nguồn không ngăn điều đó.

Vì vậy, cần cả cách đọc nhất quán trong run và cách đảm bảo thay đổi giữa các run được phát hiện. Có thể cần change log/CDC theo commit, một giao thức nguồn cung cấp mốc an toàn, hoặc cơ chế đối soát bổ sung. Không gọi cặp timestamp/ID là tương đương log thay đổi nếu nguồn chưa có các bảo đảm đó.

### 11.3. Khoảng timestamp nửa mở và mốc chốt

Một mô hình có thể dùng `[T_previous, T_upper)` để trích xuất theo timestamp. Biên dưới bao gồm và biên trên loại trừ giúp các run tiếp giáp có quy ước rõ, nếu timestamp cùng độ chính xác và nguồn thỏa hợp đồng.

Cần xác nhận:

- Mọi thay đổi cần phát hiện đều làm timestamp đổi theo quy tắc đã nêu.
- Timestamp không null và không bị ghi lùi ngoài bảo đảm.
- Việc đọc đến T_upper thực sự bao phủ mọi thay đổi thuộc phần được coi hoàn tất.
- Độ chính xác/rounding khi lưu watermark và khi truy vấn nguồn không làm lệch biên.
- Xóa có một tín hiệu riêng hoặc có cơ chế phát hiện khác.

Không lấy thời gian hiện tại của máy chạy job làm T_upper rồi tự suy nó là một mốc hoàn tất nguồn. Nguồn có thể dùng clock khác hoặc còn giao dịch chưa nhìn thấy.

### 11.4. Lookback là phạm vi bảo vệ có giới hạn

Có thể đọc chồng một khoảng trước watermark, ví dụ từ `T_committed - H`, rồi áp dụng lại vào đích theo key/version. Điều này có thể bắt những bản đến muộn trong khoảng H theo hợp đồng được chọn.

Đọc chồng cần sink chịu được việc gặp lại cùng dữ liệu. Nó cũng tăng chi phí đọc, join và ghi; phải chốt U để run không trở thành một phạm vi di động không rõ điểm dừng.

Nếu một sửa đổi được gắn timestamp nằm ngoài lookback, nó vẫn bị bỏ. Không chọn H từ một số mẫu nhỏ rồi khẳng định không thể mất dữ liệu. Cần dữ kiện về độ trễ nguồn và chính sách đối soát cho phần vượt bảo đảm.

Một job đối soát toàn bộ hoặc theo partition nghiệp vụ có thể phát hiện khoảng lệch mà cursor không bao phủ. Cần tách mục tiêu phát hiện thay đổi nhanh với mục tiêu khẳng định dữ liệu lịch sử đầy đủ.

### 11.5. Bảng hiện tại không lưu mọi trạng thái trung gian

Nếu một hàng đổi ba lần giữa hai lần poll, bảng hiện tại có thể chỉ còn ảnh cuối. Cursor timestamp trên bảng đó không tự tái hiện được ba sự kiện hoặc mọi lần chuyển trạng thái.

Cách này có thể đủ cho mục tiêu đồng bộ current state nếu bảo đảm phát hiện phù hợp. Nó không tự đủ cho audit mọi thay đổi, tạo ledger giao dịch hay metric dựa trên từng chuyển trạng thái.

Chọn nguồn cần dựa vào mục tiêu đầu ra. Không dùng một bảng current-state rồi suy ngược ra các sự kiện mà dữ liệu không giữ.

## 12. Xóa, dữ liệu hồi tố và các vùng cần mở rộng

### 12.1. Hard delete có thể biến mất khỏi truy vấn cập nhật

Nếu nguồn xóa vật lý một hàng, một truy vấn `WHERE updated_at ...` trên bảng hiện tại không nhìn thấy hàng đã mất. Không có payload còn lại để upsert hoặc đánh dấu xóa tại đích.

Có thể cần delete log/CDC, soft delete có cập nhật cursor hoặc đối soát tập khóa với một snapshot nguồn có thẩm quyền. Mỗi cách có bảo đảm khác nhau về thời gian phát hiện và lưu giữ.

Không xóa mọi hàng đích không có trong batch tăng dần. Batch chỉ chứa phần thay đổi, nên hàng không xuất hiện thường chỉ nghĩa là không được chọn trong run đó, không phải đã bị xóa ở nguồn.

### 12.2. Đối soát tập khóa chỉ được xóa theo phạm vi đầy đủ

Một phép so `target_keys - source_keys` có thể xác định hàng cần xử lý nếu source_keys là tập đầy đủ, hợp lệ và nhất quán cho đúng phạm vi.

Nếu source đọc lỗi một page, bị thiếu quyền một vùng hoặc chỉ là bộ lọc thay đổi, tập hiệu sẽ báo nhiều hàng như đã bị xóa dù nguồn vẫn có chúng. Cần kiểm chứng độ đầy đủ trước thao tác xóa hoặc công bố marker.

Có thể dùng candidate/xác nhận riêng cho các thao tác xóa có tác động rộng. Cần giữ version/nguồn bằng chứng để dữ liệu cũ không tự khôi phục hàng đã xóa khi replay.

### 12.3. Cửa sổ, join và lịch sử cần ngữ cảnh trước L

Phần log mới có thể không đủ để tính một đầu ra từ state rỗng:

- Cửa sổ event time có thể đã nhận những sự kiện trước L.
- Join cần dữ liệu đối diện hoặc phiên bản dimension chưa xuất hiện trong batch mới.
- Lịch sử khoảng hiệu lực cần mốc trước/mốc sau để tính lại ranh giới.
- Aggregate theo ngày cần cả những hàng không đổi trong cùng nhóm, nếu dùng cách tính lại toàn nhóm.

Có thể sử dụng state đã được bảo vệ, snapshot tham chiếu hoặc mở rộng phạm vi đọc. Phải xác định đầu vào tính toán rộng hơn và đầu ra công bố hẹp hơn nếu cần; không ghi thêm kết quả ngoài phạm vi chỉ vì đã đọc để lấy ngữ cảnh.

### 12.4. Đổi công thức không tự là một thay đổi nguồn

Nếu logic metric hoặc bảng tham chiếu đổi, không nhất thiết có bản ghi nguồn mới đi qua cursor. Chỉ chạy tăng dần trên input mới có thể để phần lịch sử theo công thức cũ.

Cần một kế hoạch backfill/replay với phạm vi định nghĩa lại, snapshot phụ thuộc và giao thức thay kết quả. Có thể dùng version metric hoặc candidate mới, nhưng không tạo scope mới rồi cộng lại lịch sử vào một tổng cũ mà không biết phần đã có.

Watermark theo nguồn trả lời phần input đã tải, không tự trả lời dữ liệu nào đã được tính bằng logic mới.

## 13. Nhiều phân vùng và nhiều nguồn

### 13.1. Mốc tiến độ thường là vector

Nguồn chia partition cần lưu một vị trí cho mỗi miền thứ tự:

```text
committed_next = {
    P0: vị trí tiếp theo của P0,
    P1: vị trí tiếp theo của P1
}
```

Không lấy số offset lớn nhất giữa P0 và P1 làm watermark chung. Hai partition có thể tăng ở tốc độ khác nhau và không có thứ tự số học chung.

Tương tự, không dùng change sequence của database A để so trực tiếp với database B. Một run có thể chốt mốc trên cho từng nguồn, nhưng vector mốc không tự tạo snapshot giao dịch nhất quán xuyên mọi nguồn.

Nếu phép join hoặc báo cáo cần tính nhất quán xuyên nhiều nguồn, phải có hợp đồng về độ mới, snapshot hoặc cơ chế điều phối phù hợp. “Đã đọc tới cuối từng nguồn vào gần cùng lúc” chưa tự đáp ứng yêu cầu đó.

### 13.2. Partition mới và thay đổi topology

Nếu nguồn bổ sung partition, kế hoạch cần biết bắt đầu ở đâu, có dữ liệu trước thời điểm phát hiện không và run nào chịu trách nhiệm đọc nó. Không chỉ lưu một map tĩnh rồi bỏ qua partition mới mãi mãi.

Nếu routing thay đổi, cùng thực thể có thể xuất hiện ở miền mới. Giữ business key/version và danh tính nguồn để áp dụng đích đúng; offset riêng của partition mới không tự tiếp tục chuỗi số của partition cũ.

Bài sử dụng một log sequence duy nhất để dễ tính. Khi chuyển sang nguồn phân vùng, phải mở rộng cả control state và tiêu chí hoàn thành, không chỉ thay câu SELECT.

## 14. Sổ điều khiển và tiêu chí hoàn thành

Một run record có thể lưu:

```text
run_id
source_identity và cursor_semantics
start_boundary, fixed_end_boundary
input_snapshot hoặc stable_prefix_reference
logic_version, reference_versions
staged_record_count và quality_status
affected_entity_keys hoặc tham chiếu tới tập khóa
impacted_output_groups hoặc tham chiếu tới phạm vi
sink_commit_reference / published_snapshot
run_status và lỗi/kết quả chưa rõ
```

Không nhất thiết nhét danh sách hàng triệu key vào một hàng control table. Có thể lưu một bảng/manifest bền vững theo run, rồi tham chiếu nó với kiểm tra đầy đủ phù hợp.

Một trình tự trạng thái minh họa:

```text
PLANNED -> EXTRACTED -> VALIDATED -> APPLIED -> PUBLISHED -> COMMITTED
```

Tên và thứ tự chính xác tùy kiến trúc. Điều cần bảo vệ là không dùng trạng thái một bước để tuyên bố những bước khác đã hoàn tất. Nếu nguồn/sink không có transaction chung, cần biết trạng thái nào có thể thử lại và xác nhận từ hệ nào.

### 14.1. Run không có hàng vẫn cần bằng chứng phạm vi

Một run đọc ra 0 hàng chưa chắc nguồn không có thay đổi: có thể điều kiện sai, nguồn lỗi, quyền bị hạn chế hoặc page chưa đọc hết.

Chỉ nâng mốc qua một khoảng rỗng khi nguồn và cách đọc cho đủ bằng chứng khoảng đó đã được bao phủ theo hợp đồng. Không cập nhật watermark bằng thời gian máy chạy chỉ vì câu query trả một tập rỗng.

### 14.2. Hàng lỗi không được làm mất dấu trách nhiệm

Nếu có key thiếu, version xung đột hoặc schema không đọc được, cần chính sách dừng/chặn công bố hay chuyển xử lý ngoại lệ có độ bền rõ.

Có thể coi trách nhiệm một bản ghi đã được chuyển bền vững sang một nhánh khác theo hợp đồng, nhưng điều đó không tự nghĩa dữ liệu nghiệp vụ đã đầy đủ. Báo cáo tiến độ và độ phủ cần diễn đạt riêng.

Fixture không có hàng parse lỗi hoặc xung đột cùng version khác payload. Không tự bỏ seq nào khỏi phạm vi để làm mốc hoàn thành dễ đạt hơn.
## 15. Kiểm chứng phạm vi và kết quả tăng dần

Một cơ chế tăng dần nên được đối chiếu với một phép tính lại độc lập trên cùng snapshot khởi đầu và cùng phạm vi log. Hai bên phải dùng cùng định nghĩa metric, nhưng tham chiếu không nên chỉ là bản sao output đang cần kiểm tra.

Với fixture, expected có thể tính tay. Các mốc để kiểm tra gồm:

| Kiểm tra | Giá trị kỳ vọng |
|---|---|
| Biên đọc | `[101,108)` |
| Bản ghi nguồn trong fixture | 7 |
| Khóa order chịu ảnh hưởng | O1, O2, O3, O4 |
| Thay đổi mới được áp dụng theo từng dòng | 6 |
| Thay đổi cũ không tạo tác động | Seq 106 |
| State cuối | Bốn khóa kiểm soát, gồm marker xóa O3 |
| Ngày metric cần tính lại | 2026-05-01 và 2026-05-02 |
| Metric PAID cuối | Count 2, tổng 150 |
| Mốc hoàn thành đích và tiến độ | 108, sau khi xác nhận đủ giao thức |

Nếu chỉ so sum 150, có thể bỏ qua việc O2 hoặc marker O3 sai nhưng các lỗi khác bù nhau về số tiền. So theo key/version/status/amount và tập nhóm đầu ra trước khi kết luận.

### 15.1. Các tình huống cần kiểm chứng trong môi trường phát triển

- Nhiều thay đổi cùng thực thể trong batch và một bản version thấp ở vị trí nguồn cao hơn.
- Hai hàng có cùng timestamp khi phân trang và một hàng xuất hiện muộn phía trước cursor.
- Cập nhật một order cũ làm đổi aggregate của ngày nghiệp vụ đã qua.
- Delete làm một nhóm trở thành rỗng, không còn hàng candidate để upsert.
- Lỗi sau sink commit nhưng trước lưu tiến độ và khởi động lại cùng phạm vi.
- Cùng version khác payload, key thiếu hoặc nguồn hết thời hạn lưu.
- Một lần chạy rỗng và một lần đổi logic không có thay đổi nguồn mới.

Mỗi tình huống cần kiểm tra tác động cuối cùng và tiến độ phục hồi, không chỉ việc job kết thúc không exception. Các mục trên là đề xuất kiểm chứng, chưa được chạy trong bài.

### 15.2. Quan sát có định nghĩa rõ

Theo dõi riêng biên start/end đã chốt, vị trí đã đọc, vị trí đã áp dụng và vị trí đã commit. Với nguồn phân vùng, giữ các giá trị theo partition và báo loại lag đang dùng.

Số hàng mới nhận, số key ảnh hưởng, số version cũ, số xóa và số nhóm được cập nhật giúp giải thích chi phí. Không lấy tất cả bản ghi đọc lại làm số nghiệp vụ mới.

Theo dõi thời gian từng bước cùng độ mới bảng đã công bố. Một source watermark mới nhưng mart còn lỗi/chưa phát hành không đồng nghĩa dữ liệu người dùng thấy đã mới tương ứng.

Nếu cần đối soát định kỳ, ghi rõ phạm vi lịch sử, cách chốt tham chiếu và cơ chế sửa. Đối soát không nên chỉ so một tổng toàn kỳ có thể che lỗi bù trừ giữa các key hoặc ngày.

## 16. Bài tập củng cố

Dùng state đầu và bảy thay đổi trong mục 5. Các tình huống timestamp và nguồn khác là độc lập, không cộng chúng vào fixture.

### Bài 1: Phân vai các trường

Nêu khóa thực thể, khóa thứ tự trích xuất, version nghiệp vụ và khóa nhóm metric. Vì sao change_seq cao hơn không tự cho phép một bản thấp version ghi đè đích?

### Bài 2: Định nghĩa biên đọc

Với `committed_next_seq = 101`, U được chốt là 108, hãy viết điều kiện lọc và các seq thuộc run. Nếu nguồn có thêm seq 108 sau khi run bắt đầu, nó thuộc run nào? U có phải mốc đã commit ngay khi được chụp không?

### Bài 3: Tập khóa và rút gọn batch

Tìm tập order ảnh hưởng và bản version cao nhất của từng order trong batch. Vì sao chọn seq lớn nhất của O2 cho state cuối là sai? Khi nào việc rút gọn về một ảnh trạng thái mỗi key có thể không đáp ứng nghiệp vụ?

### Bài 4: Phạm vi metric

Tính hai dòng metric PAID theo ngày tạo và tổng PAID cuối. Nêu các ngày cần refresh. Nếu chỉ aggregate các order của batch rồi ghi đè toàn bộ ngày trong một nguồn lớn hơn, điều gì có thể bị mất?

### Bài 5: Khôi phục sau seq 103

State đã ghi tới seq 103 nhưng tiến độ vẫn 101. Nêu state/metric lúc dừng và quyết định với seq 101–103 khi đọc lại. Khi nào có thể lưu mốc 108? Nếu lưu mốc trước khi delete O3 được bảo vệ, rủi ro gì xảy ra?

### Bài 6: Timestamp trùng và commit muộn

Trong ví dụ độc lập, page đầu đã đọc ID 10 và 20 ở cùng timestamp 10:00. Vì sao dùng `updated_at > 10:00` bỏ ID 30? Cursor ghép có đủ để bắt ID 15 chỉ xuất hiện sau khi page đầu đã đọc xong không?

### Bài 7: Lookback và hard delete

Một pipeline đọc chồng H giờ theo updated_at. Nó có đảm bảo mọi sửa đổi trước H giờ và mọi hard delete đều được phát hiện không? Cần bổ sung những loại cơ chế hoặc bằng chứng nào?

### Bài 8: Nhóm thay đổi và nhóm rỗng

Tình huống độc lập: một order đổi ngày nhóm từ D1 sang D2, rồi D1 không còn order đủ điều kiện. Vì sao chỉ upsert candidate D2 hoặc chỉ ghi các nhóm có hàng sẽ chưa đủ? Cần giữ dữ kiện cũ nào?

### Bài 9: Nhiều partition và nhiều stage

Có thể lấy offset lớn nhất giữa hai partition làm mốc chung không? Nếu extract đã lưu raw còn mart chưa hoàn tất, có nên dùng một watermark extract để tuyên bố phục vụ đã xong không? Hãy nêu cách đặt trách nhiệm rõ hơn.

### Bài 10: Kiểm tra trước khi công bố

Liệt kê những bằng chứng ngoài sum 150 cần có để xác nhận run fixture hoàn tất. Vì sao việc query trả 0 hàng hoặc lag theo cursor bằng 0 chưa đủ tự chứng minh đích đúng?

## 17. Tự đối chiếu

**Bài 1.** Khóa thực thể là `(source, order_id)`; trích xuất dùng change_seq theo hợp đồng prefix ổn định; version tăng theo order; metric nhóm ngày tạo UTC. Seq 106 là vị trí mới nhưng mang O2 version 1 thấp hơn state version 2 nên không được khôi phục PAID.

**Bài 2.** Điều kiện `change_seq >= 101 AND change_seq < 108`, lấy 101–107. Seq 108 thuộc lần sau theo U đã chốt. U chỉ giới hạn công việc; nó chưa là mốc hoàn thành khi các bước áp dụng/kiểm chứng/công bố chưa được xác nhận.

**Bài 3.** Tập khóa là O1–O4. Bản cuối có thẩm quyền trong batch: O1 v3 PAID/110, O2 v2 CANCELLED/80, O3 v2 delete, O4 v1 PAID/40. O2 seq 106 mang v1 cũ nên chọn seq lớn nhất sai. Rút gọn ảnh cuối không thay thế việc xử lý mọi delta hoặc mọi bước chuyển có tác động bắt buộc.

**Bài 4.** Ngày 01-05: count 1, sum 110 của O1; ngày 02-05: count 1, sum 40 của O4. Tổng count 2, sum 150. Cần refresh cả hai ngày. Batch không chứa mọi order không đổi trong các ngày của nguồn lớn hơn; dùng tổng batch để thay toàn ngày có thể làm mất đóng góp của chúng.

**Bài 5.** Lúc dừng, O1 v2 PAID/120, O2 v2 CANCELLED/80, O3 v1 PAID/50; PAID count 2, sum 170. Ba seq đọc lại cùng version/cùng payload không tạo thêm tác động. Mốc 108 chỉ lưu sau khi đầu ra bắt buộc và giao thức hoàn thành được bảo vệ. Nếu tiến trước delete, lỗi có thể để O3 còn PAID dù nguồn đã được coi đi qua seq 107.

**Bài 6.** Điều kiện chỉ lớn hơn timestamp bỏ mọi hàng còn cùng timestamp, trong đó có ID 30. Cursor ghép có thể lấy ID 30 từ một tập ổn định, nhưng không tự bắt ID 15 mới xuất hiện phía trước `(10:00,20)`. Cần hiểu tính nhất quán snapshot và các bảo đảm commit/quan sát giữa run, không chỉ phá hòa bằng ID.

**Bài 7.** Không. Sửa đổi có timestamp ngoài H hoặc hàng đã xóa vật lý có thể không xuất hiện. Có thể cần CDC/change log, soft delete, mốc nguồn an toàn và đối soát snapshot/tập khóa đầy đủ. Hữu hạn lookback phải được công bố là một phạm vi bảo vệ, không một bằng chứng tuyệt đối.

**Bài 8.** Cần loại đóng góp cũ khỏi D1 và xử lý nhóm rỗng, ngoài việc thêm vào D2. Phải biết key nhóm trước và sau, hoặc có lịch sử/lineage đủ để tái tạo. Có thể thay phạm vi đầy đủ, xóa hàng aggregate cũ hoặc ghi 0 theo hợp đồng; không chỉ bỏ qua một nhóm không còn trong GROUP BY.

**Bài 9.** Không so offset giữa hai miền thứ tự bằng max chung. Lưu vector tiến độ từng partition. Có thể tách watermark extract gắn với raw bền vững và sổ tiến độ xử lý/công bố của các stage, cùng run/input snapshot để chuyển trách nhiệm. Độ mới phục vụ cần dựa vào bản thực sự được công bố.

**Bài 10.** Cần biên đọc, tập khóa, state/version/status/amount từng order gồm marker O3, tập ngày cập nhật, metric theo từng ngày, đầu ra đã commit và mốc 108 đã lưu theo giao thức. Query rỗng có thể do sai điều kiện/thiếu quyền; lag 0 có thể do commit vượt tác động. Tiến độ và tính đúng đích phải được kiểm chứng cùng nhau.

## 18. Bản thiết kế tối thiểu trước khi triển khai

Một bản thiết kế có thể review nên ghi các quyết định sau:

```text
Nguồn:
    bảng, log, file hay API; hợp đồng phát hiện cập nhật và xóa

Danh tính:
    key thực thể, danh tính thay đổi, namespace và version nghiệp vụ

Tiến độ:
    ý nghĩa cursor, loại biên, đơn vị và phạm vi so sánh
    mốc dưới đã xác nhận, mốc trên cố định và cursor page riêng

Phạm vi tác động:
    tập key thay đổi, ngữ cảnh state/join/lịch sử cần đọc
    nhóm đầu ra cũ/mới, xử lý delete và nhóm rỗng

Phục hồi:
    dữ liệu nào đã bền vững, checkpoint/sổ run, retry lũy đẳng
    thời hạn nguồn và cách xử lý khoảng không đọc lại được

Công bố:
    candidate đầy đủ cho phạm vi thay thế, kiểm tra và quyền writer
    mốc nguồn/phụ thuộc/logic version gắn với bản đã phát hành
```

Trong fixture, phạm vi đọc là bảy thay đổi nhưng phạm vi state chỉ có bốn order và phạm vi metric có hai ngày. Seq 106 cho thấy vị trí mới không tự là trạng thái mới; seq 107 cho thấy xóa cần cả marker và cập nhật nhóm bị ảnh hưởng. Mốc 108 có ý nghĩa khi những trách nhiệm đó đã được hoàn tất theo giao thức được chọn.

Tải tăng dần đúng là xử lý đủ phần cần thiết với biên và bằng chứng rõ ràng. Việc giảm lượng đọc chỉ có giá trị khi pipeline vẫn phát hiện được thay đổi theo hợp đồng nguồn, cập nhật đủ đầu ra liên quan và tiếp tục an toàn sau lỗi.