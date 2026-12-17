# Lập bản đồ schema và chuyển đổi ý nghĩa dữ liệu

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt ánh xạ cấu trúc với chuyển đổi ý nghĩa nghiệp vụ khi di chuyển dữ liệu.
- Thiết kế đặc tả ánh xạ có thể triển khai, kiểm thử và truy vết.
- Xử lý các khác biệt về hạt dữ liệu, khóa, kiểu, đơn vị, thời gian, mã trạng thái và lịch sử.
- Đối soát dữ liệu theo ý nghĩa sau chuyển đổi, thay vì chỉ so sánh số dòng hoặc tổng giá trị thô.
- Đưa quy tắc ánh xạ vào luồng dữ liệu theo lô, CDC, kho dữ liệu và lakehouse.

## 1. Vì sao đổi tên cột chưa đủ?

Trong một dự án di chuyển dữ liệu, hệ thống đích có thể nhận đủ dòng và không báo lỗi kiểu dữ liệu, nhưng báo cáo vẫn sai.

Ví dụ:

- `customer_id` ở nguồn là mã khách hàng nghiệp vụ; `customer_id` ở đích là khóa thay thế do kho dữ liệu sinh.
- `amount = 1250.5` ở nguồn có đơn vị nghìn đồng; đích hiểu đơn vị đồng.
- `created_at` ở nguồn là giờ địa phương không có múi giờ; đích hiểu là một thời điểm UTC.
- Mã `C` ở hệ thống bán hàng nghĩa là “đã hủy”; ở hệ thống thanh toán khác lại là “đã hoàn tất”.
- Một dòng ở nguồn là một đơn hàng; một dòng ở đích là một dòng sản phẩm trong đơn hàng.

**Schema mapping** là đặc tả quan hệ giữa cấu trúc nguồn và cấu trúc đích. **Chuyển đổi ý nghĩa dữ liệu** xác định cách giữ đúng khái niệm mà dữ liệu biểu diễn, kể cả khi tên, kiểu, đơn vị hoặc cách lưu trữ thay đổi.

Có thể xem một phép chuyển đổi ở bốn lớp:

| Lớp | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Cấu trúc | Bảng, cột, đối tượng nào đi về đâu? | `legacy_sale.total_kvnd` → `fct_sales.amount_vnd` |
| Biểu diễn | Giá trị được mã hóa như thế nào? | Chuỗi số thập phân → số thập phân chính xác |
| Ý nghĩa | Giá trị đại diện cho điều gì? | Nghìn VND → VND; giao dịch hoàn trả mang dấu âm |
| Vòng đời | Thay đổi và lịch sử được hiểu thế nào? | Cập nhật trạng thái, bản ghi bị xóa, hiệu lực của khách hàng |

Nếu chỉ hoàn thành lớp cấu trúc, quy trình migration mới giải quyết được phần dễ thấy nhất.

## 2. Xác định hợp đồng đích trước khi viết phép biến đổi

### 2.1. Chốt hạt dữ liệu

Hạt dữ liệu, hay grain, là ý nghĩa của **một dòng**.

Một bảng đích cần được mô tả bằng một câu rõ ràng, ví dụ:

> Mỗi dòng biểu diễn trạng thái hiện tại của một giao dịch bán hoặc hoàn trả, được nhận diện bởi hệ thống nguồn, chi nhánh và mã giao dịch.

Câu này loại trừ các cách hiểu khác như:

- Mỗi dòng là một lần thay đổi của giao dịch.
- Mỗi dòng là một sản phẩm trong giao dịch.
- Mỗi dòng là tổng doanh thu của một khách hàng trong ngày.

Nếu nguồn và đích khác grain, phải chỉ rõ phép tách, gom nhóm hoặc phân bổ:

- Nguồn có một đơn hàng và nhiều dòng hàng: không nối rồi cộng lại số tiền cấp đơn hàng trên từng dòng hàng.
- Đích cần grain dòng hàng nhưng nguồn chỉ có tổng tiền: phải có quy tắc phân bổ được nghiệp vụ chấp thuận; không tự chia đều.
- Nguồn có nhiều bản ghi cập nhật cho cùng giao dịch nhưng đích lưu trạng thái hiện tại: cần quy tắc chọn phiên bản mới nhất từ thứ tự thay đổi đáng tin cậy.
- Đích lưu lịch sử sự kiện: không gộp các sự kiện thành một dòng chỉ để khớp số lượng với nguồn.

Kiểm tra grain trước và sau mỗi phép nối. Một phép nối hợp lệ về cú pháp vẫn có thể nhân bản số dòng và số tiền.

### 2.2. Chốt khóa, thời gian và chỉ tiêu

Tối thiểu, hợp đồng đích cần có:

| Thành phần | Nội dung phải chốt |
|---|---|
| Khóa nghiệp vụ | Trường nào xác định duy nhất một thực thể, trong phạm vi nào? |
| Khóa thay thế | Sinh ở đâu, tra cứu thế nào, giữ ổn định khi chạy lại ra sao? |
| Thời gian sự kiện | Thời điểm nghiệp vụ xảy ra, múi giờ, độ chính xác |
| Thời gian xử lý | Thời điểm thu nhận hoặc nạp; không dùng thay thời gian sự kiện |
| Chỉ tiêu | Đơn vị, tiền tệ, dấu, độ chính xác, điều kiện được cộng vào báo cáo |
| Giá trị thiếu | `NULL`, chuỗi rỗng, không áp dụng, chưa biết được phân biệt ra sao? |
| Lịch sử | Lưu trạng thái hiện tại, lịch sử hiệu lực hay chuỗi sự kiện? |
| Xóa | Xóa vật lý, đánh dấu xóa hay sự kiện xóa có ý nghĩa gì? |
| Điều kiện chấp nhận | Lỗi nào loại bản ghi, lỗi nào cảnh báo, lỗi nào chặn cả đợt nạp? |

Không nên để cách thức mà công cụ tự suy luận schema quyết định những nội dung này.

## 3. Khảo sát nguồn: tìm bằng chứng cho quy tắc

Tên cột và kiểu cơ sở dữ liệu chỉ là điểm bắt đầu. Cần đối chiếu tài liệu, người phụ trách nghiệp vụ và dữ liệu thực tế trong phạm vi được phép truy cập.

### 3.1. Những kiểm tra có giá trị

- Tỷ lệ rỗng, `NULL`, giá trị mặc định và giá trị đại diện như `UNKNOWN`.
- Độ dài thực tế, ký tự đặc biệt, số 0 ở đầu, khoảng trắng cuối chuỗi.
- Tập mã trạng thái, kể cả mã ít xuất hiện và mã chỉ có trong dữ liệu cũ.
- Min, max, số chữ số thập phân, giá trị âm, giá trị vượt giới hạn đích.
- Tính duy nhất của khóa trong toàn bộ phạm vi chi nhánh hoặc hệ thống.
- Bản ghi không có đối tượng tham chiếu, chẳng hạn giao dịch trỏ tới khách hàng không tồn tại.
- Quan hệ giữa thời gian sự kiện, thời gian cập nhật và thứ tự thay đổi.
- Khác biệt dữ liệu theo thời kỳ, phiên bản ứng dụng, chi nhánh hoặc nguồn nạp.

Ví dụ, 99,9% mã khách hàng có dạng số không chứng minh rằng trường đó là số. Một mã `000123` vẫn có thể là định danh dạng chuỗi và khác `123`.

### 3.2. Ghi nhận phạm vi khảo sát

Kết quả profiling cần gắn với thời điểm, phạm vi và cách lấy dữ liệu:

- Toàn bộ dữ liệu hay mẫu?
- Từ snapshot nhất quán nào?
- Bao gồm dữ liệu lưu trữ lịch sử hay chỉ bảng đang hoạt động?
- Có bỏ qua chi nhánh hoặc khoảng thời gian nào không?
- Quy tắc nào đã xác nhận, quy tắc nào mới là giả thuyết?

Không dùng kết quả “không thấy lỗi trong mẫu” làm bằng chứng rằng toàn bộ nguồn không có lỗi.

## 4. Đặc tả mapping phải đủ để người khác triển khai

Một bảng “cột nguồn → cột đích” thường thiếu thông tin. Đặc tả tốt cần ghi cả điều kiện, ngoại lệ và bằng chứng kiểm thử.

| Thuộc tính | Nội dung |
|---|---|
| ID quy tắc | Mã ổn định để liên kết code, kiểm thử và lỗi |
| Nguồn | Hệ thống, bảng, cột hoặc đường dẫn trong cấu trúc lồng nhau |
| Đích | Bảng, cột, kiểu và tính bắt buộc |
| Grain | Quy tắc có giữ, tách hay gộp dòng không? |
| Biến đổi | Công thức, bảng mã, quy tắc tra cứu hoặc điều kiện lọc |
| Đơn vị và thời gian | Đơn vị đầu vào, đầu ra, múi giờ, độ chính xác |
| Ngoại lệ | Dữ liệu nào bị từ chối, cách ghi nhận lý do |
| Mất thông tin | Thông tin nào không thể phục hồi từ đích? |
| Kiểm thử | Ví dụ đầu vào, kết quả kỳ vọng, điều kiện đối soát |
| Trách nhiệm và phiên bản | Người xác nhận nghiệp vụ, phiên bản, ngày hiệu lực |

Phân biệt hai loại thay đổi:

1. **Không chủ định làm mất thông tin:** đổi tên, đổi cấu trúc hoặc đổi biểu diễn có thể phục hồi trong phạm vi hợp đồng.
2. **Có làm mất thông tin:** làm tròn, cắt chuỗi, bỏ trường, gom nhóm, gộp nhiều trạng thái.

Ví dụ, gom `PARTIALLY_REFUNDED` và `FULLY_REFUNDED` thành `REFUNDED` làm mất mức độ hoàn trả. Cần ghi rõ lý do và nơi giữ chi tiết gốc, không chỉ ghi “map trạng thái”.

## 5. Những khác biệt ngữ nghĩa dễ gây sai dữ liệu

### 5.1. Định danh và khóa

Không ép định danh thành số chỉ vì tất cả mẫu hiện có đều là chữ số.

Các điểm cần làm rõ:

- Có phân biệt chữ hoa và chữ thường không?
- Khoảng trắng là lỗi hay phần đệm của kiểu ký tự cố định?
- Mã có tái sử dụng sau khi thực thể ngừng hoạt động không?
- Mã duy nhất toàn hệ thống hay chỉ trong một chi nhánh?
- Hai hệ thống cùng dùng mã `C001` có thực sự chỉ cùng một khách hàng không?

Với nhiều hệ thống, khóa nghiệp vụ thường cần thêm namespace như `source_system`. Với nhiều chi nhánh, khóa có thể là bộ ba:

```text
(source_system, branch_code, transaction_no)
```

Không nối chuỗi tùy tiện để tạo khóa. Chẳng hạn `("AB", "C")` và `("A", "BC")` đều thành `"ABC"` nếu không có quy tắc mã hóa phân tách rõ ràng.

Nếu sinh khóa thay thế, cần bảng ánh xạ hoặc thuật toán xác định ổn định, cùng kiểm tra va chạm. Hash không chứng minh hai thực thể có cùng ý nghĩa nghiệp vụ.

### 5.2. Kiểu số, đơn vị và độ chính xác

Cùng kiểu `DECIMAL` không có nghĩa là cùng đơn vị.

Ví dụ:

```text
Nguồn: total_kvnd = 1250.500, đơn vị nghìn VND
Đích:  amount_vnd = 1250500, đơn vị VND
Công thức: amount_vnd = total_kvnd × 1000
```

Cần quyết định trước:

- Chuỗi dùng dấu chấm hay dấu phẩy thập phân?
- Có cho phép dấu phân cách hàng nghìn không?
- Giá trị âm là hoàn trả, điều chỉnh hay lỗi?
- Có chấp nhận số mũ như `1e3` không?
- Khi scale nguồn lớn hơn scale đích, từ chối hay làm tròn?
- Nếu làm tròn, dùng quy tắc nào và làm ở cấp dòng hay sau tổng hợp?
- Precision đích có đủ chứa giá trị lớn nhất sau đổi đơn vị không?

Với tiền, dùng biểu diễn thập phân chính xác hoặc số nguyên theo đơn vị đã quy định. Không chuyển qua số thực nhị phân chỉ để thuận tiện rồi hy vọng phép cộng tiền vẫn khớp.

**Không cộng các loại tiền khác nhau vào một tổng.** Nếu cần quy đổi, phải giữ tiền tệ gốc, tỷ giá, nguồn tỷ giá, ngày áp dụng và quy tắc làm tròn. Đổi đơn vị nghìn VND sang VND không phải quy đổi ngoại tệ.

### 5.3. Giá trị thiếu và mặc định

Các giá trị sau có thể mang ý nghĩa khác nhau:

| Giá trị | Một cách hiểu có thể có |
|---|---|
| `NULL` | Chưa biết |
| Chuỗi rỗng | Người dùng không nhập hoặc khách vãng lai |
| `0` | Giá trị đo được thực sự bằng không |
| `N/A` | Không áp dụng |
| `UNKNOWN` | Mã đại diện cho đối tượng chưa xác định |

Chỉ chuyển về cùng một giá trị khi nghiệp vụ xác nhận chúng tương đương.

Không thay mọi `NULL` bằng `0`: thao tác đó có thể đổi “chưa đo” thành “đã đo và bằng không”, làm sai trung bình, tỷ lệ và cảnh báo.

Cũng không tự thay thời gian thiếu bằng thời điểm nạp. Nếu cần một giá trị mặc định, phải đánh dấu giá trị đó được suy diễn và không trình bày như thời gian sự kiện thật.

### 5.4. Ngày, giờ và múi giờ

Phải phân biệt:

- Ngày lịch: ngày sinh, ngày hiệu lực, ngày kinh doanh.
- Giờ địa phương chưa kèm múi giờ.
- Một thời điểm xác định trên trục thời gian.
- Khoảng thời gian hoặc thời lượng.

Chuỗi `2025-03-08T10:30:00` chưa đủ xác định thời điểm nếu không biết múi giờ. Trong tình huống của bài này, nguồn được xác nhận dùng `Asia/Ho_Chi_Minh`:

```text
Giờ nguồn: 2025-03-08 10:30:00 tại Asia/Ho_Chi_Minh
Thời điểm: 2025-03-08 03:30:00Z
```

Cần dùng múi giờ theo địa điểm hoặc offset có căn cứ, không gắn mặc định múi giờ của máy chạy job. Với khu vực có chuyển giờ theo mùa, giờ địa phương có thể không tồn tại hoặc tương ứng với hai thời điểm. Phải có quy tắc xử lý thay vì âm thầm chọn một khả năng.

Giữ riêng `business_date` theo lịch nghiệp vụ nếu báo cáo cần nó. Lấy ngày trực tiếp từ timestamp UTC có thể đổi ngày kinh doanh.

Khi giảm độ chính xác thời gian, chẳng hạn microsecond xuống millisecond, cần đánh giá ảnh hưởng tới sắp thứ tự sự kiện và loại trùng. Thời gian trùng nhau không phải bằng chứng rằng hai sự kiện là một.

### 5.5. Mã trạng thái và boolean

Bảng mã cần ánh xạ theo từng hệ thống và phiên bản nếu ý nghĩa thay đổi theo thời gian.

Không suy diễn:

- `1` luôn là đúng và `0` luôn là sai.
- `Y` luôn có nghĩa đang hoạt động.
- Một mã lạ có thể chuyển thành trạng thái phổ biến nhất.

Một cờ có thể có ba trạng thái “có”, “không”, “chưa biết”. Ép nó thành boolean hai giá trị có thể làm mất thông tin.

Mã chưa biết nên đi vào luồng ngoại lệ hoặc trạng thái “chưa ánh xạ” được thiết kế rõ ràng. Tuyệt đối không tự coi mã chưa biết là trạng thái đã hoàn tất.

### 5.6. Chuỗi, Unicode và đối chiếu

Cần xét cả cách lưu và cách so sánh:

- Chuẩn hóa Unicode có thể cần cho tìm kiếm, nhưng không tự áp dụng lên khóa định danh nếu chưa xác nhận.
- Bỏ dấu hoặc chuyển thành chữ thường có thể làm hai giá trị khác nhau trở nên giống nhau.
- Giới hạn chuỗi theo byte khác giới hạn theo ký tự.
- Cắt chuỗi để vừa cột đích có thể phá mã hoặc làm trùng khóa.
- Collation khác nhau có thể đổi kết quả sắp xếp, so sánh và kiểm tra duy nhất.

Nên giữ giá trị gốc ở vùng tiếp nhận được bảo vệ và tạo trường chuẩn hóa riêng khi cần. Quyền lưu, thời hạn giữ và quyền truy cập dữ liệu nhạy cảm vẫn phải tuân theo chính sách; “giữ raw” không có nghĩa được giữ vô hạn.

### 5.7. Quan hệ, cấu trúc lồng nhau và lịch sử

Khi làm phẳng mảng JSON, một dòng nguồn có thể tạo nhiều dòng đích. Cần giữ khóa cha, định danh phần tử và ý nghĩa thứ tự nếu thứ tự có giá trị.

Với dimension có lịch sử hiệu lực, tra cứu khóa thay thế phải phù hợp với thời gian sự kiện. Ví dụ:

```text
customer_business_key khớp
AND valid_from <= event_at
AND event_at < valid_to
```

Khoảng nửa mở `[valid_from, valid_to)` giúp tránh khớp cả hai phiên bản tại ranh giới. Bản ghi hiện hành không có `valid_to` cần một quy ước riêng, chẳng hạn coi cận trên là vô hạn.

Kết quả tra cứu phải có đúng một phiên bản phù hợp. Không có phiên bản hoặc có nhiều phiên bản đều là vấn đề cần xử lý. Chọn đại một dòng bằng `LIMIT 1` sẽ che giấu lỗi lịch sử.

## 6. Tình huống xuyên suốt: chuyển giao dịch bán hàng vào kho dữ liệu

### 6.1. Dữ kiện và giả định đã chốt

Đây là bộ dữ liệu minh họa độc lập để thực hành, không phải dữ liệu của một hệ thống thực.

Nguồn `LEGACY_POS` có quy ước:

- Mỗi dòng là trạng thái hiện tại của một giao dịch tại một chi nhánh.
- `transaction_no` chỉ duy nhất trong chi nhánh; cùng mã có thể xuất hiện ở chi nhánh khác.
- `total_kvnd` là chuỗi số không âm, đơn vị nghìn VND, dấu chấm thập phân, tối đa ba chữ số sau dấu chấm.
- Cho phép tối đa 12 chữ số ở phần nguyên. Không chấp nhận dấu phẩy, số mũ hoặc dấu âm.
- `kind`: `S` là bán hàng, `R` là hoàn trả. Hoàn trả được nguồn lưu số tiền dương.
- `status_code`: `N` là mới tạo, `P` là đã ghi nhận, `C` là đã hủy.
- `event_local` có định dạng chính xác `YYYY-MM-DDTHH:MM:SS`, là giờ tại `Asia/Ho_Chi_Minh`.
- `customer_code = ""` nghĩa là khách vãng lai; các mã khác được giữ nguyên. Không tự bỏ số 0, đổi hoa thường hoặc cắt khoảng trắng trong định danh.
- Không có quy đổi tiền tệ, làm tròn hoặc phân bổ tiền trong tình huống này.

Đích `fct_sales` giữ cùng grain trạng thái hiện tại. Khóa nghiệp vụ là:

```text
(source_system, branch_code, transaction_no)
```

Đích lưu giao dịch đã hủy để truy vết. Chỉ giao dịch `POSTED` được tính vào doanh thu thuần của tình huống.

### 6.2. Các trường đích chính

| Trường đích | Ý nghĩa |
|---|---|
| `source_system` | Hằng `LEGACY_POS` |
| `branch_code`, `transaction_no` | Định danh nguồn, giữ nguyên |
| `customer_business_key` | Mã khách hàng; `NULL` với khách vãng lai |
| `amount_vnd` | Trị tuyệt đối của số tiền, `DECIMAL(20,0)` |
| `signed_amount_vnd` | Dương với bán hàng, âm với hoàn trả |
| `currency_code` | Hằng `VND` theo hợp đồng của nguồn này |
| `status` | `NEW`, `POSTED` hoặc `CANCELLED` |
| `event_at` | Thời điểm sự kiện, biểu diễn thống nhất theo UTC |
| `business_date` | Ngày nghiệp vụ tại múi giờ nguồn |
| `mapping_version` | Phiên bản đặc tả đã dùng |
| `source_record_ref` | Tham chiếu bản ghi gốc phục vụ truy vết |

`amount_vnd` và `signed_amount_vnd` không có cùng ý nghĩa. Trường thứ nhất dùng để đối chiếu độ lớn; trường thứ hai dùng để tổng hợp có xét chiều giao dịch.

### 6.3. Bảng mapping rút gọn

| ID | Nguồn | Đích | Quy tắc | Khi không hợp lệ |
|---|---|---|---|---|
| M01 | Metadata nguồn | `source_system` | Gán `LEGACY_POS` | Chặn nếu nguồn không đúng hợp đồng |
| M02 | Chi nhánh, mã giao dịch | Khóa nghiệp vụ | Giữ nguyên, bắt buộc có giá trị | Cách ly khóa thiếu hoặc sai quy ước |
| M03 | `customer_code` | `customer_business_key` | Chuỗi rỗng → `NULL`; mã khác giữ nguyên | Không tự ghép khách hàng theo tên |
| M04 | `total_kvnd` | `amount_vnd` | Kiểm tra định dạng rồi nhân 1000 | Cách ly, không đoán dấu phân cách |
| M05 | `kind`, M04 | `signed_amount_vnd` | `S`: +amount; `R`: −amount | Cách ly mã ngoài tập |
| M06 | `status_code` | `status` | `N→NEW`, `P→POSTED`, `C→CANCELLED` | Cách ly mã chưa ánh xạ |
| M07 | `event_local` | `event_at` | Parse nghiêm ngặt, gắn múi giờ nguồn, đổi sang UTC | Cách ly thời gian không hợp lệ |
| M08 | `event_local` | `business_date` | Lấy ngày theo giờ nghiệp vụ nguồn | Không suy ra từ ngày UTC |
| M09 | Thông tin chạy | Metadata truy vết | Gắn phiên bản mapping và tham chiếu nguồn | Chặn nếu thiếu khả năng truy vết |

Khóa trùng trong cùng snapshot là lỗi grain cần điều tra, không phải tín hiệu để tự chọn một dòng. Trong CDC, nhiều phiên bản cùng khóa có thể hợp lệ nhưng phải có thứ tự thay đổi và quy tắc hợp nhất riêng.

### 6.4. Đặc tả dạng máy đọc được

Đoạn YAML sau là ví dụ minh họa tài liệu mapping, không phải cú pháp cấu hình mặc định của dbt hay Spark:

```yaml
mapping_id: legacy_pos_sales
version: "1.0"
source_system: LEGACY_POS
target_grain:
  description: current_state_per_transaction
  key: [source_system, branch_code, transaction_no]

rules:
  - id: M04
    source: total_kvnd
    target: amount_vnd
    source_unit: thousand_VND
    target_type: "decimal(20,0)"
    target_unit: VND
    accepted_pattern: "^[0-9]{1,12}([.][0-9]{1,3})?$"
    expression: "decimal(total_kvnd) * 1000"
    rounding: forbidden
    on_invalid: quarantine

  - id: M05
    source: kind
    target: signed_amount_vnd
    cases:
      S: amount_vnd
      R: "-amount_vnd"
    on_unknown: quarantine

  - id: M06
    source: status_code
    target: status
    values:
      N: NEW
      P: POSTED
      C: CANCELLED
    on_unknown: quarantine

  - id: M07
    source: event_local
    target: event_at
    source_format: "YYYY-MM-DDTHH:MM:SS"
    source_timezone: Asia/Ho_Chi_Minh
    target_timezone: UTC
    on_invalid: quarantine
```

Một đặc tả có cấu trúc chỉ trở thành quy tắc thực thi khi pipeline đọc hoặc triển khai nó. Cần liên kết phiên bản đặc tả với phiên bản code và kiểm thử để tránh tài liệu nói một cách, job chạy một cách khác.

## 7. Triển khai theo các lớp có thể kiểm tra

### 7.1. Tách tiếp nhận, kiểm tra và công bố

Một luồng phù hợp với cả kho dữ liệu và lakehouse:

```text
Nguồn
  → vùng tiếp nhận dữ liệu gốc + metadata
  → chuẩn hóa biểu diễn và kiểm tra hợp đồng
      ├─ hợp lệ → ánh xạ nghiệp vụ → kiểm tra đích → bảng công bố
      └─ không hợp lệ → vùng cách ly + mã lỗi + tham chiếu nguồn
```

Không để cùng một biểu thức vừa đoán định dạng, vừa sửa lỗi, vừa tính doanh thu. Tách lớp giúp:

- Giải thích tại sao một dòng bị loại.
- Chạy lại dữ liệu sau khi sửa mapping.
- Đối chiếu kết quả của hai phiên bản chuyển đổi.
- Phân biệt lỗi nguồn với lỗi triển khai.

Dữ liệu cách ly cũng cần kiểm soát truy cập. Log lỗi nên ghi mã lỗi và tham chiếu cần thiết, không sao chép toàn bộ thông tin nhạy cảm vào log vận hành.

### 7.2. Ví dụ SQL cho tiền và trạng thái

Đoạn dưới minh họa cú pháp PostgreSQL trên một bảng tiếp nhận `landing_sales`. Nó chỉ thể hiện M04, M05 và M06; không phải pipeline hoàn chỉnh, chưa kiểm tra khóa, khách hàng hoặc thời gian.

```sql
WITH checked AS (
    SELECT
        r.*,
        CASE
            WHEN total_kvnd ~ '^[0-9]{1,12}([.][0-9]{1,3})?$'
            THEN (total_kvnd::numeric * 1000)::numeric(20, 0)
            ELSE NULL
        END AS amount_vnd,
        CASE status_code
            WHEN 'N' THEN 'NEW'
            WHEN 'P' THEN 'POSTED'
            WHEN 'C' THEN 'CANCELLED'
            ELSE NULL
        END AS mapped_status
    FROM landing_sales AS r
),
classified AS (
    SELECT
        checked.*,
        CASE kind
            WHEN 'S' THEN amount_vnd
            WHEN 'R' THEN -amount_vnd
            ELSE NULL
        END AS signed_amount_vnd,
        CASE
            WHEN amount_vnd IS NULL THEN 'INVALID_AMOUNT_FORMAT'
            WHEN kind IS NULL OR kind NOT IN ('S', 'R')
                THEN 'UNKNOWN_TRANSACTION_KIND'
            WHEN mapped_status IS NULL THEN 'UNKNOWN_STATUS'
            ELSE NULL
        END AS primary_error_code
    FROM checked
)
SELECT *
FROM classified;
```

Các điểm cần chú ý:

- Chỉ cast trong nhánh đã qua kiểm tra định dạng và giới hạn độ dài.
- Tối đa ba chữ số thập phân của đơn vị nghìn VND bảo đảm kết quả sau nhân 1000 là số nguyên VND. Không có bước làm tròn.
- Giá trị `12,5` bị từ chối, không tự chuyển thành `12.5` hoặc `125`.
- `primary_error_code` chỉ thể hiện lỗi ưu tiên đầu tiên. Triển khai thực tế có thể thu thập nhiều lỗi cho một dòng.
- Dòng không có lỗi trong đoạn SQL này chưa đủ điều kiện công bố. Các quy tắc khác vẫn phải được kiểm tra.
- Khi chuyển sang Spark SQL hoặc hệ quản trị khác, phải triển khai lại theo ngữ nghĩa tương đương và chạy cùng bộ dữ liệu kiểm thử. Không giả định mọi hàm cast, regex hoặc chế độ xử lý lỗi đều giống nhau.

Ví dụ chuyển một giờ đã được xác nhận hợp lệ thành thời điểm trong PostgreSQL:

```sql
SELECT
    TIMESTAMP '2025-03-08 10:30:00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh' AS event_at;
```

Kết quả là giá trị có kiểu `timestamp with time zone`, biểu diễn cùng thời điểm với `2025-03-08T03:30:00Z`. Cách hiển thị có thể phụ thuộc múi giờ phiên làm việc. Biểu thức này không thay thế bộ kiểm tra nghiêm ngặt định dạng chuỗi đầu vào.

### 7.3. Khóa thay thế và tra cứu dimension

Nếu đích cần `customer_sk`, không dùng trực tiếp `customer_code` làm khóa đó.

Cần xác định:

1. Mã nghiệp vụ thuộc hệ thống nào?
2. Dimension lưu hiện tại hay lịch sử?
3. Khách vãng lai dùng `NULL` hay một thành viên dimension được thiết kế riêng?
4. Khách hàng đến muộn được cách ly, chờ bổ sung hay dùng thành viên tạm?
5. Có được cập nhật lại khóa sau khi dimension đến không?

Một giá trị “unknown customer” có thể phù hợp về kỹ thuật, nhưng phải theo dõi số lượng và có cơ chế sửa nếu nó chỉ là trạng thái tạm. Không gộp khách vãng lai hợp lệ với lỗi mất tham chiếu rồi coi cả hai là cùng một vấn đề.

## 8. Chất lượng và đối soát phải bám theo ngữ nghĩa

### 8.1. Kiểm thử theo nhiều tầng

| Tầng | Kiểm tra | Lỗi có thể bắt được |
|---|---|---|
| Cấu trúc | Cột bắt buộc, kiểu, trường mới hoặc thiếu | Schema drift |
| Bản ghi | Định dạng tiền, miền mã, thời gian hợp lệ | Giá trị không chuyển đổi được |
| Grain | Duy nhất theo khóa nghiệp vụ | Trùng giao dịch hoặc nối nhân dòng |
| Quan hệ | Tra cứu dimension có đúng một kết quả | Khóa mồ côi, lịch sử chồng lấn |
| Bất biến nghiệp vụ | Dấu tiền khớp loại giao dịch | Hoàn trả bị cộng dương |
| Đối soát tập dữ liệu | Đếm, tổng, phân bố theo lát cắt | Thiếu phân vùng, loại nhầm trạng thái |
| Chạy lại | Cùng đầu vào và phiên bản cho cùng kết quả | Không có tính xác định, nạp trùng |

Với dbt, có thể đưa các ràng buộc như `not_null`, `accepted_values`, quan hệ tham chiếu và các truy vấn kiểm thử tùy chỉnh vào dự án. Khóa ghép cần kiểm thử tính duy nhất của cả bộ khóa, không kiểm thử từng cột độc lập.

Với Spark, các quy tắc tương tự cần được tính trên dữ liệu phân tán và trả về số dòng lỗi, tỷ lệ lỗi, mẫu tham chiếu cần điều tra. Không chỉ xem vài dòng trong notebook rồi kết luận toàn bộ batch hợp lệ.

### 8.2. Phương trình bảo toàn số lượng

Khi một dòng nguồn được phân loại vào đúng một trong hai tập hợp hợp lệ hoặc cách ly:

```text
Số dòng nguồn = số dòng được chấp nhận + số dòng cách ly
```

Nếu có dòng bị lọc có chủ đích, phải thêm nhóm đó vào phương trình và ghi rõ lý do. Không đếm một dòng nhiều lỗi thành nhiều dòng cách ly.

Phương trình này áp dụng ở tầng phân loại của một snapshot cùng grain. Nó không khẳng định số dòng CDC bằng số dòng trong bảng trạng thái hiện tại, hoặc số đơn hàng bằng số dòng hàng sau khi tách.

### 8.3. Không so tổng nguồn thô với tổng đích đã đổi nghĩa

Trong tình huống này:

```text
Doanh thu thuần kỳ vọng
  = tổng(total_kvnd × 1000 × hệ số chiều giao dịch)
    của các dòng hợp lệ có status_code = P

Hệ số: S → +1; R → -1
```

Đối soát phải dùng cùng:

- Phạm vi dữ liệu và ranh giới snapshot.
- Điều kiện hợp lệ.
- Điều kiện trạng thái.
- Đơn vị và tiền tệ.
- Grain và quy tắc loại trùng.
- Múi giờ và ngày nghiệp vụ.

Nên đối soát theo chi nhánh, ngày nghiệp vụ, loại giao dịch và trạng thái. Một tổng toàn hệ thống có thể khớp dù một chi nhánh bị thiếu và chi nhánh khác bị nạp trùng với giá trị bù nhau.

Nếu dùng checksum hoặc hash, phải xác định cùng thứ tự trường, biểu diễn `NULL`, precision số và cách biểu diễn thời gian. Hash của bản ghi thô không thể so trực tiếp với hash của bản ghi đã đổi đơn vị và đổi schema.

## 9. Mapping trong nạp theo lô, CDC và vận hành DataOps

### 9.1. Giữ nhất quán giữa snapshot và thay đổi tiếp theo

Luồng snapshot ban đầu và luồng CDC phải dùng cùng quy tắc nghiệp vụ hoặc phiên bản chuyển tiếp được thiết kế rõ ràng.

Nếu snapshot coi `C` là `CANCELLED`, CDC không được dùng một bảng mã khác khiến cùng trạng thái thành `COMPLETED`.

Với CDC cần thêm:

- Metadata thao tác: thêm, sửa, xóa.
- Định danh nguồn và vị trí hoặc thứ tự thay đổi đáng tin cậy.
- Quy tắc áp dụng bản cập nhật đến muộn hoặc sai thứ tự.
- Quy tắc xử lý bản ghi trước và sau thay đổi nếu nguồn cung cấp.
- Liên kết ranh giới giữa snapshot và CDC để không có khoảng trống hoặc áp dụng lặp.

Không dùng thời gian nạp làm thứ tự nghiệp vụ mặc định. Hai sự kiện có thể đến ngược thứ tự.

### 9.2. Chạy lại không được nhân bản dữ liệu

Cần phân biệt:

- **Tính xác định:** cùng đầu vào, mapping và dữ liệu tham chiếu phải tạo cùng đầu ra.
- **Tính lũy đẳng:** áp dụng lại cùng thay đổi không tạo thêm tác dụng ngoài ý muốn.

Một phép biến đổi có thể xác định nhưng thao tác append vẫn tạo bản sao khi chạy lại. Bảng trạng thái hiện tại cần cơ chế upsert hoặc thay thế phạm vi phù hợp với khóa và thứ tự phiên bản.

Các tra cứu phụ thuộc trạng thái hiện tại như “lấy khách hàng mới nhất” làm giảm khả năng tái lập dữ liệu lịch sử. Nếu cần tái lập, lưu phiên bản dữ liệu tham chiếu hoặc tra cứu theo khoảng hiệu lực đã chốt.

### 9.3. Xóa không đồng nghĩa hủy giao dịch

Trong bộ dữ liệu ví dụ, `CANCELLED` là trạng thái nghiệp vụ và vẫn được giữ ở đích.

Một sự kiện xóa từ CDC là chuyện khác. Nó có thể xuất phát từ xóa vật lý, dọn dữ liệu nguồn hoặc thay đổi quyền lưu giữ. Quy tắc xử lý phải được xác nhận theo mục đích bảng đích và chính sách dữ liệu.

Không tự biến mọi xóa thành hoàn trả hoặc mọi hủy thành xóa vật lý.

### 9.4. Phiên bản, lineage và giám sát

Mỗi lần công bố nên truy được:

- Phiên bản mapping và code triển khai.
- Snapshot, batch hoặc khoảng vị trí CDC nguồn.
- Phiên bản dữ liệu tham chiếu và bảng mã nếu có.
- Thời điểm xử lý, số lượng nhận, chấp nhận, cách ly và công bố.
- Kết quả kiểm thử, đối soát và ngoại lệ đã được chấp thuận.

Lineage cần trả lời được: “Cột doanh thu này đến từ trường nào, qua công thức nào, ở phiên bản nào?” Chỉ biết tên job chạy trước tên job khác chưa đủ để giải thích sai lệch số liệu.

Giám sát có thể theo dõi tỷ lệ mã chưa ánh xạ, lỗi cast, khóa không tìm thấy, trùng khóa, sai lệch đối soát và độ trễ. Ngưỡng cảnh báo phải được chốt theo mức ảnh hưởng, không mặc định chấp nhận mọi lỗi dưới một tỷ lệ tùy ý.

## 10. Thay đổi schema và thay đổi ý nghĩa cần xử lý khác nhau

| Thay đổi nguồn | Rủi ro | Cách xử lý cần cân nhắc |
|---|---|---|
| Thêm cột tùy chọn | Có thể không phá luồng hiện tại | Ghi nhận drift, đánh giá trước khi công bố cột |
| Đổi tên cột | Mapping không còn tìm thấy dữ liệu | Cập nhật hợp đồng và kiểm thử |
| Tăng scale tiền | Làm tròn hoặc mất precision | Chốt chính sách mới trước khi nhận dữ liệu |
| Thêm mã trạng thái | Dữ liệu không có nghĩa ở đích | Bổ sung bảng mã, không tự chọn mặc định |
| Giữ tên cột nhưng đổi đơn vị | Số liệu sai mà schema vẫn hợp lệ | Phiên bản hóa ý nghĩa và khoảng hiệu lực |
| Đổi phạm vi duy nhất của khóa | Va chạm hoặc gộp nhầm thực thể | Xem lại khóa và chiến lược migration |
| Đổi múi giờ ghi nhận | Lệch thời điểm hoặc ngày nghiệp vụ | Quy tắc theo nguồn và thời kỳ rõ ràng |

**Schema không đổi không chứng minh ý nghĩa không đổi.**

Khi sửa quy tắc, cần quyết định dữ liệu cũ có phải tính lại không. Nếu tính lại, ghi rõ phạm vi và cách đối soát. Nếu không tính lại, người dùng đích phải phân biệt được các phiên bản có ý nghĩa khác nhau.

## 11. Thực hành tự giải

### 11.1. Dữ liệu đầu vào

Dùng toàn bộ giả định ở mục 6. Mỗi ô `""` dưới đây là chuỗi rỗng thật của trường khách hàng.

| Dòng | branch_code | transaction_no | customer_code | total_kvnd | kind | status_code | event_local |
|---|---|---|---|---|---|---|---|
| A | VN-HN | T0001 | C-001 | 1250.500 | S | P | 2025-03-08T10:30:00 |
| B | VN-HN | T0002 | "" | 250.000 | R | P | 2025-03-08T11:00:00 |
| C | VN-HCM | T0001 | C-002 | 12,5 | S | P | 2025-03-08T11:15:00 |
| D | VN-HN | T0003 | C-001 | 100.000 | S | C | 2025-03-08T12:00:00 |

Giả sử tất cả định danh và thời gian trong bảng đều hợp lệ. Chưa cần sinh `customer_sk`; chỉ ánh xạ `customer_business_key`.

### 11.2. Yêu cầu

1. Xác định dòng chấp nhận và dòng cách ly, kèm lý do.
2. Tính `amount_vnd`, `signed_amount_vnd`, `status`, `event_at` và `business_date` cho từng dòng chấp nhận.
3. Kiểm tra khóa nghiệp vụ có bị trùng không.
4. Tính tổng số tiền có dấu của toàn bộ dòng hợp lệ và doanh thu thuần `POSTED`.
5. Viết ba kiểm thử giúp phát hiện lỗi mà số dòng vẫn có thể không đổi.
6. Giải thích vì sao không được tự sửa `12,5`.
7. Nếu C được chủ nguồn xác nhận là `12.500` nghìn VND, mô tả cách sửa và chạy lại mà vẫn truy vết được giá trị ban đầu.

## 12. Tự đối chiếu

### 12.1. Kết quả chuyển đổi

| Dòng | Kết quả | amount_vnd | signed_amount_vnd | status | event_at theo UTC |
|---|---|---:|---:|---|---|
| A | Chấp nhận | 1.250.500 | 1.250.500 | POSTED | 2025-03-08T03:30:00Z |
| B | Chấp nhận | 250.000 | -250.000 | POSTED | 2025-03-08T04:00:00Z |
| C | Cách ly: INVALID_AMOUNT_FORMAT | Không công bố | Không công bố | Không công bố | Không công bố |
| D | Chấp nhận | 100.000 | 100.000 | CANCELLED | 2025-03-08T05:00:00Z |

Trong bảng kết quả, dấu chấm ở các số tiền là dấu phân cách hàng nghìn để người đọc dễ xem, không phải định dạng chuỗi tiền đầu vào.

- `business_date` của A, B, D đều là `2025-03-08`.
- Khách hàng của B là `NULL` theo quy ước khách vãng lai, không phải lỗi mất tham chiếu.
- A và C có cùng `transaction_no` nhưng khác chi nhánh. Điều đó không vi phạm khóa ghép.
- Sau phân loại có 4 dòng nguồn = 3 dòng chấp nhận + 1 dòng cách ly.
- Tổng số tiền có dấu của các dòng hợp lệ: 1.250.500 − 250.000 + 100.000 = **1.100.500 VND**.
- Doanh thu thuần chỉ tính `POSTED`: 1.250.500 − 250.000 = **1.000.500 VND**.

D vẫn có số tiền có dấu để truy vết độ lớn của giao dịch đã hủy, nhưng không được tính vào chỉ tiêu doanh thu của tình huống.

### 12.2. Các kiểm thử phù hợp

Ví dụ:

- A phải chuyển đúng từ `1250.500` nghìn VND thành `1250500` VND.
- B phải mang dấu âm và giữ độ lớn `250000` VND.
- A phải thành `03:30:00Z`, không phải `10:30:00Z`.
- D phải ở trạng thái `CANCELLED` và bị loại khỏi phép tính doanh thu `POSTED`.
- Khóa ghép phải duy nhất; không được kiểm thử `transaction_no` duy nhất trên mọi chi nhánh.
- C phải nằm trong tập cách ly có tham chiếu nguồn và mã lỗi, không được biến mất khỏi đối soát.

Các lỗi đổi đơn vị, đảo dấu và gắn sai múi giờ đều có thể giữ nguyên số dòng. Vì vậy, kiểm tra số dòng một mình không đủ.

### 12.3. Sửa dữ liệu C

`12,5` không tuân theo hợp đồng. Không thể biết chắc dấu phẩy biểu diễn thập phân, dấu phân cách hay lỗi nhập chỉ từ chuỗi đó.

Nếu chủ nguồn xác nhận giá trị đúng là `12.500` nghìn VND:

- Ghi nhận giá trị ban đầu, giá trị sửa, căn cứ và phiên bản sửa trong cơ chế điều chỉnh được phép.
- Không sửa âm thầm bản sao dữ liệu gốc vốn dùng cho đối soát.
- Chạy lại đúng bản ghi hoặc phạm vi bị ảnh hưởng bằng mapping đã xác định.
- Kiểm tra khóa và trạng thái để không nạp hai lần.
- C chuyển thành `12500` VND, trạng thái `POSTED`, thời điểm `2025-03-08T04:15:00Z`.
- Sau sửa, 4 dòng đều hợp lệ; doanh thu thuần mới là **1.013.000 VND**. Tổng số tiền có dấu gồm cả D là **1.113.000 VND**.

Đây là một kết quả sau điều chỉnh dữ liệu nguồn có căn cứ, không phải bằng chứng rằng pipeline nên tự đoán và sửa mọi dấu phẩy.

## 13. Checklist trước khi chấp nhận một mapping

- [ ] Mỗi bảng đích có grain và khóa nghiệp vụ rõ ràng.
- [ ] Từng trường quan trọng có định nghĩa, đơn vị, tính bắt buộc và nguồn gốc.
- [ ] Mã trạng thái, giá trị thiếu, dấu tiền và thời gian đã có quy tắc cụ thể.
- [ ] Các phép nối không gây nhân dòng ngoài dự kiến.
- [ ] Mọi chuyển đổi làm mất thông tin đều được ghi nhận và chấp thuận.
- [ ] Giá trị ngoài hợp đồng được cách ly hoặc xử lý theo chính sách, không sửa âm thầm.
- [ ] Có kiểm thử cả dữ liệu bình thường, biên và không hợp lệ.
- [ ] Đối soát dùng cùng grain, trạng thái, đơn vị, múi giờ và ranh giới dữ liệu.
- [ ] Snapshot và CDC nhất quán về phiên bản mapping và quy tắc hợp nhất.
- [ ] Chạy lại không tạo bản sao hoặc đổi kết quả ngoài phạm vi dự kiến.
- [ ] Có metadata phiên bản, lineage, số lượng và ngoại lệ phục vụ vận hành.
- [ ] Kết quả đã được người phụ trách nghiệp vụ xác nhận trước khi thay hệ thống báo cáo.

## Kết luận

Một migration đáng tin cậy giữ được ý nghĩa của dữ liệu khi cấu trúc thay đổi. Bắt đầu từ grain và hợp đồng đích, ghi quy tắc thành đặc tả có phiên bản, triển khai qua các lớp có thể kiểm tra, rồi đối soát theo cùng định nghĩa nghiệp vụ.

Trong Data Engineering, dbt, Spark, hệ điều phối và nền tảng lakehouse là công cụ thực thi. Chất lượng kết quả phụ thuộc vào việc quy tắc ánh xạ có rõ ràng, kiểm thử được và truy vết được hay không.
