# Thiết kế fixture nhỏ đại diện cho quy tắc và trường hợp biên

Một pipeline có thể chạy đúng với một triệu dòng ngẫu nhiên nhưng vẫn sai ở đúng mốc kết thúc ngày. Nó có thể loại được giá trị âm nhưng bỏ sót NULL, chọn đúng phiên bản khi đầu vào đã sắp xếp nhưng chọn sai khi bản sửa đến trước. Những lỗi này không nhất thiết cần một bản sao dữ liệu lớn để phát hiện. Chúng cần một tập dữ liệu kiểm thử được thiết kế đúng.

Fixture nhỏ có giá trị khi mỗi dòng mang một lý do tồn tại, kết quả kỳ vọng được xác định độc lập và lỗi phát sinh có thể giải thích ngay. Mục tiêu không phải thu nhỏ dữ liệu thật theo tỷ lệ, mà là chọn đủ các tình huống làm thay đổi hành vi của quy tắc.

Bài học này xây dựng một fixture đơn hàng từ hợp đồng đến đầu vào, đầu ra và phép kiểm thử. Qua đó, bạn sẽ thấy cách chọn giá trị biên, biểu diễn dữ liệu không hợp lệ, kiểm tra bản sửa và bản gửi lại, đồng thời giữ bộ kiểm thử ổn định khi chạy trong môi trường DataOps.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Chuyển mô tả nghiệp vụ thành các lớp dữ liệu tương đương và các mốc biên cần kiểm tra.
- Chọn một tập đầu vào nhỏ nhưng có khả năng phân biệt các cách triển khai đúng và sai.
- Viết đầu ra kỳ vọng không phụ thuộc vào chính hàm đang được kiểm thử.
- Tách fixture dữ liệu, trạng thái ban đầu, tham số thời gian và phụ thuộc bên ngoài.
- Kiểm tra đầy đủ dòng được nhận, dòng bị loại và dòng nằm ngoài phạm vi.
- Phân biệt kiểm thử logic với kiểm thử engine, tích hợp và hiệu năng.
- Quản lý fixture như một phần của hợp đồng dữ liệu, có tên, mục đích và phiên bản rõ ràng.

## 1. Fixture là điều kiện ban đầu có kiểm soát

Trong bài này, **fixture** là toàn bộ điều kiện cần chuẩn bị để chạy một ca kiểm thử theo cách lặp lại được. Nó không chỉ là một file CSV.

Một fixture có thể bao gồm:

| Thành phần | Ví dụ |
|---|---|
| Dữ liệu đầu vào | Các sự kiện đơn hàng giả lập |
| Dữ liệu tham chiếu | Hai mã khách hàng được phép |
| Trạng thái ban đầu | Bảng đích rỗng hoặc đã có một phiên bản đơn hàng |
| Tham số | Cửa sổ thời gian, giới hạn số tiền |
| Phụ thuộc được kiểm soát | Đồng hồ cố định, dịch vụ giả, đường dẫn tạm riêng |
| Kết quả kỳ vọng | Dòng nhận, dòng loại, mã lý do và dữ liệu không thay đổi |
| Dọn dẹp | Xóa tài nguyên riêng của ca kiểm thử khi kết thúc |

Tài liệu Python dùng khái niệm test fixture cho phần chuẩn bị và dọn dẹp phục vụ kiểm thử. Bài này áp dụng khái niệm đó vào dữ liệu và điều kiện chạy pipeline. [Tài liệu unittest](https://docs.python.org/3/library/unittest.html).

Cần phân biệt ba thứ:

- **Fixture đầu vào:** dữ liệu và trạng thái được chuẩn bị.
- **Ca kiểm thử:** hành động chạy cùng điều kiện cần xác nhận.
- **Oracle kiểm thử:** căn cứ xác định kết quả nào là đúng.

Một fixture có thể phục vụ nhiều ca kiểm thử. Tuy nhiên, chia sẻ cùng một đối tượng dữ liệu có thể gây ảnh hưởng chéo nếu một ca sửa nó. Chia sẻ định nghĩa không có nghĩa phải chia sẻ trạng thái có thể bị thay đổi.

### 1.1. “Đại diện” cho hành vi, không chỉ cho phân bố

Một mẫu ngẫu nhiên phản ánh phân bố thông thường có thể hữu ích cho phân tích hoặc thử tải. Nhưng nếu giá trị âm chỉ xuất hiện rất hiếm, mẫu nhỏ có thể không chứa nó. Nếu mốc kết thúc cửa sổ chính xác tới microsecond, xác suất rút đúng giá trị biên còn thấp hơn.

Đối với kiểm thử logic, “đại diện” nghĩa là có đại diện cho các **nhánh hành vi quan trọng**:

- Dữ liệu hợp lệ ở bên trong miền.
- Giá trị ở ngay biên.
- Giá trị ngay ngoài biên.
- Giá trị chưa biết hoặc thiếu.
- Dữ liệu có cú pháp đúng nhưng không thỏa quy tắc.
- Dữ liệu có cú pháp sai.
- Tình huống xung đột, lặp lại hoặc thứ tự khác nhau.

Một fixture có thể chủ động chứa nhiều lỗi hơn dữ liệu thực tế. Điều đó không làm nó kém giá trị nếu mục đích là kiểm tra quy tắc, chứ không phải ước lượng tỷ lệ lỗi thực tế.

### 1.2. Nhỏ không có nghĩa là ít dòng bằng mọi giá

Nếu gộp ba lỗi vào cùng một dòng, bạn có thể giảm số dòng nhưng mất khả năng biết nhánh nào được kiểm tra. Ví dụ, một đơn vừa thiếu khách hàng, vừa có số tiền âm, vừa không có múi giờ chỉ chứng minh được mã lý do ưu tiên đầu tiên.

Một bộ nhỏ tốt thường có:

- Các ca riêng tập trung vào từng quy tắc.
- Một ca tổng hợp ngắn để kiểm tra tương tác giữa các bước.
- Một số ca có nhiều lỗi để kiểm tra thứ tự ưu tiên khi đó là một phần hợp đồng.
- Tên và mô tả đủ để người khác hiểu tại sao dữ liệu có hình dạng đó.

Tối ưu cho khả năng giải thích và phát hiện lỗi. Một dòng khó hiểu không tự tốt hơn hai dòng rõ ràng.

## 2. Bắt đầu từ hợp đồng, rồi mới tạo dòng dữ liệu

Trước khi viết fixture, hãy viết các quyết định mà pipeline phải tuân thủ.

Một mô tả như “lấy đơn mới nhất và bỏ dòng không hợp lệ” còn thiếu nhiều chi tiết:

- Mới nhất theo phiên bản, thời điểm sự kiện hay thời điểm thu thập?
- Nếu hai dòng có cùng phiên bản nhưng nội dung khác nhau thì sao?
- Nếu phiên bản mới nhất không hợp lệ, có lấy lại bản cũ không?
- Nếu một giá trị NULL, mã rỗng và mã không tồn tại cùng xuất hiện, chúng có chung lý do không?
- Đầu ra cần thứ tự ổn định hay chỉ cần tập dòng giống nhau?
- Cửa sổ thời gian có bao gồm mốc kết thúc không?

Nếu chưa quyết định, fixture chỉ có thể ghi nhận điều đang được triển khai, chưa chứng minh điều đó đúng với nhu cầu.

### 2.1. Lập bảng quyết định

Một bảng quyết định ngắn có thể như sau:

| Quy tắc | Đầu vào quan trọng | Hành vi đúng |
|---|---|---|
| Giới hạn số tiền | Số nguyên trong khoảng đóng 0 đến 10.000 | Nhận cả 0 và 10.000 |
| Cú pháp số tiền | Chuỗi số nguyên ASCII, có thể có dấu trừ | Không nhận chuỗi thập phân hoặc khoảng trắng |
| Khách hàng | Mã có trong tập tham chiếu | Mã thiếu và mã lạ có lý do khác nhau |
| Thời gian | Timestamp có offset, chuẩn hóa UTC | Không tự suy diễn múi giờ cho timestamp thiếu offset |
| Cửa sổ | Bắt đầu bao gồm, kết thúc không bao gồm | Nhận đúng start; loại khỏi phạm vi đúng end |
| Phiên bản | Lấy revision lớn nhất theo đơn | Không dựa vào thứ tự dòng |
| Gửi lại | Bản mới nhất được gửi lại y hệt | Không tạo thêm đơn ở đầu ra |
| Xung đột | Cùng đơn, cùng revision lớn nhất, nội dung khác | Từ chối đơn đó |
| Bản sửa lỗi | Bản mới nhất không hợp lệ | Không quay về bản cũ hợp lệ |
| Tính thuần | Không có tác dụng phụ | Không sửa dữ liệu đầu vào |

Bảng trên đã gợi ý các dòng cần có. Mỗi dòng fixture sau này nên trỏ được về ít nhất một quyết định trong bảng.

### 2.2. Phân lớp tương đương

Hai đầu vào thuộc cùng một lớp tương đương nếu, đối với quy tắc đang xét, chúng được kỳ vọng có cùng loại hành vi.

Với số tiền từ 0 đến 10.000:

| Lớp | Ví dụ | Kết quả |
|---|---|---|
| Cú pháp không hợp lệ | `"1.5"`, `"abc"` | INVALID_AMOUNT |
| Số nguyên dưới miền | `"-1"` | AMOUNT_OUT_OF_RANGE |
| Trong miền | `"250"` | Nhận nếu các quy tắc khác đạt |
| Trên miền | `"10001"` | AMOUNT_OUT_OF_RANGE |
| Thiếu giá trị | `None` | INVALID_AMOUNT theo hợp đồng bài này |

Không cần đưa mọi số trong miền vào fixture. Nhưng chỉ đưa số 250 cũng chưa kiểm tra được điều kiện `>=` hay `>` ở biên 0.

### 2.3. Chọn ba điểm quanh một biên

Với biên số nguyên ở 0 và 10.000, tập gợi ý là:

```text
-1, 0, 1
9999, 10000, 10001
```

Đơn vị nhỏ nhất có ý nghĩa quyết định “ngay trước” và “ngay sau”. Nếu hệ thống chỉ lưu thời gian đến millisecond, đừng dùng một microsecond làm biên kiểm thử rồi giả định engine giữ nguyên độ chính xác. Nếu số tiền được lưu theo đơn vị nguyên nhỏ nhất, không thay nó bằng số thực nhị phân chỉ để viết ngắn hơn.

Một fixture tổng hợp không nhất thiết chứa cả sáu số. Có thể để fixture tổng hợp kiểm tra 0, 10.000, -1 và 10.001; các điểm 1 và 9.999 nằm trong ca kiểm thử tham số hóa riêng.

## 3. Hợp đồng của tình huống học tập

**Tất cả mã đơn, mã khách hàng, thời điểm, giới hạn và quy tắc dưới đây là dữ liệu giả lập để học. Không có dữ liệu cá nhân hoặc quy tắc đã được phê duyệt của một doanh nghiệp thực tế.**

Pipeline học tập nhận một microbatch sự kiện đơn hàng và tạo ba đầu ra:

1. `accepted`: phiên bản đơn hợp lệ nằm trong cửa sổ.
2. `rejected`: đơn không thể nhận do vi phạm quy tắc.
3. `outside`: phiên bản đơn hợp lệ nhưng nằm ngoài cửa sổ.

Phạm vi bài này là một hàm biến đổi trong bộ nhớ. Nó không ghi bảng, không quản lý checkpoint, không gửi cảnh báo và không bảo đảm điều gì về trạng thái của batch trước.

### 3.1. Lược đồ đầu vào

| Trường | Ý nghĩa | Hợp đồng |
|---|---|---|
| order_id | Khóa đơn giả lập | Chuỗi không rỗng, không chỉ có khoảng trắng |
| revision | Phiên bản của đơn trong batch | Số nguyên dương; boolean không được coi là số phiên bản |
| customer_id | Mã khách hàng của phiên bản đó | Chuỗi hoặc NULL; đối chiếu chính xác |
| amount_minor | Số tiền dạng thô | Chuỗi số nguyên ASCII hoặc giá trị không hợp lệ cần kiểm tra |
| event_time | Thời điểm nghiệp vụ dạng thô | Chuỗi timestamp có offset theo mẫu quy định |

`amount_minor` được đo bằng một đơn vị nguyên giả lập, gọi là **đơn vị nhỏ**. Giới hạn nhận là từ 0 đến 10.000 đơn vị nhỏ, bao gồm hai đầu. Không có chuyển đổi tiền tệ và không có phép tính thuế trong tình huống này.

Đối với dữ liệu thô, `"250"` hợp lệ còn số nguyên Python `250` không hợp lệ theo hợp đồng này. Đây là lựa chọn để kiểm tra bước phân tích cú pháp tại ranh giới dữ liệu. Nếu pipeline nhận cột đã được định kiểu số, fixture của tầng đó nên dùng kiểu số tương ứng, không sao chép nguyên quy ước chuỗi của tầng này.

### 3.2. Trình tự xử lý bắt buộc

1. Kiểm tra các trường điều khiển `order_id` và `revision`. Nếu không hợp lệ, toàn hàm báo lỗi đầu vào; không âm thầm tạo nhóm đơn không có khóa.
2. Gom các dòng theo `order_id`.
3. Lấy `revision` lớn nhất của mỗi đơn.
4. Nếu các dòng ở revision lớn nhất hoàn toàn giống nhau, xem là gửi lại cùng dữ liệu và chỉ xét một lần.
5. Nếu chúng khác nhau ở bất kỳ trường nào, ghi `REVISION_CONFLICT` cho đơn đó.
6. Với bản được chọn, kiểm tra khách hàng, cú pháp số tiền, miền số tiền và thời gian theo thứ tự này.
7. Nếu đạt các kiểm tra, xét cửa sổ thời gian.
8. Chuẩn hóa thời gian đầu ra về UTC; trả kết quả có thứ tự ổn định theo `order_id`.

**Không lọc bỏ bản mới nhất bị lỗi rồi quay về bản cũ.** Nếu revision 2 có số tiền âm, revision 1 hợp lệ không được “hồi sinh”. Nếu muốn một chính sách khác, phải thay hợp đồng và kết quả kỳ vọng.

Trong bài này, “gửi lại y hệt” nghĩa là các trường thô bằng nhau. Hai chuỗi timestamp khác offset nhưng cùng chỉ một thời điểm chưa được xem là payload y hệt để khử lặp. Chuẩn hóa tương đương ngữ nghĩa trước khử lặp là một thiết kế khác cần hợp đồng và fixture riêng.

### 3.3. Dữ liệu tham chiếu và cửa sổ cố định

```text
Khách hàng hợp lệ: C01, C02

Cửa sổ UTC:
  start = 2030-01-01T00:00:00Z
  end   = 2030-01-02T00:00:00Z

Điều kiện nhận theo thời gian:
  start <= event_time_utc < end
```

Khách hàng được so sánh đúng ký tự, có phân biệt hoa thường. Không tự cắt khoảng trắng hoặc đổi `c01` thành `C01`. `None` và chuỗi rỗng là thiếu khách hàng; chuỗi không rỗng nhưng không tồn tại là khách hàng không được biết đến.

Timestamp phải có dạng ngày–giờ với giây và offset, chẳng hạn `2030-01-01T07:00:00+07:00` hoặc `2030-01-01T00:00:00Z`. Phần giây lẻ nếu có từ một đến sáu chữ số. Bài này không xử lý tên múi giờ vùng, lịch đổi giờ theo mùa hoặc giây nhuận.

Python phân biệt datetime có thông tin múi giờ và datetime thiếu thông tin đó. Mã minh họa chủ động từ chối dạng thiếu offset, thay vì gán múi giờ máy đang chạy. [Tài liệu datetime](https://docs.python.org/3/library/datetime.html).

### 3.4. Thứ tự lý do từ chối

Một đơn có thể vi phạm nhiều quy tắc. Fixture sử dụng thứ tự sau để trả **một lý do chính**:

```text
REVISION_CONFLICT
MISSING_CUSTOMER
UNKNOWN_CUSTOMER
INVALID_AMOUNT
AMOUNT_OUT_OF_RANGE
INVALID_TIMESTAMP
```

Đây không phải thứ tự nghiêm trọng phổ quát. Nó chỉ giúp đầu ra của hàm xác định được. Hệ thống cần trả mọi lý do có thể chọn mô hình khác, nhưng phải kiểm tra cả danh sách và quy tắc sắp xếp của danh sách đó.

Dòng nằm ngoài cửa sổ chỉ được đưa vào `outside` sau khi đã hợp lệ. Vì vậy, một dòng có thời gian ngoài cửa sổ nhưng số tiền sai vẫn là `rejected` theo hợp đồng bài này. Cách sắp bước khác có thể cho kết quả khác và cần được nêu rõ.


## 4. Tạo fixture tổng hợp 17 dòng

Fixture chính có 13 khóa đơn và 17 dòng sự kiện. Một số đơn có nhiều dòng để kiểm tra chọn phiên bản, gửi lại và xung đột.

Trong bảng diễn giải, ký hiệu `T` nghĩa là `2030-01-01T12:00:00Z`. Mã Python ngay sau bảng sử dụng chuỗi đầy đủ, nên người học không cần một file dữ liệu khác để dựng lại fixture.

| Dòng | Đơn | Revision | Khách hàng | Số tiền thô | Thời gian | Mục đích |
|---:|---|---:|---|---|---|---|
| 1 | O01 | 1 | C01 | "250" | 2030-01-01T07:00:00+07:00 | Bản cũ |
| 2 | O01 | 2 | C01 | "300" | 2030-01-01T07:00:00+07:00 | Bản mới, đúng start UTC |
| 3 | O01 | 2 | C01 | "300" | 2030-01-01T07:00:00+07:00 | Gửi lại y hệt dòng 2 |
| 4 | O02 | 1 | C02 | "0" | 2030-01-01T23:59:59.999999Z | Biên số tiền dưới, ngay trước end |
| 5 | O03 | 1 | C01 | "10000" | 2030-01-01T08:00:00+07:00 | Biên số tiền trên, chuẩn hóa offset |
| 6 | O04 | 1 | C01 | "-1" | T | Ngay dưới miền tiền |
| 7 | O05 | 1 | C01 | "10001" | T | Ngay trên miền tiền |
| 8 | O06 | 1 | NULL | "500" | T | Thiếu khách hàng |
| 9 | O07 | 1 | C99 | "500" | T | Khách hàng không tồn tại |
| 10 | O08 | 1 | C01 | "1.5" | T | Cú pháp số tiền sai |
| 11 | O09 | 1 | C01 | "500" | 2030-01-01T12:00:00 | Thiếu offset |
| 12 | O10 | 1 | C01 | "500" | 2030-01-02T00:00:00Z | Đúng end, không thuộc cửa sổ |
| 13 | O11 | 1 | C01 | "500" | 2029-12-31T23:59:59.999999Z | Ngay trước start |
| 14 | O12 | 1 | C01 | "600" | T | Bản cũ hợp lệ |
| 15 | O12 | 2 | C01 | "-2" | T | Bản mới lỗi, không được quay về bản cũ |
| 16 | O13 | 2 | C01 | "700" | T | Một phía xung đột |
| 17 | O13 | 2 | C01 | "701" | T | Cùng revision, nội dung khác |

Không có mã khách hàng thật trong bảng. C01 và C02 chỉ là mã của tập tham chiếu giả lập.

### 4.1. Vì sao không dùng toàn giá trị khác nhau?

Nếu mọi số tiền đều khác nhau, người học có thể dễ truy vết từng dòng nhưng cũng có thể vô tình tạo một cách triển khai dựa trên đặc điểm không liên quan. Fixture nên giữ nhiều trường ở giá trị chuẩn và chỉ thay trường đang xét.

Các đơn O04 đến O09 dùng cùng phần lớn giá trị để cô lập một quy tắc. O12 và O13 là ca tương tác có chủ đích. O01 kiểm tra đồng thời chọn phiên bản và gửi lại, nhưng vẫn cần ca riêng cho từng hành vi khi chẩn đoán lỗi.

Không đặt tất cả mã đơn bằng tên lỗi như `NEGATIVE_AMOUNT` trong dữ liệu nghiệp vụ nếu điều đó khiến chương trình có thể phân loại dựa vào tên mã. Tên ca kiểm thử nên mang ý nghĩa; khóa dữ liệu chỉ cần dễ tra cứu.

### 4.2. Kết quả kỳ vọng được viết trước mã biến đổi

Đầu ra `accepted`:

| order_id | revision | customer_id | amount_minor kiểu số nguyên | event_time_utc |
|---|---:|---|---:|---|
| O01 | 2 | C01 | 300 | 2030-01-01T00:00:00Z |
| O02 | 1 | C02 | 0 | 2030-01-01T23:59:59.999999Z |
| O03 | 1 | C01 | 10000 | 2030-01-01T01:00:00Z |

Đầu ra `rejected`:

| order_id | revision | reason |
|---|---:|---|
| O04 | 1 | AMOUNT_OUT_OF_RANGE |
| O05 | 1 | AMOUNT_OUT_OF_RANGE |
| O06 | 1 | MISSING_CUSTOMER |
| O07 | 1 | UNKNOWN_CUSTOMER |
| O08 | 1 | INVALID_AMOUNT |
| O09 | 1 | INVALID_TIMESTAMP |
| O12 | 2 | AMOUNT_OUT_OF_RANGE |
| O13 | 2 | REVISION_CONFLICT |

Đầu ra `outside`:

| order_id | revision |
|---|---:|
| O10 | 1 |
| O11 | 1 |

Ba kết quả dễ đối chiếu bằng tay:

- O01 chỉ còn revision 2 và chỉ xuất hiện một lần.
- O12 không xuất hiện trong `accepted` dưới revision 1.
- 13 khóa đơn được phân chia thành `3 accepted + 8 rejected + 2 outside`.

Không viết `17 = 3 + 8 + 2`, vì 17 là số dòng sự kiện, còn ba đầu ra đang phân loại theo khóa đơn sau chọn phiên bản. Kiểm tra đối soát phải dùng cùng đơn vị.

Tổng số tiền ở `accepted` là `300 + 0 + 10000 = 10300` đơn vị nhỏ. Tổng này hữu ích như kiểm tra phụ, nhưng không thay được so sánh từng dòng: hai lỗi có thể bù trừ khiến tổng vẫn đúng.

## 5. Mã biến đổi minh họa tự chứa

Các khối Python trong phần này và phần kiểm thử có thể đặt nối tiếp trong một file học tập. Chúng dùng thư viện chuẩn, không truy cập mạng hoặc hệ thống dữ liệu. **Bài học cung cấp mã để đọc và thực hành; mã chưa được thực thi trong quá trình biên soạn.**

Việc dùng dataclass giúp nhìn rõ lược đồ của một dòng. Các trường dữ liệu thô được giữ nguyên để phép kiểm tra có thể quan sát giá trị không hợp lệ.

```python
from dataclasses import dataclass, replace
from datetime import datetime, timezone
import re

@dataclass(frozen=True)
class RawOrder:
    order_id: str
    revision: int
    customer_id: object
    amount_minor: object
    event_time: object

@dataclass(frozen=True)
class Result:
    accepted: tuple
    rejected: tuple
    outside: tuple

AMOUNT_PATTERN = re.compile(r"-?[0-9]+")
TIME_PATTERN = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T"
    r"[0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:\.[0-9]{1,6})?"
    r"(?:Z|[+-][0-9]{2}:[0-9]{2})"
)

def parse_minor(value):
    if not isinstance(value, str):
        return None
    if AMOUNT_PATTERN.fullmatch(value) is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None

def parse_event_time(value):
    if not isinstance(value, str):
        return None
    if TIME_PATTERN.fullmatch(value) is None:
        return None
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if stamp.utcoffset() is None:
            return None
        return stamp.astimezone(timezone.utc)
    except (ValueError, OverflowError):
        return None

def transform_orders(rows, customers, start, end):
    if not isinstance(start, datetime) or not isinstance(end, datetime):
        raise ValueError("window endpoints must be datetime values")
    if start.utcoffset() is None or end.utcoffset() is None:
        raise ValueError("window endpoints must include timezone")
    start_utc = start.astimezone(timezone.utc)
    end_utc = end.astimezone(timezone.utc)
    if start_utc >= end_utc:
        raise ValueError("window must have positive duration")

    grouped = {}
    for row in rows:
        if not isinstance(row, RawOrder):
            raise ValueError("expected RawOrder")
        if not isinstance(row.order_id, str) or not row.order_id.strip():
            raise ValueError("order_id is required")
        if type(row.revision) is not int or row.revision <= 0:
            raise ValueError("revision must be a positive integer")
        grouped.setdefault(row.order_id, []).append(row)

    accepted = []
    rejected = []
    outside = []

    for order_id in sorted(grouped):
        versions = grouped[order_id]
        latest_revision = max(row.revision for row in versions)
        top = [row for row in versions if row.revision == latest_revision]
        selected = top[0]

        # Bản gửi lại phải bằng nhau trên toàn bộ trường thô.
        if any(row != selected for row in top[1:]):
            rejected.append(
                (order_id, latest_revision, "REVISION_CONFLICT")
            )
            continue

        if selected.customer_id is None or selected.customer_id == "":
            rejected.append(
                (order_id, latest_revision, "MISSING_CUSTOMER")
            )
            continue

        if (
            not isinstance(selected.customer_id, str)
            or selected.customer_id not in customers
        ):
            rejected.append(
                (order_id, latest_revision, "UNKNOWN_CUSTOMER")
            )
            continue

        amount = parse_minor(selected.amount_minor)
        if amount is None:
            rejected.append(
                (order_id, latest_revision, "INVALID_AMOUNT")
            )
            continue
        if amount < 0 or amount > 10000:
            rejected.append(
                (order_id, latest_revision, "AMOUNT_OUT_OF_RANGE")
            )
            continue

        stamp = parse_event_time(selected.event_time)
        if stamp is None:
            rejected.append(
                (order_id, latest_revision, "INVALID_TIMESTAMP")
            )
            continue

        if not (start_utc <= stamp < end_utc):
            outside.append((order_id, latest_revision))
            continue

        accepted.append((
            order_id,
            latest_revision,
            selected.customer_id,
            amount,
            stamp.isoformat().replace("+00:00", "Z"),
        ))

    return Result(tuple(accepted), tuple(rejected), tuple(outside))
```

Hàm báo lỗi toàn đầu vào khi trường điều khiển không đủ để xác định đơn và phiên bản. Lỗi nghiệp vụ của một bản được chọn đi vào `rejected`. Sự phân biệt này cần có trong fixture: nếu chỉ kiểm tra mã lỗi theo dòng, bạn sẽ không phát hiện một triển khai âm thầm bỏ qua dòng không có khóa.

Ví dụ dùng so sánh bằng nhau của `RawOrder` để nhận ra bản gửi lại ở revision cao nhất. Nó không tính hash hoặc chống trùng trên toàn hệ thống; cũng không phát hiện xung đột giữa batch hiện tại và dữ liệu đã xử lý trong batch trước.

### 5.1. Dựng dữ liệu đầu vào và oracle

```python
START = datetime(2030, 1, 1, tzinfo=timezone.utc)
END = datetime(2030, 1, 2, tzinfo=timezone.utc)
CUSTOMERS = frozenset({"C01", "C02"})
MIDDAY = "2030-01-01T12:00:00Z"

FIXTURE = (
    RawOrder("O01", 1, "C01", "250", "2030-01-01T07:00:00+07:00"),
    RawOrder("O01", 2, "C01", "300", "2030-01-01T07:00:00+07:00"),
    RawOrder("O01", 2, "C01", "300", "2030-01-01T07:00:00+07:00"),
    RawOrder("O02", 1, "C02", "0", "2030-01-01T23:59:59.999999Z"),
    RawOrder("O03", 1, "C01", "10000", "2030-01-01T08:00:00+07:00"),
    RawOrder("O04", 1, "C01", "-1", MIDDAY),
    RawOrder("O05", 1, "C01", "10001", MIDDAY),
    RawOrder("O06", 1, None, "500", MIDDAY),
    RawOrder("O07", 1, "C99", "500", MIDDAY),
    RawOrder("O08", 1, "C01", "1.5", MIDDAY),
    RawOrder("O09", 1, "C01", "500", "2030-01-01T12:00:00"),
    RawOrder("O10", 1, "C01", "500", "2030-01-02T00:00:00Z"),
    RawOrder("O11", 1, "C01", "500", "2029-12-31T23:59:59.999999Z"),
    RawOrder("O12", 1, "C01", "600", MIDDAY),
    RawOrder("O12", 2, "C01", "-2", MIDDAY),
    RawOrder("O13", 2, "C01", "700", MIDDAY),
    RawOrder("O13", 2, "C01", "701", MIDDAY),
)

EXPECTED = Result(
    accepted=(
        ("O01", 2, "C01", 300, "2030-01-01T00:00:00Z"),
        ("O02", 1, "C02", 0, "2030-01-01T23:59:59.999999Z"),
        ("O03", 1, "C01", 10000, "2030-01-01T01:00:00Z"),
    ),
    rejected=(
        ("O04", 1, "AMOUNT_OUT_OF_RANGE"),
        ("O05", 1, "AMOUNT_OUT_OF_RANGE"),
        ("O06", 1, "MISSING_CUSTOMER"),
        ("O07", 1, "UNKNOWN_CUSTOMER"),
        ("O08", 1, "INVALID_AMOUNT"),
        ("O09", 1, "INVALID_TIMESTAMP"),
        ("O12", 2, "AMOUNT_OUT_OF_RANGE"),
        ("O13", 2, "REVISION_CONFLICT"),
    ),
    outside=(
        ("O10", 1),
        ("O11", 1),
    ),
)
```

`EXPECTED` được ghi từ bảng quyết định và phép tính bằng tay. Không tạo nó bằng cách gọi `transform_orders` rồi lưu kết quả. Nếu triển khai chọn revision đầu tiên, một oracle tạo theo chính triển khai đó cũng sẽ chọn sai và kiểm thử vẫn qua.

Các hằng số thời gian là một phần fixture. Không thay `START` bằng `datetime.now()` vì ca kiểm thử sẽ đổi ý nghĩa theo ngày chạy. Đối với một logic thực sự phụ thuộc thời điểm hiện tại, truyền đồng hồ hoặc mốc `as_of` vào thay vì để hàm tự đọc đồng hồ hệ thống.

### 5.2. Những gì fixture này chưa đại diện

Fixture không chứng minh:

- Cách database ép kiểu, xử lý NULL hoặc giới hạn kiểu số.
- Cách Spark phân vùng, thực hiện shuffle hoặc lưu timestamp.
- Cơ chế merge vào bảng đích và tính lặp an toàn qua nhiều batch.
- Việc đọc file, schema evolution, quyền truy cập hoặc lỗi mạng.
- Hiệu năng với dữ liệu lớn và phân bố khóa lệch.
- Tính đúng của toàn bộ hệ thống nguồn.

Đây là giới hạn phạm vi, không phải lý do để làm fixture lớn hơn ngay lập tức. Hãy bổ sung ca ở tầng thích hợp khi cần chứng minh một thuộc tính thuộc tầng đó.


## 6. Viết phép kiểm thử có thể chỉ ra lỗi

So sánh toàn bộ đầu ra là phép kiểm tra chính. Các ca nhỏ bổ sung giúp xác định lỗi nằm ở ranh giới nào.

Trong `unittest`, `assertEqual` đối chiếu giá trị và `assertRaises` xác nhận một lỗi được phát ra theo dự kiến. `subTest` giúp gắn thông tin của từng bộ tham số khi nhiều tình huống dùng chung một phần thân kiểm thử. [Tài liệu unittest](https://docs.python.org/3/library/unittest.html).

Mã tiếp theo dùng các định nghĩa của phần trước trong cùng file học tập.

```python
import unittest

BASE = RawOrder("OX", 1, "C01", "250", MIDDAY)

class FixtureDesignTests(unittest.TestCase):
    def transform(self, rows):
        return transform_orders(rows, CUSTOMERS, START, END)

    def test_complete_fixture_matches_literal_oracle(self):
        self.assertEqual(self.transform(FIXTURE), EXPECTED)

    def test_amount_boundaries(self):
        cases = (
            ("-1", "AMOUNT_OUT_OF_RANGE"),
            ("0", None),
            ("1", None),
            ("9999", None),
            ("10000", None),
            ("10001", "AMOUNT_OUT_OF_RANGE"),
        )
        for raw_amount, reason in cases:
            with self.subTest(raw_amount=raw_amount):
                row = replace(BASE, amount_minor=raw_amount)
                result = self.transform((row,))
                if reason is None:
                    self.assertEqual(result, Result(
                        accepted=((
                            "OX", 1, "C01", int(raw_amount),
                            "2030-01-01T12:00:00Z",
                        ),),
                        rejected=(),
                        outside=(),
                    ))
                else:
                    self.assertEqual(result, Result(
                        accepted=(),
                        rejected=(("OX", 1, reason),),
                        outside=(),
                    ))

    def test_invalid_amount_syntax_and_type(self):
        for raw_amount in (None, "", "1.5", " 1", "1 ", True, 250):
            with self.subTest(raw_amount=raw_amount):
                result = self.transform((
                    replace(BASE, amount_minor=raw_amount),
                ))
                self.assertEqual(result, Result(
                    accepted=(),
                    rejected=(("OX", 1, "INVALID_AMOUNT"),),
                    outside=(),
                ))

    def test_time_boundaries(self):
        cases = (
            ("2029-12-31T23:59:59.999999Z", False),
            ("2030-01-01T00:00:00Z", True),
            ("2030-01-01T23:59:59.999999Z", True),
            ("2030-01-02T00:00:00Z", False),
        )
        for raw_time, inside in cases:
            with self.subTest(raw_time=raw_time):
                result = self.transform((
                    replace(BASE, event_time=raw_time),
                ))
                self.assertEqual(result.rejected, ())
                if inside:
                    self.assertEqual(result, Result(
                        accepted=(("OX", 1, "C01", 250, raw_time),),
                        rejected=(),
                        outside=(),
                    ))
                else:
                    self.assertEqual(result, Result(
                        accepted=(),
                        rejected=(),
                        outside=(("OX", 1),),
                    ))

    def test_equivalent_offsets_have_same_accepted_value(self):
        first = replace(
            BASE, event_time="2030-01-01T00:00:00Z"
        )
        second = replace(
            BASE, event_time="2030-01-01T07:00:00+07:00"
        )
        expected = Result(
            accepted=(("OX", 1, "C01", 250, "2030-01-01T00:00:00Z"),),
            rejected=(),
            outside=(),
        )
        # Hai lần chạy độc lập; không trộn hai payload thành một revision.
        self.assertEqual(self.transform((first,)), expected)
        self.assertEqual(self.transform((second,)), expected)

    def test_latest_invalid_revision_does_not_restore_old_one(self):
        rows = (
            replace(BASE, revision=1, amount_minor="250"),
            replace(BASE, revision=2, amount_minor="-1"),
        )
        self.assertEqual(self.transform(rows), Result(
            accepted=(),
            rejected=(("OX", 2, "AMOUNT_OUT_OF_RANGE"),),
            outside=(),
        ))

    def test_conflicting_top_revision_is_rejected(self):
        rows = (
            replace(BASE, revision=2, amount_minor="250"),
            replace(BASE, revision=2, amount_minor="251"),
        )
        self.assertEqual(self.transform(rows), Result(
            accepted=(),
            rejected=(("OX", 2, "REVISION_CONFLICT"),),
            outside=(),
        ))

    def test_exact_retry_does_not_add_an_order(self):
        self.assertEqual(self.transform((BASE, BASE)), Result(
            accepted=(("OX", 1, "C01", 250, "2030-01-01T12:00:00Z"),),
            rejected=(),
            outside=(),
        ))

    def test_input_order_does_not_change_the_result(self):
        self.assertEqual(self.transform(tuple(reversed(FIXTURE))), EXPECTED)

    def test_repeating_the_batch_does_not_change_in_memory_result(self):
        self.assertEqual(self.transform(FIXTURE + FIXTURE), EXPECTED)

    def test_input_is_not_modified(self):
        rows = list(FIXTURE)
        before = list(rows)
        self.transform(rows)
        self.assertEqual(rows, before)

    def test_empty_input_has_three_empty_outputs(self):
        self.assertEqual(self.transform(()), Result((), (), ()))

    def test_control_field_errors_are_not_silently_dropped(self):
        invalid_rows = (
            replace(BASE, order_id=""),
            replace(BASE, order_id="   "),
            replace(BASE, revision=0),
            replace(BASE, revision=True),
        )
        for row in invalid_rows:
            with self.subTest(row=row):
                with self.assertRaises(ValueError):
                    self.transform((row,))

    def test_invalid_window_is_rejected(self):
        with self.assertRaises(ValueError):
            transform_orders((BASE,), CUSTOMERS, END, START)

if __name__ == "__main__":
    unittest.main()
```

Ở ca biên số tiền hợp lệ, `int(raw_amount)` chỉ chuyển một chuỗi đã được chọn rõ thành giá trị số kỳ vọng; nó không quyết định giá trị đó hợp lệ hay không. Quyết định nằm ở bảng `cases`. Không gọi `parse_minor` hoặc `transform_orders` để tự sinh nhãn kỳ vọng.

Các ca trên được cung cấp như ví dụ có thể thực hành. Không xem chúng là một báo cáo kiểm thử đã chạy thành công.

### 6.1. So sánh chính xác giúp phát hiện cả thiếu lẫn thừa

Phép kiểm tra sau yếu hơn vẻ ngoài của nó:

```python
# Ví dụ chưa đủ:
self.assertIn(("O01", 2, "C01", 300, "2030-01-01T00:00:00Z"),
              result.accepted)
```

Nó chỉ chứng minh có một dòng đúng. Nếu O01 xuất hiện hai lần, hoặc O12 revision 1 cũng bị nhận, phép kiểm tra vẫn có thể qua.

So sánh toàn bộ `Result` với oracle xác định sẽ bắt cả:

- Dòng mong đợi bị thiếu.
- Dòng không mong đợi xuất hiện.
- Sai revision.
- Sai mã lý do.
- Sai kiểu giá trị trong các trường đang đối chiếu.
- Sai chuẩn hóa thời gian.
- Sai thứ tự khi hợp đồng yêu cầu thứ tự ổn định.

Lưu ý Python coi một số giá trị khác kiểu là bằng nhau, chẳng hạn `True == 1`. Nếu kiểu là một phần hợp đồng quan trọng, bổ sung kiểm tra kiểu rõ ràng cho trường đó. Việc đối chiếu tuple không thay thế mọi kiểm tra lược đồ.

### 6.2. Kiểm tra tập, đa tập hay dãy?

Chọn phép so sánh theo hợp đồng:

| Cấu trúc | Khi phù hợp | Điều dễ bị bỏ sót |
|---|---|---|
| Dãy có thứ tự | Thứ tự là một phần đầu ra | Có thể thất bại vì thứ tự không có ý nghĩa nếu hợp đồng không yêu cầu |
| Tập | Chỉ quan tâm có hay không | Mất số lần xuất hiện, che lỗi trùng |
| Đa tập | Không quan tâm thứ tự nhưng quan tâm số lần | Cần xử lý biểu diễn và kiểu ổn định |
| Bảng khóa duy nhất | Khóa được bảo đảm duy nhất | Chuyển thành dictionary quá sớm có thể ghi đè dòng trùng |

Trong hàm minh họa, kết quả đã được sắp theo khóa nên so sánh tuple là hợp lệ. Với SQL hoặc xử lý phân tán không có bảo đảm thứ tự, đừng dựa vào thứ tự dòng xuất hiện tình cờ. Hãy chuẩn hóa cách so sánh mà vẫn giữ số lần xuất hiện.

Không chuyển kết quả sang `set` chỉ để làm phép kiểm tra “dễ qua”. Nếu lỗi cần phát hiện là nhân đôi dòng sau phép join, tập sẽ loại chính bằng chứng của lỗi đó.

### 6.3. Kiểm thử quan hệ bổ sung cho oracle cụ thể

Một số thuộc tính không cần liệt kê đầu ra của mọi biến thể:

- Đảo thứ tự đầu vào không làm thay đổi kết quả.
- Gửi lại toàn bộ cùng payload trong cùng batch không thêm đơn ở đầu ra.
- Thay offset nhưng giữ cùng thời điểm cho một đơn riêng lẻ không thay đổi thời gian UTC được nhận.
- Dữ liệu đầu vào không bị sửa.

Đây là các quan hệ giữa những lần chạy, thường được dùng trong kiểm thử biến đổi quan hệ. Chúng hữu ích nhưng cần một điểm neo đúng. Một hàm luôn trả đầu ra rỗng cũng thỏa điều kiện “đảo đầu vào không đổi kết quả”. Oracle cụ thể ngăn bộ kiểm thử chấp nhận kiểu lỗi đó.

Không gọi phép kiểm tra `transform(FIXTURE + FIXTURE) = transform(FIXTURE)` là bằng chứng rằng sink có tính lặp an toàn. Nó chỉ chứng minh hành vi trong một lần gọi hàm. Việc chạy hai batch rồi ghi hai lần vào bảng đích là một tình huống có trạng thái khác.

## 7. Giữ fixture độc lập và dễ chẩn đoán

### 7.1. Dùng giá trị chuẩn rồi thay có chủ đích

`BASE` là một dòng chuẩn hợp lệ. `replace(BASE, amount_minor="-1")` làm rõ biến số của một ca.

Cách này hữu ích khi:

- Giá trị chuẩn được ghi công khai và không thay đổi ngầm.
- Mỗi ca nêu rõ trường được thay và kết quả kỳ vọng.
- Người đọc vẫn hiểu được dữ liệu mà không theo nhiều tầng hàm dựng.

Nó gây khó khăn khi một “factory thông minh” tự điền ngày hiện tại, khách hàng ngẫu nhiên, tự sửa số tiền hoặc tạo mã có điều kiện. Khi đó fixture có thể che mất giá trị thực sự đi vào pipeline.

Một nguyên tắc thực hành: có thể giảm việc gõ lặp, nhưng đừng giấu những trường quyết định hành vi của ca kiểm thử.

### 7.2. Không để fixture hợp thức hóa dữ liệu sai

Giả sử một hàm dựng luôn ép `amount_minor` thành chuỗi:

```python
# Không phù hợp nếu ca kiểm thử muốn giữ nguyên kiểu đầu vào sai:
def make_order(amount):
    return RawOrder("OX", 1, "C01", str(amount), MIDDAY)
```

Nếu truyền số nguyên `250` để kiểm tra sai kiểu, hàm dựng biến nó thành `"250"` hợp lệ. Nếu truyền `None`, nó biến thành chuỗi `"None"`, làm đổi lỗi mà bạn đang kiểm tra.

Fixture ở ranh giới dữ liệu phải giữ được NULL, giá trị rỗng, boolean, kiểu số và chuỗi dưới dạng khác nhau. Chỉ chuẩn hóa khi chính bước chuẩn hóa là một phần hành vi đang được kiểm thử.

### 7.3. Cô lập trạng thái giữa các ca

Các đối tượng bất biến trong ví dụ giảm nguy cơ ca này sửa dữ liệu của ca khác. Với bảng hoặc file thật, cần phạm vi riêng:

- Tên schema, thư mục hoặc tài nguyên tạm phân biệt theo lần chạy.
- Không dựa vào một bảng dùng chung đang được người khác cập nhật.
- Khởi tạo trạng thái rõ ràng trước mỗi ca cần trạng thái riêng.
- Dọn tài nguyên do ca đó tạo, với phạm vi xác định.
- Không để ca B chỉ qua khi ca A đã chạy trước.

Nếu một ca cần trạng thái được tạo từ batch trước, hãy diễn tả chuỗi đó ngay trong ca hoặc nhóm ca có điều phối rõ, thay vì phụ thuộc vào thứ tự chạy mặc định của bộ kiểm thử.

### 7.4. Thời gian, ngẫu nhiên và môi trường

Fixture có thể phụ thuộc vào:

| Phụ thuộc ẩn | Rủi ro | Cách làm rõ |
|---|---|---|
| Đồng hồ hiện tại | Hôm nay qua, ngày mai trượt | Truyền mốc thời gian cố định |
| Múi giờ máy | Kết quả khác giữa máy cá nhân và CI | Dùng offset và chuẩn hóa UTC |
| Thứ tự file | Chọn nhầm bản đầu hoặc cuối | Truyền danh sách rõ, kiểm tra đảo thứ tự |
| Locale | Phân tích dấu phẩy, dấu chấm khác nhau | Quy định cú pháp và đơn vị |
| Ngẫu nhiên không kiểm soát | Khó tái hiện lỗi | Lưu seed và ví dụ gây lỗi khi dùng sinh dữ liệu |
| Dữ liệu tham chiếu sống | Kết quả đổi dù mã không đổi | Dùng tập tham chiếu fixture có phiên bản |

Một seed cố định giúp tái hiện một tập sinh, nhưng không bảo đảm tập đó có đủ biên. Fixture chủ đích vẫn cần những giá trị chính xác như start, end và revision bằng nhau.

### 7.5. Đặt tên để người đọc biết hành vi

Tên tốt mô tả điều cần đúng:

```text
accepts_zero_amount
excludes_exact_window_end
rejects_conflicting_latest_revision
does_not_restore_old_valid_revision
preserves_result_when_input_is_reordered
```

Tên `test_case_17` không hỗ trợ chẩn đoán. Tên quá chung như `test_orders` cũng không cho biết điều gì đã hỏng.

Đối với fixture tổng hợp, thêm một bảng ánh xạ dòng–mục đích như phần 4. Không buộc người đọc suy luận từ một file dài có nhiều giá trị khác nhau.

## 8. Đánh giá sức phát hiện lỗi của fixture

Đếm số dòng hoặc số ca không nói đủ về khả năng phát hiện lỗi. Hãy đặt câu hỏi: **nếu triển khai sai theo một cách hợp lý, ca nào sẽ thất bại?**

| Thay đổi sai có thể xảy ra | Ca phải phát hiện |
|---|---|
| Đổi `amount >= 0` thành `amount > 0` | Số tiền "0" |
| Đổi `amount <= 10000` thành `amount < 10000` | Số tiền "10000" |
| Đổi điều kiện cửa sổ thành `stamp <= end` | Timestamp đúng end |
| Không chuẩn hóa UTC trước so sánh | Timestamp có +07:00 trùng start |
| Chọn phần tử cuối của nhóm thay vì revision lớn nhất | Đảo đầu vào; ca revision sắp thứ tự khác |
| Lọc bản lỗi trước khi lấy max revision | O12 và ca không quay về bản cũ |
| Không khử bản gửi lại | O01 và ca gửi lại chính xác |
| Lấy tùy ý một dòng cùng revision | O13 và ca xung đột |
| Chuyển đầu ra thành tập quá sớm | Ca đếm số lần xuất hiện |
| Tự gán UTC cho timestamp thiếu offset | O09 |
| Tự đổi số nguyên thô thành chuỗi | Ca số tiền 250 sai kiểu |
| Âm thầm bỏ trường điều khiển sai | Ca order_id rỗng hoặc revision boolean |

Đây là cách suy nghĩ về lỗi giả định; không phải báo cáo rằng các thay đổi trên đã được chạy. Nó giúp tìm chỗ fixture chỉ kiểm tra đường đi thuận lợi.

Không cần tạo vô số biến thể cú pháp cùng một hành vi nếu chúng không bổ sung khả năng phát hiện lỗi. Ngược lại, một ca có vẻ gần giống vẫn đáng giữ nếu bảo vệ một ranh giới khác, như NULL so với chuỗi rỗng hoặc đúng start so với ngay trước start.


## 9. Chọn định dạng fixture theo điều cần giữ nguyên

### 9.1. Inline, JSON, CSV hay SQL?

| Dạng | Điểm mạnh | Điều cần kiểm soát |
|---|---|---|
| Giá trị inline trong mã | Gần phép kiểm tra, nhìn được kiểu | Dễ dài nếu nhiều ca |
| JSON | Phân biệt chuỗi, số, boolean, null | Phải phân biệt trường bị thiếu với trường có null |
| CSV | Dễ đọc như bảng | Quy ước NULL, chuỗi rỗng, dấu phân cách và ép kiểu |
| SQL VALUES/CTE | Gần logic trong database | Cú pháp adapter, kiểu NULL và suy diễn kiểu |
| File định dạng cột | Kiểm tra schema và đọc file thực tế | Khó xem diff hơn, cần công cụ đọc |
| Hàm dựng dữ liệu | Giảm lặp | Có thể che giá trị hoặc vô tình sửa dữ liệu sai |

Nếu mục tiêu là thử logic “NULL khác chuỗi rỗng”, hãy chọn một dạng và bộ đọc có thể giữ khác biệt đó.

Ví dụ JSON:

```json
[
  {"order_id": "J01", "amount_minor": null},
  {"order_id": "J02", "amount_minor": ""},
  {"order_id": "J03", "amount_minor": "0"},
  {"order_id": "J04", "amount_minor": 0},
  {"order_id": "J05"}
]
```

Năm dòng không tương đương:

- J01 có trường và giá trị null.
- J02 có chuỗi rỗng.
- J03 có chuỗi số.
- J04 có số kiểu JSON number.
- J05 thiếu trường.

Hàm `transform_orders` trong bài nhận `RawOrder` đã được dựng với đủ trường. Nó không kiểm tra bước đọc JSON để phân biệt J01 với J05. Nếu lỗi cần phát hiện nằm ở bước tải và ánh xạ lược đồ, fixture phải chạy qua bước đó.

Đối với CSV, một ô trống có thể bị bộ đọc đổi thành NULL hoặc chuỗi rỗng. Hãy ghi cấu hình đọc trong fixture và có ca xác nhận việc giải mã. Đừng kết luận quy tắc NULL đã được kiểm tra nếu dữ liệu đầu vào thực tế luôn bị bộ dựng chuyển thành chuỗi.

### 9.2. Giữ dữ liệu nhạy cảm khỏi fixture

Dữ liệu giả lập có chủ đích thường đủ cho logic. Tránh sao chép một dòng sản xuất chỉ vì dễ lấy, nhất là khi chứa tên, địa chỉ, thông tin liên hệ hoặc mã truy cập.

Nếu một lỗi chỉ tái hiện với đặc điểm cấu trúc cụ thể, hãy giữ đặc điểm đó và thay nội dung nhận diện. Ví dụ, cần kiểm tra ký tự Unicode thì tạo chuỗi Unicode giả lập; cần kiểm tra độ dài 256 ký tự thì tạo chuỗi có đúng độ dài đó. Không cần giữ nguyên tên khách hàng thật.

Việc che một trường không tự làm toàn bộ bản ghi vô danh. Nhiều trường kết hợp vẫn có thể nhận diện một người hoặc tiết lộ thông tin nội bộ. Fixture nên chứa ít dữ liệu nhất phục vụ hành vi cần kiểm tra.

### 9.3. Fixture lược đồ cũng cần nhỏ và có ý nghĩa

Một bảng có đúng ba dòng nhưng 200 cột chưa chắc dễ hiểu. Ở tầng logic, có thể chỉ cần các cột ảnh hưởng đến quy tắc. Tuy nhiên, không bỏ cột khi chính schema đầy đủ là đối tượng kiểm thử.

Hãy phân biệt:

- **Fixture logic:** tập trung vào các cột mà phép biến đổi đọc.
- **Fixture hợp đồng:** kiểm tra tên, kiểu, nullable, khóa và phiên bản schema.
- **Fixture đọc/ghi:** kiểm tra định dạng file, encoding, phân vùng và metadata cần thiết.

Nếu thay engine hoặc adapter, kiểu literal có thể bị suy diễn khác. Với những trường quan trọng, định kiểu rõ thay vì dựa vào dòng đầu tiên tình cờ có giá trị.

## 10. Chuyển nguyên tắc sang SQL và dbt

### 10.1. Đặt fixture tại đúng ranh giới

Không phải mọi ca của Python cần được chép nguyên sang SQL. Hãy xác định tầng SQL nhận gì.

Nếu model SQL nhận `amount_minor` đã là số nguyên, nó không còn trách nhiệm phân biệt `"250"` với `250`. Fixture của model đó cần kiểm tra miền giá trị và NULL, còn fixture của bộ phân tích cú pháp giữ các chuỗi sai.

Một model dbt giả lập cho riêng quy tắc miền số tiền:

```sql
-- Model học tập: classify_order_amount
-- Đầu vào stg_order_amounts có order_id và amount_minor kiểu số nguyên.
select
    o.order_id,
    o.amount_minor,
    case
        when o.amount_minor between 0 and 10000 then 'ACCEPT'
        else 'REJECT'
    end as amount_status
from {{ ref('stg_order_amounts') }} as o
```

Ở đây NULL đi vào nhánh ELSE. Model không thực hiện chọn revision, kiểm tra khách hàng hoặc cửa sổ thời gian của fixture chính.

dbt unit test cho phép cung cấp đầu vào tĩnh và đầu ra kỳ vọng cho logic SQL. Khai báo dưới đây dùng `given` và `expect` trong thuộc tính `unit_tests`. [Tham chiếu unit_tests](https://docs.getdbt.com/reference/resource-properties/unit-tests).

```yaml
unit_tests:
  - name: amount_closed_boundaries_and_null
    model: classify_order_amount
    given:
      - input: ref('stg_order_amounts')
        format: dict
        rows:
          - {order_id: A01, amount_minor: -1}
          - {order_id: A02, amount_minor: 0}
          - {order_id: A03, amount_minor: 10000}
          - {order_id: A04, amount_minor: 10001}
          - {order_id: A05, amount_minor: null}
    expect:
      rows:
        - {order_id: A01, amount_minor: -1, amount_status: REJECT}
        - {order_id: A02, amount_minor: 0, amount_status: ACCEPT}
        - {order_id: A03, amount_minor: 10000, amount_status: ACCEPT}
        - {order_id: A04, amount_minor: 10001, amount_status: REJECT}
        - {order_id: A05, amount_minor: null, amount_status: REJECT}
```

Đây là trích đoạn cần dự án dbt có các model, adapter, schema nguồn và môi trường kiểm thử tương thích; chưa phải ví dụ chạy độc lập. Tài liệu dbt nêu unit test dành cho SQL model và được khai báo trong đường dẫn model, mặc định là `models/`. Cần khai báo đủ các đầu vào `ref`/`source` mà model sử dụng. [Hướng dẫn dbt unit tests](https://docs.getdbt.com/docs/build/unit-tests).

Không nhầm unit test dùng dữ liệu tĩnh với data test kiểm tra dữ liệu đã được tạo. Cả hai bổ sung cho nhau: một bộ fixture đúng không chứng minh mọi bản dữ liệu thực tế đều đạt hợp đồng.

### 10.2. Dạng dữ liệu giả cũng có quy tắc công cụ

dbt hỗ trợ dạng `dict`, `csv` và `sql` cho dữ liệu unit test. Chọn dạng theo kiểu cần biểu diễn và quy định của adapter; riêng SQL fixture cần cung cấp đầy đủ cột theo yêu cầu định dạng. [Định dạng dữ liệu unit test của dbt](https://docs.getdbt.com/reference/resource-properties/data-formats).

Các câu hỏi thiết kế vẫn giống nhau dù dùng dạng nào:

- NULL có được giữ đúng không?
- Số 0 có bị hiểu nhầm thành chuỗi hoặc giá trị thiếu không?
- Timestamp có offset và độ chính xác đúng không?
- Các dòng kỳ vọng có giữ số lần xuất hiện không?
- Fixture có mô tả được đầu vào rỗng với schema cần thiết không?

Không cần chuyển tất cả fixture sang một định dạng chỉ để đồng nhất hình thức. Sự nhất quán có ích khi nó giúp đọc và giữ ngữ nghĩa, không phải khi nó làm mất loại giá trị cần kiểm tra.

### 10.3. Đừng che lỗi nhân dòng do bảng tham chiếu

Hàm Python dùng `frozenset` khách hàng nên không có trường hợp một mã khách hàng xuất hiện hai lần trong dữ liệu tham chiếu. Một phép join SQL có thể gặp trường hợp đó.

Ví dụ SQL học tập độc lập theo cú pháp PostgreSQL:

```sql
with orders(order_id, customer_id, amount_minor) as (
    values ('O20', 'C01', 500)
),
customers(customer_id, customer_group) as (
    values
        ('C01', 'group-a'),
        ('C01', 'group-b')
)
select
    o.order_id,
    o.amount_minor,
    c.customer_group
from orders as o
join customers as c
  on o.customer_id = c.customer_id;
```

Câu lệnh dự kiến trả hai dòng cho O20. Nếu hợp đồng cần một dòng mỗi đơn, fixture này phải làm lộ vấn đề cardinality hoặc kích hoạt kiểm tra khóa của bảng tham chiếu. Không dùng `DISTINCT` ở đầu ra chỉ để làm ca qua nếu hai bản ghi tham chiếu thực sự mâu thuẫn.

Một fixture phép join tối thiểu thường cần:

- Một khóa khớp đúng một dòng.
- Một khóa không khớp.
- Một khóa NULL nếu hợp đồng cho phép.
- Một khóa có nhiều dòng tham chiếu khi đó là lỗi cần phát hiện.

Kết quả kỳ vọng cho khóa không khớp phụ thuộc hợp đồng: giữ lại với trạng thái, đưa vào vùng từ chối hay báo lỗi toàn bước. Không mặc nhiên chọn inner join rồi xem việc mất dòng là đúng.

## 11. Fixture có trạng thái khác fixture của một hàm thuần

Một pipeline ghi lakehouse hoặc chạy gia tăng cần chuẩn bị cả trạng thái trước đó. Tăng số dòng của fixture trong bộ nhớ không thay thế bước này.

Xét một **tình huống mở rộng độc lập**, không phải hành vi đã triển khai trong `transform_orders`:

| Thành phần | Dữ kiện giả lập |
|---|---|
| Bảng đích ban đầu | O20, revision 1, số tiền 100 |
| Batch A | O20, revision 2, số tiền 200 |
| Quy tắc cập nhật | Chỉ thay bản đích khi revision đầu vào lớn hơn |
| Kỳ vọng sau A | Một dòng O20, revision 2, số tiền 200 |
| Batch B | Gửi lại đúng O20 revision 2, số tiền 200 |
| Kỳ vọng sau B | Vẫn một dòng O20 revision 2 |
| Batch C | O20 revision 1, số tiền 100 đến muộn |
| Kỳ vọng sau C | Vẫn một dòng O20 revision 2 |

Một ca tích hợp cho tình huống này cần:

1. Tạo đích riêng với đúng trạng thái ban đầu.
2. Chạy A và đọc lại bảng đích.
3. Chạy B, xác nhận không thêm dòng và không đổi dữ liệu.
4. Chạy C, xác nhận bản cũ không ghi đè bản mới.
5. Đối chiếu các trường cần thiết và dọn tài nguyên riêng của ca.

Đừng chỉ kiểm tra rằng câu SQL tạo ra một tập delta đúng rồi kết luận thao tác merge đã ghi đúng bảng. Logic chọn dữ liệu và hành vi ghi có thể hỏng độc lập.

Trong bộ ca có trạng thái, cần ghi thêm định danh batch, checkpoint, khóa đích và chính sách khôi phục nếu chúng ảnh hưởng hành vi. Chỉ thêm các thành phần cần cho thuộc tính đang chứng minh; không biến mọi kiểm thử logic thành một môi trường đầy đủ khó khởi tạo.

## 12. Đưa fixture vào quy trình DataOps

Một fixture hữu ích nên đi cùng thay đổi logic mà nó bảo vệ. Khi phát hiện lỗi, hãy cố rút ví dụ gây lỗi thành ca nhỏ có thể giải thích:

1. Ghi điều kiện lỗi và hành vi mong đợi.
2. Giữ những trường cần để tái hiện.
3. Loại dữ liệu không liên quan.
4. Thay nội dung nhạy cảm bằng dữ liệu giả nhưng giữ đặc điểm gây lỗi.
5. Viết kết quả kỳ vọng từ hợp đồng.
6. Đặt ca vào đúng tầng kiểm thử.

Đây là quy trình tạo ca hồi quy; không phải lý do để sao chép nguyên một batch sản xuất vào kho mã.

### 12.1. Phiên bản và thay đổi kết quả kỳ vọng

Nếu hợp đồng đổi từ khoảng đóng `[0, 10000]` sang `[1, 10000]`, ca số tiền 0 phải đổi kỳ vọng. Thay đổi cần nêu lý do nghiệp vụ hoặc kỹ thuật, không chỉ ghi “cập nhật test”.

Nếu chỉ refactor mã mà hợp đồng không đổi, kỳ vọng nên giữ nguyên. Một thay đổi mã và đổi toàn bộ oracle cùng lúc có thể làm mất khả năng phát hiện hồi quy.

Một ghi chú fixture ngắn có thể gồm:

```yaml
fixture_id: orders_small_v1
purpose: latest_revision_and_validation_boundaries
input_grain: order_revision_event
output_grain: selected_order
reference_customers: [C01, C02]
time_basis: UTC
window: "[2030-01-01T00:00:00Z, 2030-01-02T00:00:00Z)"
amount_unit: synthetic_minor_unit
expected_distinct_orders: 13
expected_accepted: 3
expected_rejected: 8
expected_outside: 2
```

Đây là metadata minh họa bên trong bài, không phải yêu cầu tạo thêm một file trong môi trường hiện tại.

### 12.2. Chọn bộ kiểm tra phù hợp với thay đổi

| Thay đổi | Fixture ưu tiên |
|---|---|
| Đổi điều kiện biên | Các điểm sát biên và fixture tổng hợp |
| Đổi thứ tự chọn phiên bản | Bản mới lỗi, đầu vào đảo thứ tự, xung đột |
| Đổi bộ đọc file | NULL/rỗng/kiểu/encoding và schema |
| Đổi join hoặc dữ liệu tham chiếu | Không khớp, nhiều khớp, khóa NULL |
| Đổi ghi gia tăng | Trạng thái ban đầu, gửi lại, bản cũ đến muộn |
| Đổi engine hoặc adapter | Ngữ nghĩa kiểu, timestamp, NULL trên engine đích |

Chọn theo rủi ro thay đổi giúp giữ phản hồi nhanh. Một bài kiểm thử logic nhỏ không cần gọi hệ thống bên ngoài nếu không có thuộc tính tích hợp cần kiểm tra. Ngược lại, một lỗi adapter không thể được giải quyết chỉ bằng thêm ca cho hàm Python mô phỏng.


## 13. Những lỗi thiết kế fixture thường gặp

| Lỗi thiết kế | Vì sao yếu | Cách cải thiện |
|---|---|---|
| Chỉ có dữ liệu hợp lệ ở giữa miền | Không phân biệt được toán tử ở biên | Thêm đúng biên và ngay ngoài biên |
| Dùng nhiều dòng ngẫu nhiên thay cho ca có mục đích | Có thể vẫn thiếu tình huống hiếm | Lập bảng quyết định trước |
| Mọi dòng đều có nhiều lỗi | Không biết quy tắc nào được kiểm tra | Cô lập từng lỗi và giữ một số ca tương tác |
| Kỳ vọng được sinh từ hàm cần kiểm thử | Sao chép cùng lỗi | Viết oracle từ hợp đồng hoặc phép tính độc lập |
| Chỉ kiểm tra tổng hoặc số dòng | Lỗi có thể bù trừ nhau | So sánh dòng, khóa, lý do và đơn vị |
| Chuyển kết quả thành tập | Che số lần xuất hiện | Dùng đa tập hoặc dãy theo hợp đồng |
| Dùng now() trong dữ liệu | Phụ thuộc thời điểm chạy | Cố định thời gian hoặc truyền đồng hồ |
| Hàm dựng tự làm sạch dữ liệu | Mất giá trị sai cần kiểm tra | Giữ dữ liệu thô tại ranh giới |
| Fixture dùng bảng tham chiếu đang sống | Kết quả đổi ngoài ý muốn | Ghim dữ liệu tham chiếu |
| Mượn fixture lớn của ca khác | Khó biết dữ kiện nào cần thiết | Tạo ca nhỏ có mục đích |
| Tăng kích thước để chứng minh hiệu năng | Không có môi trường và tiêu chí đo phù hợp | Thiết kế thử tải riêng |
| Đổi expected ngay khi test trượt | Có thể hợp thức hóa hồi quy | Xác định hợp đồng có đổi hay không |

Một fixture không cần bảo vệ mọi lỗi có thể tưởng tượng. Nó cần thể hiện rõ phạm vi đang được bảo vệ và giúp bổ sung ca khi có rủi ro mới.

## 14. Bài tập thực hành

Các bài tập dùng hợp đồng của bài, trừ khi đề nêu một tình huống mở rộng độc lập. Không cần truy cập dữ liệu thật hay chạy công cụ để giải. Nếu thực hành mã, sử dụng dữ liệu giả lập và môi trường học riêng.

### Bài 1. Chọn điểm đại diện và điểm biên

Bạn có một ca duy nhất với `amount_minor = "250"`, khách hàng C01, revision 1 và thời gian giữa cửa sổ. Ca đó được nhận.

Hãy bổ sung các giá trị để kiểm tra:

1. Hai biên số tiền và điểm ngay ngoài mỗi biên.
2. Chuỗi sai cú pháp, NULL và sai kiểu.
3. Mốc start và end của cửa sổ.
4. Timestamp có offset khác nhưng cùng chỉ start.

Với mỗi giá trị, ghi kết quả mong đợi. Cho biết nên dùng một fixture tổng hợp hay các ca riêng, và vì sao.

### Bài 2. Tự dựng đầu ra từ một batch nhỏ

Trong bài này, dùng cửa sổ và tập khách hàng của fixture chính. Tất cả thời gian là `2030-01-01T12:00:00Z`, trừ dòng ghi khác.

| Đơn | Revision | Khách hàng | Số tiền thô | Thời gian |
|---|---:|---|---|---|
| B01 | 1 | C01 | "100" | Giữa cửa sổ |
| B01 | 2 | C01 | "-1" | Giữa cửa sổ |
| B02 | 1 | C02 | "0" | Đúng start |
| B02 | 1 | C02 | "0" | Đúng start, gửi lại y hệt |
| B03 | 3 | C01 | "500" | Giữa cửa sổ |
| B03 | 3 | C01 | "501" | Giữa cửa sổ |
| B04 | 1 | C99 | "1.5" | Giữa cửa sổ |
| B05 | 1 | C01 | "500" | Đúng end |

Hãy viết ba đầu ra kỳ vọng. Có bao nhiêu dòng sự kiện, bao nhiêu khóa đơn và bao nhiêu đơn trong mỗi đầu ra? Vì sao B04 không có lý do INVALID_AMOUNT?

### Bài 3. Tìm ca phát hiện một thay đổi sai

Một người sửa mã theo các cách sau:

- M1: đổi kiểm tra số tiền thành `0 < amount < 10000`.
- M2: đổi cửa sổ thành `start <= stamp <= end`.
- M3: lọc bỏ các dòng có số tiền âm trước khi chọn revision lớn nhất.
- M4: chuyển đầu ra sang `set` để loại trùng trước so sánh.
- M5: chọn dòng cuối cùng trong nhóm thay vì revision lớn nhất.
- M6: cho timestamp thiếu offset mang múi giờ máy đang chạy.

Với mỗi thay đổi, chỉ ra một fixture/ca cụ thể có thể phát hiện. Nếu các ca hiện có chưa đủ chứng minh một trường hợp, mô tả ca tối thiểu cần thêm.

### Bài 4. Đánh giá một oracle yếu

Một phép kiểm tra được viết như sau:

```python
result = transform_orders(FIXTURE, CUSTOMERS, START, END)
self.assertEqual(len(result.accepted), 3)
self.assertEqual(sum(row[3] for row in result.accepted), 10300)
```

Một triển khai sai trả:

```text
O01 revision 2, amount 200
O02 revision 1, amount 100
O03 revision 1, amount 10000
```

Các trường còn lại giống kỳ vọng.

Hai phép kiểm tra có phát hiện lỗi không? Hãy đề xuất phép kiểm tra chính và hai kiểm tra phụ hữu ích. Vì sao không nên tạo expected bằng cách chạy phiên bản hiện tại của hàm rồi chép tự động?

### Bài 5. Dữ liệu thiếu, rỗng và sai kiểu

Bạn muốn thử tầng đọc JSON. Có năm đối tượng:

```json
[
  {"order_id": "J01", "amount_minor": null},
  {"order_id": "J02", "amount_minor": ""},
  {"order_id": "J03", "amount_minor": "0"},
  {"order_id": "J04", "amount_minor": 0},
  {"order_id": "J05"}
]
```

Người viết helper dùng `str(record.get("amount_minor"))` trước khi dựng `RawOrder`.

Hãy chỉ ra thông tin bị mất hoặc thay đổi. Nếu hợp đồng tầng đọc yêu cầu giữ phân biệt “thiếu trường” với “trường có null”, fixture và đầu ra kỳ vọng cần thêm gì? Có nên dùng bộ fixture chỉ bắt đầu từ `RawOrder` để chứng minh tầng đọc JSON đúng không?

### Bài 6. Thứ tự, gửi lại và trạng thái bảng đích

Một đội có hai phép kiểm tra:

```text
transform(reversed(rows)) == transform(rows)
transform(rows + rows) == transform(rows)
```

Họ kết luận pipeline ghi vào bảng đích sẽ không nhân đôi dữ liệu khi chạy lại.

Hãy giải thích kết luận nào được hỗ trợ và kết luận nào chưa được hỗ trợ. Thiết kế một fixture có trạng thái tối thiểu với:

- Đích ban đầu có một phiên bản cũ.
- Một batch cập nhật.
- Gửi lại batch đó.
- Một bản cũ đến muộn.

Ghi kết quả đích kỳ vọng sau từng bước và các điều kiện phải cô lập khi chạy ca này.

### Bài 7. Cardinality của bảng tham chiếu

Một phép join có dữ liệu:

```text
orders:
  O30, C01, amount 400
  O31, C99, amount 600

customers:
  C01, group-a
  C01, group-b
```

Hợp đồng đầu ra cần tối đa một dòng cho mỗi đơn và cần ghi lại đơn không khớp khách hàng.

Hãy nêu hai lỗi mà inner join trực tiếp có thể che hoặc tạo ra. Đề xuất kỳ vọng theo một chính sách kiểm soát rõ ràng, bao gồm cách xử lý C01 trùng trong bảng tham chiếu. Vì sao chuyển kết quả thành dictionary theo order_id không đủ để kiểm tra?

### Bài 8. Giữ bộ fixture nhỏ khi hợp đồng thay đổi

Quy tắc mới cho phép số tiền đến 20.000 và thêm một trường `channel` có ba giá trị `web`, `app`, `store`. Giá trị khác hoặc NULL bị từ chối. Các quy tắc còn lại không đổi.

Hãy đề xuất:

1. Những điểm biên số tiền cần sửa hoặc thêm.
2. Các ca đại diện cho channel.
3. Một ca tương tác có nhiều lỗi để xác nhận thứ tự lý do.
4. Cách cập nhật fixture tổng hợp mà không làm mọi dòng thay đổi vô cớ.
5. Những thông tin cần nêu khi đổi expected.

Không cần tạo toàn bộ tích Descartes của mọi số tiền, khách hàng, thời gian và channel. Hãy giải thích khi nào cần thêm một tổ hợp tương tác.

## 15. Đáp án và hướng dẫn giải

### Đáp án bài 1

Một bộ tối thiểu hợp lý về số tiền:

| Giá trị thô | Kỳ vọng nếu các trường khác hợp lệ |
|---|---|
| "-1" | AMOUNT_OUT_OF_RANGE |
| "0" | Nhận |
| "10000" | Nhận |
| "10001" | AMOUNT_OUT_OF_RANGE |
| "1.5" | INVALID_AMOUNT |
| None | INVALID_AMOUNT |
| 250 kiểu số nguyên | INVALID_AMOUNT theo hợp đồng dữ liệu thô |

Có thể thêm "1" và "9999" trong bảng tham số hóa để bảo vệ các điểm sát bên trong miền.

Đối với thời gian:

| Giá trị | Kỳ vọng |
|---|---|
| 2030-01-01T00:00:00Z | Nhận |
| 2030-01-02T00:00:00Z | outside |
| 2030-01-01T07:00:00+07:00 | Nhận, chuẩn hóa thành start UTC |
| 2029-12-31T23:59:59.999999Z | outside |
| 2030-01-01T23:59:59.999999Z | Nhận |

Nên có ca riêng cho các ranh giới để thông báo thất bại dễ hiểu, cùng một fixture tổng hợp ngắn cho tương tác chọn phiên bản và phân loại. Không cần gộp mọi biến thể vào một bảng rất dài.

### Đáp án bài 2

`accepted`:

```text
B02, revision 1, C02, amount 0, 2030-01-01T00:00:00Z
```

`rejected`:

```text
B01, revision 2, AMOUNT_OUT_OF_RANGE
B03, revision 3, REVISION_CONFLICT
B04, revision 1, UNKNOWN_CUSTOMER
```

`outside`:

```text
B05, revision 1
```

Có 8 sự kiện, 5 khóa đơn, chia thành `1 accepted + 3 rejected + 1 outside`.

B01 không quay về bản revision 1. B02 chỉ xuất hiện một lần vì gửi lại y hệt. B03 có hai payload khác nhau ở cùng revision cao nhất. B04 có cả khách hàng lạ lẫn cú pháp tiền sai, nhưng thứ tự ưu tiên kiểm tra khách hàng trước nên trả UNKNOWN_CUSTOMER.

Nếu muốn thu thập mọi lý do, cần thay hợp đồng đầu ra và oracle; không tùy ý thêm lý do thứ hai vào một ca đang kiểm tra mô hình một lý do chính.

### Đáp án bài 3

| Thay đổi | Ca phát hiện |
|---|---|
| M1 | "0" và "10000" phải được nhận |
| M2 | O10 hoặc ca timestamp đúng end phải vào outside |
| M3 | O12: revision 2 âm phải bị từ chối, không nhận revision 1 |
| M4 | Một ca kiểm tra số lần xuất hiện sau lỗi nhân dòng; so sánh đa tập/dãy |
| M5 | Ca đảo thứ tự fixture; hoặc hai revision với bản lớn đứng trước bản nhỏ |
| M6 | O09 thiếu offset phải INVALID_TIMESTAMP |

M4 là thay đổi ở cách kiểm thử nên bản thân nó có thể làm mất khả năng phát hiện lỗi trùng. Hãy có một ca mà kết quả lỗi giả định có hai bản sao của dòng được nhận, rồi xác nhận phép so sánh vẫn phát hiện số lần xuất hiện thừa. Với hàm minh họa, ca exact retry và oracle toàn bộ dãy bảo vệ đầu ra một dòng; đừng thay phép so sánh đó bằng tập.

Đối với M5, một ca tối thiểu là:

```text
OX revision 2 amount "300"
OX revision 1 amount "250"
```

Kỳ vọng nhận revision 2 và số tiền 300 bất kể thứ tự. Chỉ kiểm tra dữ liệu được sắp tăng revision có thể không phát hiện cách chọn “dòng cuối”.

### Đáp án bài 4

Hai phép kiểm tra đều qua: vẫn có ba dòng và tổng vẫn là `200 + 100 + 10000 = 10300`. Hai sai lệch số tiền đã bù trừ nhau.

Phép kiểm tra chính là so sánh toàn bộ đầu ra với `EXPECTED` đã viết độc lập, gồm khóa, revision, giá trị chuẩn hóa và các đầu ra rejected/outside.

Hai kiểm tra phụ có thể là:

- Đối soát số khóa đơn giữa các nhóm đầu ra và xác nhận không giao nhau.
- Xác nhận duy nhất theo order_id ở mỗi nhóm và đúng kiểu của các trường quan trọng.

Có thể giữ tổng tiền như một kiểm tra phụ để chẩn đoán, nhưng nó không thay thế oracle theo dòng.

Tự lấy đầu ra hiện tại làm expected chỉ đóng băng hành vi hiện tại. Nếu hành vi đó đã sai, bộ kiểm thử sẽ bảo vệ lỗi. Một snapshot đầu ra được tạo tự động chỉ có giá trị sau khi người chịu trách nhiệm đối chiếu với hợp đồng và chấp nhận các giá trị có căn cứ.

### Đáp án bài 5

Helper làm thay đổi:

- J01: null thành chuỗi `"None"`.
- J02: vẫn là chuỗi rỗng.
- J03: vẫn là `"0"`.
- J04: số 0 thành chuỗi `"0"`, mất khác biệt kiểu với J03.
- J05: thiếu trường cũng thành `"None"`, mất khác biệt với J01.

Nếu phải giữ khác biệt thiếu trường/null, tầng đọc có thể dùng một dấu hiệu riêng cho trường vắng hoặc trả trạng thái kiểm tra lược đồ trước khi dựng `RawOrder`. Oracle cần xác nhận:

- J05 có mã thiếu trường theo hợp đồng tầng đọc.
- J01 giữ NULL hoặc đi vào mã giá trị không hợp lệ tương ứng.
- J03 giữ chuỗi.
- J04 giữ số hoặc bị từ chối sai kiểu, không tự biến thành J03.

Fixture bắt đầu từ `RawOrder` không chạy qua bộ đọc JSON nên không chứng minh được ánh xạ của tầng đó. Cần fixture đi từ nội dung JSON hoặc đối tượng JSON đã giải mã ở đúng ranh giới bạn muốn kiểm tra.

### Đáp án bài 6

Hai phép kiểm tra hỗ trợ tính không phụ thuộc thứ tự và khử bản gửi lại trong phạm vi một lần gọi hàm. Chúng không chứng minh ghi hai lần vào một bảng đích không nhân đôi, cũng không kiểm tra transaction, merge, checkpoint hoặc khôi phục sau lỗi.

Một fixture có trạng thái tối thiểu:

| Bước | Dữ liệu vào hoặc đích | Đích kỳ vọng |
|---|---|---|
| Chuẩn bị | O20 revision 1, amount 100 | Một dòng revision 1 |
| A | O20 revision 2, amount 200 | Một dòng revision 2, amount 200 |
| B | Gửi lại đúng A | Vẫn một dòng revision 2, amount 200 |
| C | O20 revision 1, amount 100 | Vẫn một dòng revision 2, amount 200 |

Ca cần đích riêng, trạng thái ban đầu rõ, định danh lần chạy/batch phù hợp và đọc lại kết quả sau từng bước. Không dùng bảng mà ca khác đang ghi. Việc dọn dẹp chỉ tác động tài nguyên riêng của ca. Nếu checkpoint tham gia hành vi, trạng thái checkpoint cũng phải được chuẩn bị và đối chiếu.

### Đáp án bài 7

Inner join trực tiếp có thể:

- Nhân O30 thành hai dòng vì C01 có hai dòng tham chiếu.
- Làm mất O31 vì C99 không khớp, trong khi hợp đồng yêu cầu ghi lại đơn không khớp.

Một chính sách rõ ràng là kiểm tra tính duy nhất của bảng tham chiếu trước khi join và chặn bước khi khóa tham chiếu trùng. Theo chính sách đó, kỳ vọng của ca là một lỗi cardinality có thông tin C01, không có kết quả công bố. Sau khi dữ liệu tham chiếu được sửa thành duy nhất, ca khác kiểm tra O30 được nhận và O31 được đưa vào đầu ra không khớp.

Một chính sách khác có thể cách ly từng khóa trùng và tiếp tục xử lý khóa không bị ảnh hưởng, nhưng phải ghi thành hợp đồng và oracle riêng. Không tùy ý chọn group-a hoặc group-b.

Dictionary theo order_id có thể ghi đè một dòng O30 bằng dòng còn lại, che bằng chứng nhân dòng. Cần kiểm tra số lần xuất hiện trước khi chuyển đổi, hoặc đối chiếu đa tập/dãy có giữ cardinality.

### Đáp án bài 8

Biên số tiền mới cần tối thiểu:

```text
-1, 0, 1
19999, 20000, 20001
```

Nếu 10.001 từng là ca ngoài miền, nó nay nằm trong miền. Cần đổi kỳ vọng có căn cứ hoặc thay bằng 20.001 để ca tiếp tục bảo vệ biên trên. Giữ một giá trị như 10.001 ở ca hồi quy có thể hữu ích nếu muốn chứng minh miền thực sự được mở rộng.

Channel cần đại diện:

- web, app, store đều hợp lệ.
- Một giá trị lạ như kiosk bị từ chối.
- NULL bị từ chối.
- Chuỗi rỗng, chữ hoa hoặc khoảng trắng nếu hợp đồng định nghĩa rõ cách xử lý chúng.

Cần quyết định vị trí kiểm tra channel trong thứ tự lý do trước khi viết ca nhiều lỗi. Ví dụ, nếu channel được kiểm tra sau khách hàng nhưng trước số tiền, một đơn C99, channel kiosk, amount "-1" phải trả UNKNOWN_CUSTOMER. Một ca khác có khách hàng hợp lệ nhưng channel kiosk và amount "-1" phải trả mã channel.

Với fixture tổng hợp, thêm channel hợp lệ mặc định cho các dòng đang bảo vệ quy tắc khác; thay dữ kiện biên trên ở đúng các dòng liên quan và thêm một số ca channel riêng. Không đổi toàn bộ mã đơn, thời gian hoặc số tiền không liên quan.

Khi đổi expected, nêu hợp đồng mới, phạm vi hiệu lực, những ca thay đổi hành vi và lý do. Nếu chỉ sửa mã mà hợp đồng chưa đổi thì không tự đổi oracle để làm test qua.

Không cần toàn bộ tích Descartes khi các quy tắc độc lập. Cần thêm tổ hợp khi thứ tự, điều kiện phụ thuộc hoặc tương tác có thể đổi kết quả: channel quyết định giới hạn tiền, revision mới thay channel, hoặc dữ liệu sai ở nhiều trường cần một lý do ưu tiên xác định.

## 16. Tự đối chiếu một fixture trước khi đưa vào bộ kiểm thử

Bạn nên có thể trả lời ngắn gọn:

- Hợp đồng nào đang được kiểm tra và đơn vị của từng trường là gì?
- Mỗi dòng tồn tại để phân biệt hành vi nào?
- Có đại diện cho đúng biên, ngay ngoài biên, NULL và sai kiểu ở đúng tầng không?
- Kết quả kỳ vọng có được xác định độc lập với triển khai không?
- Phép so sánh có bắt được cả dòng thiếu, dòng thừa và dòng trùng không?
- Thời gian, tham chiếu, trạng thái ban đầu và phụ thuộc có được cố định không?
- Ca chạy riêng hoặc đảo thứ tự có còn đúng không?
- Những thuộc tính nào chưa được chứng minh và cần kiểm thử ở tầng khác?

Fixture nhỏ tốt giúp một lỗi trở thành ví dụ có thể đọc, giải thích và giữ lại lâu dài. Khi hợp đồng, dữ liệu và oracle gắn chặt với nhau, vài dòng có chủ đích có thể bảo vệ logic tốt hơn một tập lớn mà không ai biết đang kiểm tra điều gì.
