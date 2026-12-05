# Xác suất trùng và giới hạn ý nghĩa duy nhất

UUID là định danh 128 bit được thiết kế để tạo ra các giá trị có khả năng duy nhất rất cao trong nhiều hệ thống và nhiều máy độc lập. Tuy nhiên, “xác suất trùng cực thấp” không đồng nghĩa với “không thể trùng”. Với UUID phiên bản 4 (v4), xác suất va chạm có thể ước lượng bằng bài toán birthday paradox trên không gian 122 bit ngẫu nhiên.

Khi dùng UUID làm khóa chính, vẫn cần ràng buộc `PRIMARY KEY` hoặc `UNIQUE` ở nơi lưu trữ. UUID giúp giảm nhu cầu cấp phát ID tập trung; unique constraint mới là cơ chế cuối cùng ngăn hai bản ghi có cùng khóa được chấp nhận. UUID cũng không tự bảo đảm duy nhất theo nghiệp vụ, không thay thế idempotency key và không nên được coi là bằng chứng xác thực quyền truy cập.

Bài thuộc chương **UUID** của module `JAVA_VERSION_JAVA5`. Module hệ thống hóa các nền tảng Java 5 còn thiết thực trong Java hiện đại; nội dung tập trung vào mô hình xác suất của UUID v4, giới hạn của tính duy nhất và cách bảo vệ tính toàn vẹn dữ liệu trong hệ thống phân tán.

## 1. UUID là định danh 128 bit

UUID (Universally Unique Identifier) là giá trị định danh có độ dài 128 bit. Java biểu diễn UUID bằng lớp `java.util.UUID`, với hai phần `mostSignificantBits` và `leastSignificantBits`.

Biểu diễn dạng chuỗi thường có 36 ký tự, gồm 32 chữ số hexadecimal và 4 dấu gạch nối:

```text
xxxxxxxx-xxxx-Mxxx-Nxxx-xxxxxxxxxxxx
```

Trong đó một số bit được dành cho version và variant. Những bit này cho biết cấu trúc và cách tạo UUID; không phải toàn bộ 128 bit đều là dữ liệu ngẫu nhiên.

## 2. UUID v4 và số bit ngẫu nhiên

`UUID.randomUUID()` trong Java tạo UUID phiên bản 4. UUID v4 dùng:

- 4 bit để chỉ version 4.
- 2 bit cho variant theo định dạng RFC.
- 122 bit còn lại cho dữ liệu ngẫu nhiên.

Do đó, số giá trị UUID v4 có thể có là:

\[
N=2^{122}\approx 5.3169\times 10^{36}
\]

Java API mô tả `randomUUID()` tạo UUID v4 bằng bộ sinh số giả ngẫu nhiên có tính bảo mật mật mã. Mô hình xác suất bên dưới giả định các giá trị sinh ra độc lập và phân bố đều trên không gian 122 bit. Chất lượng của nguồn ngẫu nhiên là một phần quan trọng của giả định này.

## 3. Vì sao xác suất trùng tăng theo số lượng?

Khi tạo một UUID mới, xác suất nó trùng với một UUID đã có tăng theo số lượng UUID đã tạo trước đó. Đây là cùng cấu trúc với bài toán birthday paradox: chỉ cần một cặp trùng bất kỳ, không cần mọi giá trị cùng trùng.

Nếu không gian có `N` giá trị và tạo `n` UUID độc lập, xác suất không có va chạm là:

\[
P(\text{không trùng})=
\prod_{k=0}^{n-1}\left(1-\frac{k}{N}\right)
\]

Vì vậy:

\[
P(\text{ít nhất một va chạm})=
1-\prod_{k=0}^{n-1}\left(1-\frac{k}{N}\right)
\]

Với `n` nhỏ hơn rất nhiều so với `N`, có thể dùng xấp xỉ birthday bound:

\[
P(\text{va chạm})\approx
1-\exp\left(-\frac{n(n-1)}{2N}\right)
\]

Khi xác suất còn rất nhỏ, tiếp tục xấp xỉ:

\[
P(\text{va chạm})\approx\frac{n(n-1)}{2N}
\]

Với UUID v4, thay `N` bằng `2^122`.

## 4. Ý nghĩa của birthday paradox

Xác suất va chạm không tăng tuyến tính theo số UUID đã tạo. Thành phần chính của công thức là `n²`, nên khi số lượng tăng gấp đôi, xác suất nhỏ trong vùng xấp xỉ tăng gần bốn lần.

Ví dụ, nếu một hệ thống tạo số lượng UUID tăng từ một tỷ lên hai tỷ, xác suất va chạm không chỉ tăng gấp đôi. Theo birthday approximation, nó tăng gần bốn lần vì số cặp có thể va chạm tăng gần bốn lần.

Điều này không có nghĩa UUID v4 dễ trùng khi dùng thông thường. Không gian 122 bit rất lớn; ngay cả số lượng định danh khổng lồ cũng có xác suất va chạm rất nhỏ trong mô hình ngẫu nhiên lý tưởng.

## 5. Một số mốc xác suất tham khảo

Với `N = 2^122`, xác suất gần đúng như sau:

| Số UUID v4 được tạo (`n`) | Xác suất có ít nhất một va chạm, xấp xỉ |
| ---: | ---: |
| \(10^6\) | \(9.4\times10^{-26}\) |
| \(10^9\) | \(9.4\times10^{-20}\) |
| \(10^{12}\) | \(9.4\times10^{-14}\) |
| \(10^{15}\) | \(9.4\times10^{-8}\) |
| \(10^{18}\) | khoảng 8.98% |

Các con số này là xác suất của mô hình lý tưởng, không phải thống kê bảo đảm cho mọi triển khai. Chúng giả định nguồn ngẫu nhiên đủ chất lượng, các lần sinh độc lập và cùng sử dụng không gian UUID v4.

## 6. Mốc khoảng 50% không phải ngưỡng an toàn

Xác suất có ít nhất một va chạm đạt khoảng 50% khi:

\[
n\approx\sqrt{2N\ln 2}
\]

Với UUID v4:

\[
n\approx 2.7\times10^{18}
\]

Đây là mốc để hiểu quy luật birthday paradox, không phải số lượng nên chờ đến mới bắt đầu kiểm tra trùng. Xác suất tăng dần từ rất nhỏ; không có một ngưỡng mà trước đó “chắc chắn không trùng” và sau đó “chắc chắn trùng”.

Một hệ thống cần tính toàn vẹn dữ liệu phải bảo vệ uniqueness ngay từ đầu, bất kể xác suất lý thuyết nhỏ đến đâu.

## 7. Số cặp va chạm kỳ vọng khác với xác suất có va chạm

Đại lượng:

\[
\lambda=\frac{n(n-1)}{2N}
\]

là số cặp va chạm kỳ vọng trong mô hình. Khi `lambda` rất nhỏ, nó gần bằng xác suất có ít nhất một va chạm. Khi `lambda` không còn nhỏ, không thể đọc trực tiếp nó như phần trăm xác suất.

Ví dụ ở quy mô \(10^{18}\), `lambda` xấp xỉ 0.094. Xác suất ít nhất một va chạm là:

\[
1-e^{-0.094}\approx 0.0898
\]

tức khoảng 8.98%, không phải 9.4%. Cần phân biệt số cặp kỳ vọng với xác suất xuất hiện ít nhất một cặp.

## 8. Tính xác suất gần đúng bằng Java

Có thể viết hàm minh họa birthday approximation cho số lượng UUID v4:

```java
static double approximateV4CollisionProbability(long count) {
    if (count < 0) {
        throw new IllegalArgumentException("count must not be negative");
    }

    double n = count;
    double space = Math.scalb(1.0, 122); // 2^122
    double lambda = n * (n - 1.0) / (2.0 * space);

    return -Math.expm1(-lambda);
}
```

`Math.scalb(1.0, 122)` tạo giá trị double tương ứng với `2^122`. `Math.expm1(x)` tính `e^x-1` với độ chính xác tốt hơn cách viết trực tiếp `Math.exp(x) - 1` khi `x` gần zero.

Đây là hàm ước lượng phục vụ phân tích quy mô, không phải bộ kiểm tra UUID trùng và cũng không phải phép tính xác suất chính xác tuyệt đối. `long` giới hạn số lượng đếm đầu vào; nếu mô hình cần quy mô lớn hơn hoặc số học chính xác hơn, cần biểu diễn số lượng và phép tính phù hợp.

## 9. Giả định độc lập và phân bố đều rất quan trọng

Birthday bound chỉ hữu ích khi các lần sinh UUID gần với các lần lấy mẫu độc lập từ một không gian có phân bố đều. Nếu nguồn ngẫu nhiên yếu hoặc trạng thái sinh số bị lặp, mô hình không còn đúng.

Các rủi ro triển khai có thể làm xác suất trùng thực tế cao hơn nhiều:

- Dùng bộ sinh giả ngẫu nhiên với seed cố định hoặc seed lặp.
- Khởi tạo generator không đúng cách trong môi trường nhiều tiến trình.
- Sao chép trạng thái máy ảo hoặc snapshot tiến trình rồi tiếp tục sinh từ cùng trạng thái.
- Tự tạo UUID bằng cách ghép timestamp, counter hoặc dữ liệu ít entropy nhưng không kiểm soát đồng bộ.
- Dùng lại một UUID đã lưu do logic retry hoặc sao chép bản ghi.

Với Java, dùng `UUID.randomUUID()` thay vì tự chế bộ sinh UUID v4. Không tự giả định rằng hai máy khác nhau chắc chắn có trạng thái ngẫu nhiên độc lập nếu ứng dụng tự quản lý generator hoặc môi trường triển khai có snapshot/clone.

## 10. Va chạm xác suất và lỗi trùng do ứng dụng là hai vấn đề khác nhau

Một cặp UUID v4 trùng do lấy cùng giá trị trong không gian 122 bit là va chạm xác suất. Nhưng nhiều hệ thống gặp ID trùng do lỗi luồng xử lý, chẳng hạn:

- Một UUID được tạo một lần rồi vô tình gán cho hai bản ghi.
- Request retry gửi lại cùng payload nhưng code tạo bản ghi mới không có idempotency.
- Bản sao dữ liệu giữ nguyên ID của bản ghi nguồn.
- Test hoặc môi trường staging dùng seed cố định.
- Dữ liệu được import mà không kiểm tra khóa đã tồn tại.

Những trường hợp này không được mô tả bởi birthday probability của UUID v4. Chúng là lỗi về vòng đời định danh, đồng bộ, sao chép hoặc nghiệp vụ và cần biện pháp riêng.

## 11. UUID không phải chứng minh duy nhất ở tầng cơ sở dữ liệu

Một ứng dụng có thể sinh UUID với xác suất trùng cực thấp nhưng vẫn phải đặt ràng buộc duy nhất ở nơi ghi dữ liệu:

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    customer_id UUID NOT NULL
);
```

Kiểu `UUID` trong ví dụ là kiểu dữ liệu được một số hệ quản trị hỗ trợ; hệ quản trị khác có thể lưu 128 bit dưới dạng nhị phân hoặc biểu diễn tương đương. Điểm quan trọng là cột ID có `PRIMARY KEY` hoặc `UNIQUE`.

Ràng buộc này bảo vệ dữ liệu kể cả khi:

- Hai request đồng thời cố ghi cùng một ID.
- Hai máy vô tình sinh cùng UUID.
- Dữ liệu được import có khóa trùng.
- Một bug tái sử dụng ID đã tồn tại.

Unique constraint là chốt thực thi uniqueness tại nơi lưu trữ; xác suất thấp chỉ giúp xung đột hiếm xảy ra.

## 12. Không dùng mô hình check-then-insert

Một cách làm không an toàn là kiểm tra ID chưa tồn tại rồi mới insert:

```java
if (!repository.exists(id)) {
    repository.insert(id, order);
}
```

Hai transaction có thể cùng kiểm tra và cùng nhận kết quả “chưa tồn tại” trước khi transaction nào insert. Đây là race condition. Kiểm tra trước không thay thế ràng buộc duy nhất ở database.

Hãy thực hiện insert dưới `PRIMARY KEY`/`UNIQUE` constraint. Nếu database từ chối vì đúng constraint của ID được sinh, ứng dụng có thể sinh UUID mới và thử lại theo chính sách có giới hạn. Không retry mù mọi lỗi ghi dữ liệu; lỗi kết nối, lỗi validation hoặc vi phạm constraint nghiệp vụ cần được xử lý riêng.

## 13. Xử lý xung đột khóa khi insert

Luồng xử lý tổng quát:

1. Sinh UUID mới bằng `UUID.randomUUID()`.
2. Gửi lệnh insert vào database có unique constraint.
3. Nếu insert thành công, sử dụng ID đó.
4. Nếu database báo trùng đúng khóa ID được sinh, tạo UUID mới và retry với số lần giới hạn.
5. Nếu lỗi thuộc constraint khác hoặc lỗi không xác định, chuyển lỗi theo chính sách ứng dụng thay vì coi đó là va chạm UUID.

Trong hệ thống thông thường, retry do va chạm UUID v4 gần như không xảy ra. Cơ chế này chủ yếu bảo vệ tính toàn vẹn và giúp hệ thống có hành vi xác định nếu xung đột thực sự xuất hiện.

## 14. UUID duy nhất không đồng nghĩa dữ liệu nghiệp vụ duy nhất

UUID xác định một bản ghi, không tự bảo đảm hai bản ghi không đại diện cho cùng một thực thể nghiệp vụ.

Ví dụ:

- Hai tài khoản có UUID khác nhau nhưng cùng email.
- Hai đơn hàng có UUID khác nhau nhưng cùng mã đơn hàng bên ngoài.
- Hai lần nhập dữ liệu tạo hai bản ghi khách hàng cho cùng một người.
- Hai giao dịch có ID khác nhau nhưng cùng yêu cầu thanh toán được gửi lại.

Nếu email, mã đơn hoặc mã đối tác cần duy nhất, hãy tạo unique constraint theo khóa nghiệp vụ tương ứng, có thể là khóa đơn hoặc khóa kết hợp theo tenant/phạm vi.

Không dùng xác suất va chạm UUID để thay thế quy tắc chống trùng dữ liệu nghiệp vụ.

## 15. UUID và idempotency key giải quyết hai vấn đề khác nhau

UUID mới thường dùng để định danh một bản ghi hoặc một lần tạo tài nguyên. Idempotency key dùng để nhận diện cùng một yêu cầu logic khi client gửi lại do timeout hoặc mất phản hồi.

Ví dụ một client gửi yêu cầu tạo thanh toán:

- Lần gửi đầu đã được server xử lý nhưng response bị mất.
- Client gửi lại cùng yêu cầu.
- Nếu server tạo UUID mới và coi đó là yêu cầu mới, có thể tạo thanh toán lần hai.
- Nếu client gửi lại cùng idempotency key trong phạm vi được quy định, server có thể trả lại kết quả đã xử lý thay vì thực hiện lần nữa.

Idempotency key cần được lưu và ràng buộc duy nhất theo phạm vi phù hợp, ví dụ tenant + operation + key. Không tạo idempotency key mới cho mỗi lần retry cùng một yêu cầu logic.

## 16. UUID không phải bí mật xác thực

UUID v4 có lượng bit ngẫu nhiên lớn và Java tạo nó bằng bộ sinh giả ngẫu nhiên có tính bảo mật mật mã. Tuy nhiên, UUID vẫn là một định danh, không tự tạo ra cơ chế phân quyền.

Không nên:

- Coi việc URL chứa UUID khó đoán là thay thế authorization.
- Cho phép đọc hoặc sửa bản ghi chỉ vì người gọi biết UUID.
- Dùng UUID làm mật khẩu hoặc token truy cập lâu dài mà không có thiết kế bảo mật riêng.
- Công khai UUID rồi giả định tài nguyên được bảo vệ.

Mỗi request vẫn phải kiểm tra danh tính, quyền truy cập và phạm vi tenant. Nếu cần bearer token hoặc secret, hãy dùng cơ chế sinh và quản lý secret chuyên dụng với vòng đời, thu hồi và kiểm soát phù hợp.

## 17. UUID v4 và các loại UUID khác

UUID có nhiều version với cách hình thành và đặc tính khác nhau. Công thức xác suất 122 bit ở bài này áp dụng cho UUID v4 trong mô hình ngẫu nhiên độc lập, không được áp dụng máy móc cho mọi UUID.

Ví dụ, UUID dựa trên thời gian hoặc UUID có thứ tự thời gian có cấu trúc bit khác và mức ngẫu nhiên phụ thuộc vào timestamp, counter hoặc phần random theo từng version. Khi chọn version khác, phải đọc đúng đặc tả của version và mô hình va chạm tương ứng.

Trong Java, `UUID.randomUUID()` tạo v4. Nếu hệ thống dùng UUID được tạo từ thư viện hoặc dịch vụ khác, cần xác định version, cách tạo và chất lượng nguồn entropy trước khi dùng phép ước lượng trong bài này.

## 18. Lưu trữ và index không làm thay đổi xác suất toán học

Lưu UUID dưới dạng chuỗi hexadecimal hay 16 byte không làm thay đổi giá trị 128 bit nếu chuyển đổi đúng. Tuy nhiên, cách lưu trữ ảnh hưởng dung lượng, hiệu năng index và khả năng tương tác giữa các hệ thống.

Một số cân nhắc:

- Dùng kiểu UUID native khi database hỗ trợ và driver ánh xạ đúng.
- Nếu lưu nhị phân, thống nhất thứ tự byte giữa Java, database và dịch vụ khác.
- Nếu lưu dạng chuỗi, thống nhất dạng chuẩn có dấu gạch nối và cách chuẩn hóa chữ hoa/thường.
- Tạo unique index trên đúng cột định danh.
- Không cắt UUID còn vài ký tự để làm khóa duy nhất; phần bị cắt làm giảm không gian định danh.

Các quyết định lưu trữ không tăng số bit ngẫu nhiên của UUID. Nếu biến đổi hoặc rút ngắn giá trị, phải đánh giá lại khả năng va chạm trên không gian mới.

## 19. Kiểm thử uniqueness như thế nào?

Không thể kiểm chứng xác suất va chạm cực thấp bằng một test tạo vài nghìn hoặc vài triệu UUID rồi kết luận “không thể trùng”. Test thực tế chỉ có thể phát hiện một số lỗi triển khai hoặc lỗi logic trong phạm vi đã chạy.

Nên kiểm thử:

1. `UUID.randomUUID()` trả version 4 và variant đúng theo API.
2. Parser và serializer giữ nguyên giá trị UUID.
3. Database từ chối insert hai bản ghi có cùng primary key.
4. Xử lý retry chỉ kích hoạt khi đúng constraint ID bị vi phạm.
5. Import và replication không ghi đè hoặc nhân bản khóa ngoài ý muốn.
6. Cùng idempotency key trong cùng phạm vi không tạo hiệu ứng nghiệp vụ lặp.
7. Unique constraint nghiệp vụ như email hoặc mã đơn hoạt động độc lập với UUID.

Nếu cần kiểm tra bộ sinh tùy chỉnh, dùng phân tích thống kê và kiểm thử chuyên biệt cho nguồn ngẫu nhiên. Không dùng test uniqueness đơn giản để chứng minh entropy hoặc tính an toàn mật mã.

## 20. Ví dụ tạo và kiểm tra UUID trong Java

```java
import java.util.UUID;

public class UuidExample {
    public static void main(String[] args) {
        UUID id = UUID.randomUUID();

        System.out.println(id);
        System.out.println(id.version()); // 4
        System.out.println(id.variant()); // 2 với RFC variant

        UUID parsed = UUID.fromString(id.toString());
        System.out.println(id.equals(parsed)); // true
    }
}
```

Ví dụ này minh họa tạo UUID v4 và chuyển đổi qua dạng chuỗi. `equals()` kiểm tra hai UUID có cùng giá trị bit hay không; nó không hỏi database hoặc kiểm tra UUID đó đã được sử dụng ở nơi khác chưa.

## 21. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nói UUID không thể trùng | Bỏ qua khả năng va chạm và lỗi triển khai | Mô tả đúng là xác suất rất thấp theo giả định |
| Dùng 128 bit làm số bit random của v4 | Tính xác suất quá lạc quan | Dùng 122 bit ngẫu nhiên |
| Dùng birthday formula cho mọi UUID version | Sai mô hình xác suất | Xác định version và cấu trúc bit |
| Tự tạo UUID bằng timestamp/counter thiếu đồng bộ | Có thể tái sử dụng giá trị | Dùng generator chuẩn hoặc thiết kế uniqueness có chứng minh |
| Dùng check-then-insert | Race condition giữa các transaction | Đặt unique constraint và insert trực tiếp |
| Bỏ qua unique constraint vì xác suất thấp | Một lỗi hiếm có thể làm hỏng dữ liệu | Luôn bảo vệ khóa ở database |
| Retry mọi lỗi database bằng UUID mới | Che giấu lỗi thật hoặc tạo bản ghi trùng nghiệp vụ | Chỉ retry đúng xung đột khóa được sinh |
| Sinh UUID mới cho mỗi lần retry thanh toán | Một yêu cầu có thể tạo nhiều hiệu ứng | Dùng idempotency key ổn định |
| Dùng UUID thay unique key nghiệp vụ | Dữ liệu trùng thực thể vẫn được tạo | Thêm unique constraint theo nghiệp vụ |
| Coi UUID là quyền truy cập | ID lộ ra có thể dẫn đến truy cập trái phép | Kiểm tra authentication và authorization |
| Cắt UUID để rút ngắn khóa | Giảm không gian định danh và tăng xác suất trùng | Giữ đủ giá trị UUID hoặc phân tích lại không gian mới |

## 22. Bài thực hành

### Bài 1: Số bit ngẫu nhiên

**Câu hỏi:** UUID v4 có 128 bit nhưng chỉ có 122 bit ngẫu nhiên. Vì sao?

**Đáp án:** 4 bit xác định version và 2 bit xác định variant; 122 bit còn lại dùng cho dữ liệu ngẫu nhiên.

### Bài 2: Birthday bound

**Câu hỏi:** Vì sao xác suất va chạm tăng gần theo bình phương số UUID trong vùng xác suất nhỏ?

**Đáp án:** Số cặp có thể va chạm là `n(n-1)/2`. Mỗi cặp có xác suất bằng `1/N` trong mô hình đồng đều, nên xác suất xấp xỉ `n(n-1)/(2N)`.

### Bài 3: Expected pairs và probability

**Câu hỏi:** Nếu số cặp va chạm kỳ vọng là 0.1, xác suất có ít nhất một va chạm có đúng bằng 10% không?

**Đáp án:** Không chính xác. Xấp xỉ Poisson cho xác suất là `1 - exp(-0.1)`, khoảng 9.52%.

### Bài 4: Database uniqueness

**Câu hỏi:** Vì sao `exists(id)` rồi `insert(id)` không bảo đảm duy nhất?

**Đáp án:** Hai transaction có thể cùng kiểm tra trước khi transaction nào insert. Unique constraint ở database mới xử lý nguyên tử xung đột.

### Bài 5: UUID và idempotency

**Câu hỏi:** Vì sao retry cùng yêu cầu thanh toán không nên tạo idempotency key mới?

**Đáp án:** Server cần nhận diện các lần gửi lại là cùng một yêu cầu logic để tránh tạo hiệu ứng thanh toán lặp.

### Bài 6: Giới hạn ý nghĩa duy nhất

**Câu hỏi:** Hai khách hàng có UUID khác nhau nhưng cùng email có vi phạm uniqueness không?

**Đáp án:** Không vi phạm uniqueness của UUID, nhưng có thể vi phạm quy tắc duy nhất của email. Cần unique constraint nghiệp vụ riêng.

## 23. Quy tắc áp dụng trong Java hiện đại

1. Dùng `UUID.randomUUID()` khi cần định danh ngẫu nhiên phân tán và chấp nhận xác suất va chạm cực thấp.
2. Với UUID v4, tính xác suất trên không gian 122 bit, không phải 128 bit.
3. Dùng birthday bound để ước lượng xác suất có ít nhất một cặp trùng; phân biệt nó với số cặp va chạm kỳ vọng.
4. Nêu rõ giả định độc lập và phân bố đều; lỗi nguồn ngẫu nhiên hoặc sao chép trạng thái có thể làm mô hình mất hiệu lực.
5. Luôn đặt `PRIMARY KEY` hoặc `UNIQUE` constraint ở nơi lưu trữ.
6. Không dùng check-then-insert thay cho ràng buộc duy nhất.
7. Chỉ retry khi xác định đúng xung đột khóa ID được sinh và giới hạn số lần thử.
8. Dùng unique key nghiệp vụ riêng cho email, mã đơn, mã đối tác hoặc thực thể cần chống trùng.
9. Dùng idempotency key ổn định để chống thực hiện lặp khi request được gửi lại.
10. Không coi UUID là secret hoặc cơ chế authorization.
11. Xác định đúng UUID version trước khi áp dụng mô hình xác suất.
12. Giữ đủ 128 bit khi lưu trữ và kiểm tra tính nhất quán khi chuyển đổi giữa các hệ thống.

UUID giúp tạo định danh phân tán với xác suất va chạm rất thấp, nhưng không tạo ra một chứng minh duy nhất tuyệt đối. Thiết kế vững chắc kết hợp generator phù hợp, mô hình xác suất đúng, ràng buộc duy nhất ở database và quy tắc idempotency/nghiệp vụ riêng.

## Tài liệu tham khảo

- [UUID — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/UUID.html)
- [RFC 9562: Universally Unique IDentifiers (UUIDs)](https://www.rfc-editor.org/rfc/rfc9562)
