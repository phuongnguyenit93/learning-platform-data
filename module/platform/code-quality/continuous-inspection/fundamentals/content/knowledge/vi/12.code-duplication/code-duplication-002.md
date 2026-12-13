# Phân biệt dòng giống nhau, token giống nhau và ý nghĩa nghiệp vụ giống nhau

Khi đánh giá duplication (mã trùng lặp), cần phân biệt ba mức độ tương đồng: các dòng văn bản giống nhau, chuỗi token giống nhau và các đoạn mã thực hiện cùng một ý nghĩa nghiệp vụ. Ba mức độ này có liên quan nhưng không đồng nhất. Hai đoạn mã có thể trông giống nhau mà phục vụ hai quy tắc khác nhau; ngược lại, hai đoạn mã có thể viết rất khác nhau nhưng vẫn thực hiện cùng một phép tính hoặc quyết định nghiệp vụ.

Phân biệt đúng giúp nhóm đọc cảnh báo của công cụ phân tích chất lượng chính xác hơn và quyết định khi nào nên tái cấu trúc. Nếu chỉ nhìn tỷ lệ duplication, nhóm có thể hợp nhất những đoạn mã không nên hợp nhất hoặc bỏ qua những quy tắc nghiệp vụ bị sao chép nhưng không có nhiều dòng giống nhau. Trong quy trình đánh giá tại commit, pull request (PR) và CI, chỉ số duplication cần được xem cùng coverage, complexity, cảnh báo và ngữ cảnh thay đổi.

## 1. Ba câu hỏi khác nhau khi nói về mã trùng lặp

Khi phát hiện hai đoạn mã tương tự, hãy tách câu hỏi thành ba lớp:

1. **Văn bản có giống nhau không?** Các dòng có cùng ký tự, câu lệnh và thứ tự hay chỉ giống một phần?
2. **Cấu trúc token có giống nhau không?** Sau khi bỏ qua khoảng trắng, định dạng hoặc chuẩn hóa tên biến, hai đoạn mã còn cùng chuỗi thành phần cú pháp hay không?
3. **Ý nghĩa nghiệp vụ có giống nhau không?** Hai đoạn mã có thực hiện cùng một quy tắc, cùng một quyết định hoặc cùng một phép biến đổi dữ liệu không?

Hai lớp đầu chủ yếu nói về hình thức và cấu trúc mã. Lớp thứ ba nói về ý định và hành vi. Công cụ phát hiện duplication thường làm tốt hơn với các mẫu dựa trên dòng hoặc token; việc xác định hai đoạn mã có cùng ý nghĩa nghiệp vụ thường cần hiểu tên miền, đầu vào, điều kiện và tác động của chúng.

| Mức tương đồng | Đối tượng được so sánh | Có thể nhận biết bằng cách nào? | Câu hỏi quan trọng |
|---|---|---|---|
| Dòng giống nhau | Văn bản của các dòng mã | So sánh dòng sau một số bước chuẩn hóa | Các dòng có thực sự giống nhau về nội dung không? |
| Token giống nhau | Chuỗi token và cấu trúc cú pháp | Phân tích từ vựng hoặc cú pháp, có thể chuẩn hóa định danh | Mẫu cấu trúc có lặp lại dù tên biến hay định dạng khác nhau không? |
| Ý nghĩa nghiệp vụ giống nhau | Hành vi, quy tắc và mục đích của mã | Phân tích ngữ cảnh, kiểm thử, hợp đồng và review nghiệp vụ | Hai đoạn mã có cùng lý do tồn tại và cần thay đổi cùng nhau không? |

Không có một mức tương đồng nào tự động chứng minh rằng cần trích xuất thành hàm hoặc module dùng chung. Quyết định tái sử dụng còn phụ thuộc vào trách nhiệm, ranh giới module và lý do thay đổi của từng đoạn mã.

## 2. Dòng giống nhau: trùng lặp ở mức văn bản

Ở mức đơn giản nhất, hai đoạn mã có các dòng giống nhau khi văn bản của chúng trùng khớp hoàn toàn hoặc gần hoàn toàn theo quy tắc so sánh đã chọn. Ví dụ:

```java
if (order == null) {
    throw new IllegalArgumentException("order is required");
}

if (order == null) {
    throw new IllegalArgumentException("order is required");
}
```

Hai khối trên có các dòng giống nhau. Nếu cùng một điều kiện kiểm tra đầu vào được sao chép ở nhiều nơi, thay đổi cách xử lý lỗi hoặc thông điệp có thể yêu cầu cập nhật nhiều vị trí.

Tuy nhiên, so sánh văn bản rất nhạy với cách viết. Hai đoạn sau có thể có hành vi tương tự nhưng không còn giống từng dòng:

```java
if (order == null) {
    throw new IllegalArgumentException("order is required");
}
```

```java
if (null == order) throw new IllegalArgumentException("order is required");
```

Khác biệt về định dạng hoặc thứ tự biểu thức có thể làm thay đổi kết quả so sánh dòng, dù ý nghĩa của đoạn kiểm tra vẫn như nhau trong ngôn ngữ này. Vì thế, công cụ thường cần chuẩn hóa hoặc chuyển sang so sánh token để phát hiện các trường hợp không trùng khớp văn bản tuyệt đối.

### Khi dòng giống nhau không phải là vấn đề cần refactor

Một số dòng lặp lại là tự nhiên và không đại diện cho cùng một quy tắc nghiệp vụ:

- Khai báo trường dữ liệu trong các DTO có cấu trúc tương tự nhưng biểu diễn các đối tượng khác nhau.
- Các bước thiết lập dữ liệu đầu vào trong test, nơi sự lặp lại giúp từng trường hợp kiểm thử độc lập và dễ đọc.
- Mã sinh tự động từ schema hoặc công cụ sinh client.
- Các lệnh cấu hình hoặc khai báo bắt buộc theo framework.

Ví dụ, `customerId` trong `CustomerRequest` và `supplierId` trong `SupplierRequest` có thể được khai báo bằng các dòng rất giống nhau. Việc chúng có cùng kiểu dữ liệu không có nghĩa hai khái niệm cần được gộp thành một đối tượng nghiệp vụ. Cần xem xét vai trò và quy tắc của dữ liệu trước khi hành động.

## 3. Token giống nhau: trùng lặp ở mức cấu trúc mã

Token là đơn vị cú pháp mà trình phân tích từ vựng nhận diện, chẳng hạn từ khóa, tên định danh, toán tử, dấu phân cách, chuỗi và literal. So sánh token giúp nhận ra những đoạn mã có cấu trúc giống nhau ngay cả khi khoảng trắng, xuống dòng hoặc một số tên biến khác nhau.

Ví dụ, hai phương thức sau khác tên biến và tên tham số nhưng có cùng cấu trúc:

```java
public Money calculateShipping(Order order) {
    if (order.subtotal().isAtLeast(freeThreshold)) {
        return Money.zero(order.currency());
    }
    return order.shippingZone().baseFee();
}
```

```java
public Money calculateHandling(Parcel parcel) {
    if (parcel.value().isAtLeast(freeHandlingLimit)) {
        return Money.zero(parcel.currency());
    }
    return parcel.route().handlingFee();
}
```

Sau khi chuẩn hóa tên định danh, công cụ có thể nhận ra mẫu điều kiện và cấu trúc trả về tương tự. Đây là tín hiệu để review, nhưng chưa đủ để kết luận hai phương thức đang thực hiện cùng một quy tắc. Một phương thức tính phí giao hàng, phương thức kia tính phí xử lý; ngưỡng miễn phí, nguồn dữ liệu và chính sách có thể thay đổi độc lập.

### Chuẩn hóa token có thể gồm những gì?

Tùy công cụ và ngôn ngữ, bước so sánh có thể:

- Bỏ qua khoảng trắng, xuống dòng và một số chú thích.
- Chuẩn hóa tên biến, tên tham số hoặc tên hàm thành ký hiệu chung.
- Chuẩn hóa literal hoặc một số giá trị để nhận diện mẫu cấu trúc.
- So sánh chuỗi token hoặc cây cú pháp thay vì từng dòng văn bản.
- Chỉ báo cáo khối vượt qua ngưỡng số dòng hoặc token tối thiểu.

Các bước chuẩn hóa càng mạnh thì khả năng tìm thấy mẫu tương tự càng cao, nhưng nguy cơ báo những đoạn mã giống hình thức mà khác ý nghĩa cũng tăng. Vì vậy, kết quả phụ thuộc vào rule, ngưỡng, loại file, ngôn ngữ và chính sách loại trừ trong quality profile.

### Phân loại clone thường gặp

Trong nghiên cứu và công cụ phân tích mã, các dạng clone thường được mô tả theo bốn nhóm. Tên gọi và cách triển khai có thể khác nhau giữa công cụ, nhưng cách phân loại sau giúp đọc kết quả:

| Nhóm | Đặc điểm | Ví dụ thay đổi giữa hai đoạn |
|---|---|---|
| Type 1 — clone giống hệt | Nội dung mã giống nhau, có thể bỏ qua khác biệt định dạng và chú thích | Chỉ đổi khoảng trắng hoặc xuống dòng |
| Type 2 — clone cùng cấu trúc | Cấu trúc token giống nhau sau khi chuẩn hóa | Đổi tên biến, tham số hoặc một số literal |
| Type 3 — clone gần giống | Có cùng phần lớn cấu trúc nhưng một số câu lệnh được thêm, bỏ hoặc sửa | Thêm điều kiện, đổi một câu lệnh hoặc thay thứ tự một phần |
| Type 4 — clone tương đương về hành vi | Cấu trúc có thể khác nhưng thực hiện hành vi tương đương | Dùng thuật toán hoặc biểu thức khác để tạo cùng kết quả |

Phần lớn bộ phát hiện duplication dựa trên dòng hoặc token tập trung vào Type 1, Type 2 và một phần Type 3. Type 4 khó phát hiện hơn vì cần suy luận hành vi trong ngữ cảnh; không nên giả định báo cáo token duplication đã bao phủ các đoạn mã tương đương về nghiệp vụ.

## 4. Ý nghĩa nghiệp vụ giống nhau: trùng lặp về quy tắc hoặc hành vi

Hai đoạn mã có ý nghĩa nghiệp vụ giống nhau khi chúng thực hiện cùng một quy tắc hoặc quyết định trong cùng ngữ cảnh, kể cả khi cách viết khác nhau. Đây là lớp quan trọng khi tìm nợ kỹ thuật vì việc sao chép một quy tắc có thể khiến các nơi xử lý không đồng bộ sau này.

Ví dụ, hai API cùng áp dụng quy tắc miễn phí vận chuyển cho đơn hàng đạt ngưỡng. Một API viết điều kiện trực tiếp, API kia gọi một hàm phụ:

```java
if (order.total().compareTo(freeShippingThreshold) >= 0) {
    fee = Money.zero(order.currency());
}
```

```java
fee = isEligibleForFreeShipping(order)
    ? Money.zero(order.currency())
    : calculateBaseFee(order);
```

Nếu `isEligibleForFreeShipping` kiểm tra đúng cùng ngưỡng và cùng điều kiện nghiệp vụ, hai nơi đang phụ thuộc vào cùng một quy tắc. Nếu quy tắc bị sao chép ở nhiều thành phần, khi chính sách thay đổi nhóm phải tìm và cập nhật tất cả vị trí. Bỏ sót một nơi có thể khiến hai API đưa ra kết quả khác nhau.

Ngược lại, hai đoạn token giống nhau chưa chắc có cùng ý nghĩa nghiệp vụ. Ví dụ, một đoạn so sánh ngưỡng áp dụng cho miễn phí giao hàng và đoạn còn lại áp dụng cho hạn mức tín dụng có thể cùng hình thức nhưng có chủ sở hữu, dữ liệu và lý do thay đổi khác nhau.

### Cách kiểm tra ý nghĩa nghiệp vụ

Khi nghi ngờ hai đoạn mã thực hiện cùng quy tắc, hãy xác minh:

1. **Đầu vào:** hai đoạn nhận cùng loại dữ liệu hay các khái niệm nghiệp vụ khác nhau?
2. **Điều kiện:** chúng kiểm tra cùng một quy tắc, ngưỡng, trạng thái và ngoại lệ không?
3. **Đầu ra và tác động:** kết quả trả về hoặc thay đổi trạng thái có cùng ý nghĩa không?
4. **Ranh giới:** chúng thuộc cùng một miền nghiệp vụ hoặc cùng một thành phần chịu trách nhiệm không?
5. **Lý do thay đổi:** khi quy tắc thay đổi, các đoạn mã có cần được cập nhật cùng lúc không?
6. **Kiểm thử:** test hiện tại có xác nhận được các trường hợp biên và sự tương đương hành vi không?

Nếu hai đoạn có cùng mục đích và cùng lý do thay đổi, một abstraction dùng chung có thể giúp giảm nguy cơ lệch quy tắc. Nếu chúng chỉ giống cú pháp nhưng có lý do thay đổi độc lập, giữ riêng có thể làm ranh giới nghiệp vụ rõ hơn.

## 5. Đối chiếu ba mức tương đồng qua ví dụ

Giả sử hệ thống có hai đoạn mã xác thực điều kiện trước khi cho phép thao tác. Có thể quan sát chúng theo ba lớp:

| Quan sát | Dòng giống nhau | Token giống nhau | Ý nghĩa nghiệp vụ giống nhau |
|---|---|---|---|
| Đổi định dạng | Có thể làm mất so khớp dòng | Thường vẫn nhận ra sau khi bỏ qua định dạng | Không làm thay đổi ý nghĩa |
| Đổi tên biến | Văn bản không còn giống hoàn toàn | Có thể vẫn khớp sau khi chuẩn hóa định danh | Cần xem biến mới có đại diện cùng khái niệm không |
| Đổi một vài câu lệnh | Khối dòng có thể khác đáng kể | Có thể chỉ còn khớp một phần | Có thể vẫn cùng quy tắc nếu hành vi tương đương |
| Viết bằng cấu trúc khác | Khó phát hiện bằng so sánh dòng | Có thể không còn khớp token | Có thể vẫn thực hiện cùng quy tắc nghiệp vụ |
| Cùng mẫu cú pháp nhưng khác miền | Có thể trùng nhiều dòng | Có thể trùng nhiều token | Không nhất thiết cùng ý nghĩa hoặc cùng lý do thay đổi |

Ví dụ nhỏ về hai cách viết tương đương trong cùng ngữ cảnh:

```java
if (isEligible) {
    return true;
}
return false;
```

```java
return isEligible;
```

Hai đoạn có cấu trúc và số dòng khác nhau nhưng trả về cùng giá trị boolean nếu `isEligible` là cùng một điều kiện. Đây là tương đương hành vi đơn giản, không nhất thiết là vấn đề duplication cần xử lý. Nếu điều kiện `isEligible` được tự cài đặt lặp lại ở nhiều module, phần quy tắc bên trong mới là nơi cần điều tra.

Một ví dụ khác là hai đoạn cùng có vòng lặp và câu lệnh `if`, nhưng một đoạn lọc đơn hàng quá hạn còn đoạn kia lọc tài khoản bị khóa. Token tương tự có thể chỉ phản ánh mẫu xử lý phổ biến, không chứng minh chúng nên dùng chung một hàm. Tách hoặc gộp chỉ dựa trên hình dáng cú pháp sẽ dễ tạo abstraction không đúng ranh giới.

## 6. Công cụ phát hiện duplication nhìn thấy điều gì?

Các công cụ phân tích chất lượng mã thường quét file nguồn, áp dụng rule phát hiện clone và báo các khối được xem là trùng lặp. Kết quả có thể phụ thuộc vào:

- Ngôn ngữ lập trình và bộ phân tích tương ứng.
- Số dòng hoặc số token tối thiểu để một khối được tính là duplication.
- Việc chuẩn hóa khoảng trắng, chú thích, tên định danh và literal.
- Loại file được phân tích và các đường dẫn bị loại trừ.
- Cách nhóm các khối clone, tính số dòng trùng và tỷ lệ duplication.
- Phiên bản scanner, analyzer và cấu hình quality profile.

Do đó, không nên mặc định mọi công cụ dùng cùng thuật toán hoặc cùng ngưỡng. Khi đọc báo cáo, hãy kiểm tra tài liệu và cấu hình của công cụ trong dự án để hiểu chính xác chỉ số đang đo gì.

### Đọc tỷ lệ duplication

Một số công cụ báo tỷ lệ dòng trùng lặp trên tổng số dòng được phân tích. Có thể hình dung công thức khái quát:

\[
\text{Duplication rate} = \frac{\text{Số dòng được tính là trùng lặp}}{\text{Tổng số dòng thuộc phạm vi đo}} \times 100\%
\]

Đây chỉ là cách diễn giải chung. Cách tính chính xác, mẫu số, quy tắc gom nhóm và cách xử lý file loại trừ tùy công cụ. Hãy dùng định nghĩa trong báo cáo của dự án khi so sánh hoặc đặt quality gate.

Tỷ lệ tổng thể có thể che khuất vấn đề cục bộ. Một module quan trọng có nhiều logic trùng lặp có thể bị làm loãng bởi một repository lớn với nhiều file không có duplication. Vì vậy, nên xem thêm vị trí khối trùng, số lần xuất hiện, phạm vi module và mức độ quan trọng của quy tắc.

### Ngưỡng phát hiện và false positive

Ngưỡng tối thiểu giúp bỏ qua các đoạn rất ngắn và phổ biến, chẳng hạn một dòng khai báo hoặc mẫu cú pháp bắt buộc. Tuy nhiên:

- Ngưỡng quá thấp có thể tạo nhiều cảnh báo ít giá trị.
- Ngưỡng quá cao có thể bỏ sót những quy tắc bị sao chép trong các khối ngắn.
- Chuẩn hóa quá mạnh có thể nhóm các đoạn giống cấu trúc nhưng khác mục đích.
- Loại trừ file quá rộng có thể che mất vấn đề trong mã do nhóm trực tiếp duy trì.

False positive cần được xác minh bằng ngữ cảnh và chính sách cấu hình. Nếu một loại file thực sự không thuộc phạm vi đánh giá, hãy ghi nhận lý do loại trừ và giữ chính sách nhất quán. Không nên loại trừ chỉ để làm tỷ lệ đẹp hơn.

## 7. Quyết định khi nào nên hợp nhất mã trùng lặp

Phát hiện duplication là bước đầu để điều tra, không phải yêu cầu tự động refactor. Trước khi trích xuất thành hàm, lớp hoặc module dùng chung, hãy cân nhắc:

| Tình huống | Hướng xử lý thường phù hợp | Lý do |
|---|---|---|
| Cùng quy tắc nghiệp vụ, cùng lý do thay đổi | Cân nhắc trích xuất logic dùng chung | Giảm nguy cơ cập nhật thiếu một nơi |
| Cùng cấu trúc nhưng khác quy tắc và chủ sở hữu | Giữ riêng hoặc chỉ chia sẻ phần kỹ thuật thực sự chung | Tránh ghép các miền nghiệp vụ độc lập |
| Mã sinh tự động | Quản lý nguồn sinh và chính sách loại trừ phù hợp | Sửa file sinh có thể bị ghi đè ở lần sinh tiếp theo |
| Mẫu test lặp lại nhưng giúp test độc lập, dễ đọc | Chỉ trích xuất fixture/helper khi cải thiện khả năng hiểu | Tránh làm test phụ thuộc lẫn nhau hoặc che ý định test |
| Đoạn lặp ngắn, phổ biến và ít thay đổi | Có thể giữ nguyên | Chi phí abstraction có thể lớn hơn lợi ích |
| Cùng quy tắc nhưng mỗi nơi có ngoại lệ riêng | Làm rõ quy tắc chung và điểm mở rộng trước khi hợp nhất | Tránh tạo hàm dùng chung với nhiều tham số và nhánh khó hiểu |

### Dấu hiệu nên tạo thành phần dùng chung

- Quy tắc có một định nghĩa nghiệp vụ ổn định và nhiều nơi cần dùng.
- Các bản sao thường phải được sửa cùng lúc khi chính sách thay đổi.
- Có thể đặt thành phần chung ở module mà các bên sử dụng phụ thuộc hợp lý.
- Tên và giao diện của thành phần có thể diễn đạt rõ ý nghĩa mà không cần nhiều cờ điều khiển.
- Có thể viết test độc lập cho hành vi chung và các trường hợp ngoại lệ.

### Dấu hiệu nên giữ các đoạn mã tách biệt

- Hai đoạn chỉ giống cú pháp nhưng đại diện cho hai khái niệm khác nhau.
- Chúng thay đổi vì các lý do nghiệp vụ khác nhau hoặc thuộc hai nhóm chịu trách nhiệm khác nhau.
- Thành phần chung sẽ cần nhiều tham số, cờ hoặc callback để phân biệt hành vi.
- Việc hợp nhất tạo phụ thuộc giữa các module vốn nên thay đổi độc lập.
- Abstraction khiến người đọc khó hiểu luồng nghiệp vụ hơn so với mã hiện tại.

Mục tiêu là giảm sự lặp lại của cùng một quy tắc và giữ ranh giới có ý nghĩa. Số dòng giảm hoặc tỷ lệ duplication thấp hơn chỉ là kết quả phụ; chúng không tự chứng minh thiết kế tốt hơn.

## 8. Ví dụ thực tế: hai API tính phí giao hàng

Giả sử hai API cùng tính phí giao hàng theo tổng giá trị đơn hàng và khu vực giao. Ban đầu, cả hai API tự cài đặt điều kiện miễn phí vận chuyển. Khi ngưỡng miễn phí thay đổi, một API được cập nhật còn API kia vẫn dùng ngưỡng cũ.

Đây là duplication ở mức quy tắc nghiệp vụ. Công cụ có thể phát hiện các token hoặc khối mã tương tự, nhưng reviewer cần xác minh hai API có cùng chính sách, cùng loại đơn hàng và cùng cách xử lý ngoại lệ hay không.

Nếu chúng thực sự áp dụng một chính sách, nhóm có thể đặt quy tắc vào thành phần riêng:

```java
public final class ShippingFeePolicy {
    private final Money freeShippingThreshold;

    public ShippingFeePolicy(Money freeShippingThreshold) {
        this.freeShippingThreshold = freeShippingThreshold;
    }

    public boolean isFreeShipping(Order order) {
        return order.subtotal().isAtLeast(freeShippingThreshold)
            && order.address().isServiceable();
    }
}
```

Hai API có thể sử dụng policy này để quyết định điều kiện miễn phí vận chuyển. Ví dụ chỉ minh họa cấu trúc; kiểu `Money`, `Order` và quy tắc khu vực cần được định nghĩa theo miền nghiệp vụ của ứng dụng.

Trước khi hợp nhất, cần kiểm tra xem hai API có khác nhau về loại đơn hàng, khu vực, mã giảm giá, loại khách hàng hoặc thời điểm áp dụng chính sách không. Nếu có khác biệt thật, policy dùng chung cần biểu diễn các quy tắc đó rõ ràng, hoặc phần logic nên tiếp tục tách biệt.

Sau refactor, nhóm nên:

1. Viết test cho đơn dưới ngưỡng, đúng ngưỡng và trên ngưỡng.
2. Kiểm tra địa chỉ không hỗ trợ và các ngoại lệ nghiệp vụ.
3. Xác minh cả hai API dùng đúng policy và không còn bản sao cũ.
4. Chạy test hồi quy và kiểm tra coverage của nhánh mới.
5. Đọc lại duplication và complexity để xem phần trùng thực sự giảm và thành phần chung vẫn dễ hiểu.
6. Review các thay đổi hợp đồng API, dữ liệu và tác động đến các luồng sử dụng.

Nếu chỉ số duplication giảm nhưng policy mới có nhiều nhánh và tham số khó hiểu, nhóm cần đánh giá lại chất lượng abstraction thay vì xem refactor là thành công chỉ vì con số.

## 9. Theo dõi duplication trong commit, PR và CI

Để kiểm soát duplication liên tục, nhóm có thể áp dụng quy trình sau:

1. **Tại commit:** chạy kiểm tra nhanh nếu công cụ hỗ trợ, giúp người viết nhận ra đoạn mã mới có cấu trúc lặp.
2. **Trong PR:** xem các khối trùng mới, so sánh vị trí, hiểu quy tắc nghiệp vụ và quyết định có cần refactor không.
3. **Trong CI:** chạy cùng phiên bản scanner và quality profile đã thống nhất; lưu kết quả gắn với commit SHA.
4. **Tại quality gate:** đặt điều kiện cho duplication trên mã mới hoặc giới hạn mức tăng theo chính sách của dự án.
5. **Sau khi hợp nhất:** theo dõi xu hướng theo module và xem các thay đổi cấu hình trước khi kết luận tỷ lệ đang tăng hay giảm.

Tập trung vào mã mới giúp nhóm ngăn duplication tăng thêm mà không phải xử lý toàn bộ nợ kỹ thuật cũ trong một lần. Tuy nhiên, nếu thay đổi mới chạm vào quy tắc cũ có rủi ro cao, nhóm nên xem xét các bản sao liên quan để tránh tiếp tục duy trì nhiều nguồn sự thật.

### Đọc kết quả trong ngữ cảnh

| Kết quả quan sát | Cách diễn giải | Việc nên làm tiếp |
|---|---|---|
| Duplication tăng trên mã mới | PR có thể tạo thêm các khối giống nhau | Xem vị trí, loại clone và ý nghĩa nghiệp vụ |
| Duplication giảm sau refactor | Có thể đã loại bỏ bản sao hoặc thay đổi phạm vi đo | Kiểm tra hành vi, test và cấu hình loại trừ |
| Nhiều token giống nhau ở module khác nhau | Có thể là mẫu cú pháp phổ biến hoặc cùng quy tắc bị sao chép | Xác minh chủ sở hữu và lý do thay đổi |
| Không có cảnh báo duplication nhưng cùng quy tắc xuất hiện ở nhiều nơi | Công cụ có thể không nhận ra tương đồng về hành vi | Review nghiệp vụ và kiểm tra thủ công |
| Tỷ lệ toàn dự án thấp nhưng một module nhạy cảm có nhiều clone | Chỉ số tổng thể che khuất rủi ro cục bộ | Xem theo module và ưu tiên theo tác động |

Quality gate nên hỗ trợ thói quen cải thiện, không thay thế review. Ngưỡng cụ thể cần được chọn theo baseline, loại dự án, đặc điểm ngôn ngữ và năng lực kiểm thử. Khi thay đổi rule, ngưỡng hoặc chính sách loại trừ, hãy ghi nhận để kết quả giữa các lần chạy có thể so sánh đúng.

## 10. Checklist review một cảnh báo duplication

- [ ] Xác định công cụ đang so sánh dòng, token hay một dạng cấu trúc khác.
- [ ] Kiểm tra rule, ngưỡng tối thiểu và chính sách loại trừ đang áp dụng.
- [ ] Đọc toàn bộ các khối được báo cáo trong ngữ cảnh file và module.
- [ ] Phân biệt phần giống cú pháp với quy tắc nghiệp vụ thực sự giống nhau.
- [ ] Xác minh đầu vào, điều kiện, đầu ra và các trường hợp ngoại lệ.
- [ ] Xác định các đoạn mã có cùng lý do thay đổi và có thể dùng chung hợp lý không.
- [ ] Cân nhắc tác động của abstraction đến phụ thuộc, độ phức tạp và khả năng đọc hiểu.
- [ ] Bổ sung hoặc cập nhật test để bảo vệ hành vi trước khi refactor.
- [ ] Kiểm tra duplication, coverage, complexity và quality gate sau thay đổi.
- [ ] Ghi lại lý do giữ nguyên, refactor hoặc chấp nhận ngoại lệ nếu cần.

Phân biệt dòng giống nhau, token giống nhau và ý nghĩa nghiệp vụ giống nhau giúp nhóm hiểu đúng điều mà công cụ đang cảnh báo. Dòng và token là bằng chứng về sự tương đồng hình thức; ý nghĩa nghiệp vụ cần được xác minh bằng ngữ cảnh, hành vi và lý do thay đổi. Khi kết hợp cả ba góc nhìn với kiểm thử và review, nhóm có thể giảm sự lặp lại gây rủi ro mà vẫn giữ được ranh giới module rõ ràng và khả năng bảo trì lâu dài.
