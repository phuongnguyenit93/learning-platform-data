# Tìm bằng chứng về cách vận hành từ báo cáo và nhật ký giao dịch

Báo cáo cho biết kết quả đã được tổng hợp; nhật ký cho biết những gì một nguồn đã ghi nhận. Cả hai đều có thể cung cấp bằng chứng, nhưng không tự mô tả đầy đủ mọi việc đã xảy ra. Một dòng “đã nhận yêu cầu” chưa chứng minh giao dịch thành công; hai bên có cùng số dòng chưa chứng minh dữ liệu khớp.

Trong module BUSINESS_ANALYSIS, BA dùng các nguồn này để kiểm tra lời kể, hiểu luồng vận hành, lượng hóa hiện trạng và chuẩn bị tiêu chí nghiệm thu. SQL hỗ trợ truy vấn và đối soát; trước đó phải làm rõ ý nghĩa bản ghi, định danh, trạng thái và thời điểm. Bài này dùng hai tình huống giả lập độc lập: hoàn tiền và sự kiện giao hàng.

Sau bài học, bạn có thể:

- Chuyển câu hỏi nghiệp vụ thành bằng chứng cần tìm trong nguồn dữ liệu.
- Phân biệt báo cáo, lần nhận bản tin, yêu cầu nghiệp vụ và giao dịch.
- Lần theo một trường hợp qua các nguồn mà không nhân số dòng hoặc nhầm thứ tự sự kiện.
- Đối soát bản ghi gửi trùng, đến sai thứ tự hoặc chưa có ở đích.
- Viết kết luận có phạm vi, căn cứ và giới hạn thay vì suy diễn nguyên nhân.

## 1. Báo cáo và nhật ký trả lời được điều gì?

| Nguồn | Điều thường có thể tìm | Giới hạn cần kiểm tra |
|---|---|---|
| Báo cáo tổng hợp | Số lượng, tổng tiền, tỷ lệ, thời gian, phân nhóm | Có thể che đơn vị dòng, điều kiện loại trừ và dữ liệu còn mở |
| Nhật ký tiếp nhận | Thời điểm một nguồn nhận yêu cầu hoặc bản tin | Chưa chứng minh xử lý thành công hoặc chỉ có một ý định nghiệp vụ |
| Nhật ký xử lý/trạng thái | Các bước, kết quả và dấu thời gian được ghi | Có thể thiếu bước, lưu nhiều phiên bản hoặc phản ánh thời điểm ghi khác thời điểm xảy ra |
| Sổ giao dịch | Mã giao dịch, số tiền, trạng thái và quan hệ yêu cầu | Phải xác nhận nghĩa trạng thái, tính đầy đủ và việc một giao dịch có nhiều dòng hay không |
| Bản xuất nguồn đối tác | Tập dữ kiện do bên ngoài cung cấp cho phạm vi đối soát | Phải thống nhất thời điểm chốt, khóa, phạm vi và cách hiểu sự kiện |

Không có thứ tự nguồn luôn đúng cho mọi câu hỏi. Nguồn nào có thẩm quyền hoặc phản ánh kết quả nào phải được xác nhận. Một bản xuất mới nhất chưa chắc là dữ liệu đầy đủ cho cùng kỳ mà báo cáo đang dùng.

### Bốn câu hỏi trước mọi phép tính

1. Một dòng đại diện cho đối tượng hay sự kiện nào?
2. Mã nào nhận diện cùng đối tượng và duy nhất trong phạm vi nào?
3. Trạng thái và thời điểm có ý nghĩa nghiệp vụ gì?
4. Nguồn có đủ đối tượng trong kỳ và tại thời điểm chốt không?

Nếu chưa trả lời được, cần xem dữ liệu mẫu và hỏi người hiểu nguồn trước khi cộng hoặc so sánh.

## 2. Chuẩn bị câu hỏi và kế hoạch kiểm chứng

Thay vì “xem log tìm lỗi”, hãy viết một câu hỏi cụ thể:

> Với yêu cầu này, hệ thống đã nhận bao nhiêu lần, tạo bao nhiêu giao dịch và xác nhận kết quả gì tại thời điểm quan sát?

Hoặc:

> Trong tập sự kiện giao hàng đã xác nhận ở nguồn đến mốc chốt, khóa nào chưa có ở đích, khóa nào nhận lặp và thứ tự nhận khác thứ tự nghiệp vụ ở đâu?

Có thể dùng bảng kế hoạch:

| Nội dung | Cần ghi |
|---|---|
| Câu hỏi | Điều muốn xác nhận, chưa gán sẵn nguyên nhân |
| Phạm vi | Đối tượng, kỳ, thời điểm chốt và múi giờ |
| Nguồn | Báo cáo, bảng hoặc nhật ký được phép dùng trong nhiệm vụ |
| Khóa nối | Định danh, phạm vi duy nhất và khả năng thiếu mã |
| Bằng chứng dự kiến | Nếu giả thuyết đúng thì quan sát điều gì? |
| Điều có thể bác bỏ | Nguồn hoặc kết quả nào làm phải đổi nhận định? |
| Giới hạn | Sự kiện chưa ghi, dữ liệu đến muộn hoặc phần chưa đối soát |

Không cần lấy toàn bộ dữ liệu để kiểm tra một câu hỏi hẹp. Bắt đầu bằng trường hợp và trường dữ liệu liên quan, sau đó mở rộng khi cần lượng hóa mức độ hoặc kiểm tra phạm vi.

## 3. Lần theo dấu vết của một trường hợp

### 3.1. Tạo dòng thời gian nhưng giữ nguồn thời điểm

Mỗi mục nên có mã đối tượng, mã sự kiện/giao dịch, loại hành động, trạng thái, thời điểm nghiệp vụ, thời điểm nhận hoặc ghi và nguồn. Không ép tất cả vào một cột “thời gian” nếu các mốc có nghĩa khác nhau.

| Mốc | Ý nghĩa |
|---|---|
| Thời điểm nghiệp vụ | Khi hoạt động hoặc sự kiện được nguồn xác nhận là xảy ra |
| Thời điểm gửi | Khi nguồn truyền thông tin |
| Thời điểm nhận | Khi đích ghi nhận bản tin đến |
| Thời điểm cập nhật | Khi một bản ghi được lưu hoặc thay đổi |
| Thời điểm chốt | Giới hạn quan sát của lần phân tích |

Một sự kiện có thể được nhận muộn hơn sự kiện xảy ra sau nó. Thứ tự trong tệp hoặc số thứ tự dòng chưa chắc là trình tự nghiệp vụ.

### 3.2. Kiểm tra nối bảng trước khi tổng hợp

Nếu một yêu cầu có hai lần nhận và một giao dịch, nối giao dịch vào nhật ký có thể tạo hai dòng chứa cùng số tiền giao dịch. Cộng sau phép nối có thể đếm lại tiền.

Cần kiểm tra quan hệ một–một, một–nhiều hoặc nhiều–nhiều, cùng khóa nối và dòng không khớp. Chọn đúng đơn vị tổng hợp trước khi dùng kết quả. Không sửa nhân dòng bằng `DISTINCT` một cách tùy tiện mà chưa hiểu dòng trùng có ý nghĩa gì.

### 3.3. Phân biệt thiếu dữ liệu và kết quả nghiệp vụ

Không có sự kiện ở một nguồn có thể do chưa xảy ra, chưa ghi, chưa truyền, đang trễ hoặc ngoài phạm vi trích xuất. Muốn kết luận cần kiểm tra khả năng quan sát và nguồn liên quan.

Tương tự, nhật ký “thành công” có thể chỉ nói một bước kỹ thuật hoàn tất. Phải biết nó có xác nhận kết quả nghiệp vụ đang cần không. Không dựa vào tên trạng thái nghe thuận lợi mà bỏ định nghĩa.

## 4. Thực hành A: bằng chứng về hoàn tiền

### Đề bài và dữ kiện

Tình huống giả lập:

- Đơn hàng `O900` trị giá **900.000 đồng**.
- Hai yêu cầu hoàn độc lập là `R01` với **300.000 đồng** và `R02` với **200.000 đồng**.
- **Yêu cầu R02 được gửi trùng** một lần, cùng định danh và nội dung.
- Trong bài, cặp `(order_id, request_id)` nhận diện một yêu cầu nghiệp vụ.

**Nhật ký nhận yêu cầu:** mỗi dòng là một lần nhận.

| log_id | order_id | request_id | amount_vnd | received_at |
|---|---|---|---:|---|
| L01 | O900 | R01 | 300.000 | 09:00:00 |
| L02 | O900 | R02 | 200.000 | 09:05:00 |
| L03 | O900 | R02 | 200.000 | 09:05:03 |

**Sổ giao dịch đã đối soát:** mỗi `refund_id` có đúng một dòng; `SUCCEEDED` xác nhận giao dịch hoàn thành công.

| refund_id | order_id | request_id | amount_vnd | status |
|---|---|---|---:|---|
| F01 | O900 | R01 | 300.000 | SUCCEEDED |
| F02 | O900 | R02 | 200.000 | SUCCEEDED |

Tại thời điểm quan sát, bài xác nhận không có giao dịch, khoản đang chờ hoặc điều chỉnh nào khác. Các thời điểm trong ví dụ cùng ngày, cùng múi giờ. Phần giá trị đơn chưa hoàn được định nghĩa là giá trị đơn trừ tiền hoàn thành công; nó không tự xác định quyền được hoàn thêm theo chính sách thực tế.

Một báo cáo đang hiển thị “tiền đã hoàn: 700.000 đồng”. Chưa biết công thức báo cáo.

Hãy thực hiện trước khi xem phần tự đối chiếu:

1. Tính số lần nhận, số yêu cầu nghiệp vụ và số giao dịch thành công.
2. Tính tiền đã hoàn và phần giá trị đơn chưa hoàn theo dữ kiện.
3. Nêu hai giả thuyết cho sai lệch báo cáo và bằng chứng cần kiểm tra.
4. Giải thích vì sao không thể kết luận có ba lần chuyển tiền chỉ từ nhật ký nhận.
5. Viết kết luận có căn cứ, chỉ rõ nguyên nhân nào vẫn chưa được chứng minh.

### Tự đối chiếu A: đơn vị và phép tính

| Đại lượng | Kết quả | Căn cứ |
|---|---:|---|
| Lần nhận | 3 | L01, L02, L03 |
| Yêu cầu nghiệp vụ | 2 | Hai cặp O900–R01 và O900–R02 |
| Giao dịch thành công | 2 | F01, F02 |
| Tiền đã hoàn | 500.000 đồng | 300.000 + 200.000 |
| Phần giá trị đơn chưa hoàn | 400.000 đồng | 900.000 − 500.000 |

Tổng tiền ghi trên ba lần nhận là 700.000 đồng, nhưng đó không phải tiền đã hoàn. Lần nhận lại R02 không tạo một ý định hoàn thứ ba. Trong phạm vi sổ đã đối soát của bài, chỉ có hai giao dịch thành công.

Nếu chỉ có nhật ký nhận và chưa có sổ giao dịch, vẫn có thể xác định số lần nhận và số yêu cầu theo khóa đã cho; chưa đủ căn cứ xác nhận tổng tiền thực chuyển.

### Tự đối chiếu A: truy vấn minh họa

Với cấu trúc sổ giao dịch như mẫu, có thể kiểm tra:

```sql
SELECT
    order_id,
    COUNT(*) AS successful_refund_count,
    SUM(amount_vnd) AS succeeded_refund_amount_vnd
FROM refund_transactions
WHERE order_id = 'O900'
  AND status = 'SUCCEEDED'
GROUP BY order_id;
```

Kết quả kỳ vọng là 2 và 500.000. Truy vấn phụ thuộc giả định mỗi mã giao dịch có một dòng. Nếu nguồn thực lưu lịch sử nhiều trạng thái, phải xác định bản ghi phù hợp trước khi tổng hợp.

Kiểm tra yêu cầu nhận nhiều lần:

```sql
SELECT
    order_id,
    request_id,
    COUNT(*) AS received_count
FROM refund_request_logs
GROUP BY order_id, request_id
HAVING COUNT(*) > 1;
```

Trong mẫu, O900–R02 có `received_count = 2`. Kết quả chỉ xác định nhận lặp theo định danh; chưa xác nhận giao dịch lặp hoặc nội dung các lần gửi luôn giống nhau. Bài đã cho cùng nội dung; trong nguồn thực phải kiểm tra thêm.

Không dùng `SUM(DISTINCT amount_vnd)` làm quy tắc loại gửi trùng. Hai giao dịch độc lập có cùng số tiền vẫn có thể cần tính cả hai. Định danh nghiệp vụ và giao dịch mới là căn cứ liên quan, không phải riêng giá trị tiền.

### Tự đối chiếu A: giả thuyết và kết luận

Hai giả thuyết hợp lý là báo cáo cộng nhật ký nhận thay sổ giao dịch, hoặc phép nối làm lặp số tiền của F02 theo hai dòng nhận R02. Cần xem nguồn, công thức, phép nối và kỳ chốt của báo cáo để phân biệt.

Việc 700.000 đồng bằng tổng ba dòng nhật ký hỗ trợ hướng kiểm tra, nhưng chưa tự chứng minh công thức đã dùng cách đó. Không gắn một nguyên nhân cụ thể khi chưa có truy vấn hoặc bằng chứng tương ứng.

Một kết luận phù hợp:

> Tại thời điểm đối soát của mẫu O900, sổ xác nhận hai giao dịch thành công tổng 500.000 đồng, trong khi báo cáo hiển thị 700.000 đồng. Nhật ký có ba lần nhận và hai yêu cầu, gồm R02 nhận lại. Có sai lệch báo cáo 200.000 đồng cần kiểm tra nguồn và công thức; dữ kiện mẫu không hỗ trợ kết luận đã chuyển tiền ba lần.

## 5. Thực hành B: sự kiện giao hàng trùng, sai thứ tự hoặc chưa nhận

### Đề bài và dữ kiện

Bộ dữ liệu này **độc lập với thực hành A**, không cộng dồn số liệu. Mốc đối soát là **12:00 cùng ngày**, các thời điểm cùng múi giờ. Nguồn vận chuyển đã cung cấp tập sự kiện đầy đủ trong phạm vi bài đến mốc này.

Trong bài, cặp `(shipment_id, event_id)` nhận diện duy nhất sự kiện nghiệp vụ. Mã sự kiện có thể lặp giữa các vận đơn khác nhau; không dùng `event_id` riêng làm khóa toàn tập.

**Nguồn vận chuyển:**

| shipment_id | event_id | Loại sự kiện | occurred_at |
|---|---|---|---|
| V01 | E01 | Nhận hàng từ người gửi | 09:00 |
| V01 | E02 | Giao thành công | 11:00 |
| V02 | E01 | Nhận hàng từ người gửi | 09:10 |
| V02 | E02 | Giao thành công | 10:20 |

**Nhật ký nhận ở đích đến 12:00:**

| log_id | shipment_id | event_id | received_at |
|---|---|---|---|
| L11 | V01 | E02 | 11:02 |
| L12 | V01 | E02 | 11:03 |
| L13 | V01 | E01 | 11:04 |
| L14 | V02 | E01 | 09:12 |

Hai lần nhận `(V01, E02)` có nội dung nhất quán. Bảng đích ghi thời điểm nhận, không phải thời điểm nghiệp vụ. Chưa có độ trễ cho phép hoặc kết quả kiểm tra truyền lại để khẳng định sự kiện thiếu là thất lạc vĩnh viễn.

Hãy thực hiện:

1. So sánh số dòng và số khóa sự kiện khác nhau ở nguồn/đích.
2. Chỉ ra nhận trùng, đến sai thứ tự và khóa chưa có ở đích.
3. Giải thích kết quả sai nếu đối soát chỉ bằng `event_id`.
4. Viết truy vấn minh họa tìm trùng và tìm sự kiện nguồn chưa có ở đích.
5. Nêu điều có thể kết luận về nhận dữ liệu, điều chưa thể kết luận về nguyên nhân và trạng thái nghiệp vụ.
6. Đề xuất các câu hỏi tiếp theo với nguồn vận chuyển và bên vận hành đích.

### Tự đối chiếu B: số dòng không đủ chứng minh khớp

| Đại lượng | Nguồn | Đích |
|---|---:|---:|
| Số dòng | 4 | 4 |
| Số cặp mã vận đơn–mã sự kiện khác nhau | 4 | 3 |

Ở đích, `(V01, E02)` được nhận hai lần. `(V02, E02)` chưa có đến 12:00. Tổng số dòng bằng nhau che đồng thời một lần nhận lặp và một khóa chưa được ghi nhận.

Với V01, E02 xảy ra lúc 11:00 nhưng được nhận trước E01 xảy ra lúc 09:00. Dữ liệu đến sai thứ tự nghiệp vụ. Không dùng dòng đến cuối là E01 để tự động đưa trạng thái về trước giao thành công.

Nếu chỉ so mã E01/E02, tập mã ở hai bên đều có đủ, nên có thể bỏ sót V02–E02. Phải giữ cả mã vận đơn và mã sự kiện trong đối chiếu.

### Tự đối chiếu B: truy vấn minh họa

Tìm khóa nhận nhiều lần trong tập nhật ký đích đã giới hạn đúng kỳ đối soát:

```sql
SELECT
    shipment_id,
    event_id,
    COUNT(*) AS received_count
FROM target_delivery_logs
GROUP BY shipment_id, event_id
HAVING COUNT(*) > 1;
```

Trong mẫu, kết quả là V01–E02 với số nhận 2. Nếu cùng khóa nhưng nội dung khác nhau, đó còn là một vấn đề nhất quán cần xử lý; không chọn tùy tiện một bản chỉ vì đến sau.

Tìm khóa nguồn chưa có ở đích:

```sql
SELECT
    s.shipment_id,
    s.event_id,
    s.occurred_at
FROM source_delivery_events AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM target_delivery_logs AS t
    WHERE t.shipment_id = s.shipment_id
      AND t.event_id = s.event_id
);
```

Trong mẫu, kết quả là V02–E02. Các bảng ở truy vấn minh họa được hiểu là đã giới hạn đúng phạm vi và mốc 12:00. Với nguồn thực, phải thêm điều kiện kỳ/mốc phù hợp vào cả hai phía; không so toàn bộ dữ liệu của một phía với một phần phía kia.

Cũng có thể cần kiểm tra chiều ngược: sự kiện có ở đích nhưng không thuộc tập nguồn đã xác nhận. Trước khi gọi đó là bản tin sai, phải xem phạm vi và thời điểm trích xuất có khớp không.

### Tự đối chiếu B: kết luận và bước tiếp theo

Có thể kết luận trong phạm vi dữ liệu bài:

- Một sự kiện V01–E02 được nhận lặp.
- Thứ tự nhận của V01 khác thứ tự xảy ra ở nguồn.
- V02–E02 đã được nguồn ghi nhận nhưng chưa xuất hiện tại đích đến mốc chốt.

Chưa thể kết luận V02–E02 đã thất lạc thay vì đến muộn, hoặc xác định thành phần nào gây ra thiếu. Cần độ trễ cho phép, dấu vết gửi/nhận, cơ chế thử lại và phạm vi nhật ký. Không có bằng chứng đủ để quy lỗi cho một đối tác hoặc hệ thống cụ thể.

Nguồn của bài xác nhận sự kiện giao thành công của V02. Tuy nhiên, một hệ thống đích chỉ nhìn nhật ký nhận hiện có chưa thể biết kết quả đó nếu chưa có nguồn đối soát. Báo cáo phân tích phải phân biệt thông tin ở nguồn với điều đích đã nhận, không dùng dữ liệu thiếu để suy ra giao thất bại.

Các câu hỏi tiếp theo có thể là: nguồn đã gửi bản tin nào, khi nào và có phản hồi gì; đích có ghi ở vị trí khác không; mã và nội dung có bị biến đổi không; độ trễ tối đa được thống nhất là gì; ai xử lý nhận lại và ai xác nhận trạng thái khi đối soát xong?

## 6. Dùng bằng chứng để kiểm tra quy trình và quy tắc

Một nhật ký có thể giúp xác định bước xảy ra trước/sau hoặc điều kiện đã có ở thời điểm quyết định. Nhưng phải có dữ kiện đúng thời điểm, không chỉ trạng thái cuối hiện tại.

Ví dụ độc lập về phiếu đề nghị chi: chuẩn bài tập yêu cầu kiểm tra số tiền là số nguyên dương trước; nếu hợp lệ nhưng thiếu chứng từ thì trả lại trước chọn cấp; chỉ phiếu hợp lệ và đủ hồ sơ mới giao trưởng bộ phận dưới 20 triệu đồng hoặc giám đốc từ 20 triệu đồng.

Để chứng minh một phiếu đã được giao khi còn thiếu chứng từ, cần trạng thái chứng từ tại thời điểm giao, ý nghĩa sự kiện giao và mã liên hệ. Trạng thái hiện tại “đủ” không chứng minh lúc giao đã đủ; một ô “người duyệt” chưa chắc là sự kiện giao thực tế.

Nếu đo thời gian chờ và tỷ lệ sai cấp, cần thống nhất định nghĩa trước khi tìm nguồn. Chờ lượt đầu từ giao đến bắt đầu xử lý khác thời gian từ nộp đến hoàn tất. Sai cấp theo phiếu giao đầu khác số lần chuyển nhầm. Không chọn đơn vị thuận tiện rồi đặt tên theo kết quả muốn báo cáo.

## 7. Ghi nhận bằng chứng và mức chắc chắn

Một phát hiện nên gồm:

| Thành phần | Nội dung |
|---|---|
| Phát biểu | Điều được xác nhận, không gộp nguyên nhân chưa kiểm chứng |
| Phạm vi | Đối tượng, kỳ và thời điểm chốt |
| Nguồn và cách kiểm tra | Bảng, báo cáo, truy vấn, khóa và điều kiện |
| Kết quả gốc | Số đếm, mã liên quan và phép tính đủ để đối chiếu |
| Giả định | Nghĩa trạng thái, tính duy nhất hoặc đầy đủ được xác nhận ở đâu |
| Giới hạn | Dữ liệu thiếu, chậm, ngoài mẫu hoặc chưa kiểm tra |
| Hành động tiếp | Câu hỏi, vai trò cần tham gia và quyết định được hỗ trợ |

Phân biệt ba mức: quan sát trực tiếp trong nguồn, kết luận từ đối soát theo giả định đã nêu, và giả thuyết nguyên nhân. Có thể dùng cách đánh dấu khác, miễn người đọc không hiểu một giả thuyết là sự thật đã được chứng minh.

Một mẫu cho thấy lỗi tồn tại chưa cho tỷ lệ toàn tổ chức. Muốn lượng hóa mức độ, cần mở rộng phạm vi dữ liệu có căn cứ và kiểm tra tính đầy đủ. Không lấy một khoản chênh lệch mẫu nhân lên thành thiệt hại năm nếu chưa có cơ sở về tần suất và đại diện.

## 8. Những lỗi thường gặp khi đọc báo cáo và log

- Coi mỗi dòng là một giao dịch nghiệp vụ độc lập.
- Cộng tiền trước khi hiểu trạng thái và đơn vị nguồn.
- Nối bảng làm nhân số dòng rồi dùng tổng như kết quả thật.
- Loại trùng bằng số tiền hoặc tên thay vì định danh phù hợp.
- Dùng thời điểm nhận như thời điểm xảy ra nghiệp vụ.
- So số dòng hai bên mà không đối chiếu khóa và nội dung cần thiết.
- Coi thiếu ở một nguồn là bằng chứng sự kiện chưa xảy ra ở mọi nơi.
- Gọi thông báo kỹ thuật thành công là kết quả nghiệp vụ cuối.
- Xác định nguyên nhân chỉ vì một công thức có thể tạo ra cùng con số.
- Báo cáo số liệu mà bỏ kỳ, thời điểm chốt, phần đang mở và giới hạn.

Khi gặp dấu hiệu bất thường, quay lại câu hỏi, nguồn và đơn vị trước khi đề xuất sửa. Bằng chứng vận hành có giá trị khi người khác hiểu được nó xác nhận điều gì, theo điều kiện nào và phần nào vẫn cần khảo sát tiếp.