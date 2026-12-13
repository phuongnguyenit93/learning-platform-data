# Đối chiếu cải thiện chỉ số với khả năng hiểu và hành vi thực tế

Giảm complexity là một mục tiêu thường gặp khi cải thiện chất lượng mã, nhưng chỉ số thấp hơn không tự chứng minh mã dễ hiểu hơn hoặc hành vi tốt hơn. Một hàm có thể đạt ngưỡng complexity sau khi được chia thành nhiều hàm nhỏ, trong khi luồng xử lý trở nên khó theo dõi vì phải nhảy qua nhiều lớp gọi. Một nhánh có thể được loại bỏ để giảm điểm số nhưng vô tình làm mất quy tắc nghiệp vụ. Ngược lại, một lần refactor có thể làm chỉ số của một hàm tăng nhẹ nhưng giúp tên gọi, ranh giới trách nhiệm và luồng dữ liệu rõ ràng hơn.

Vì vậy, cần đánh giá cải thiện complexity bằng cả số đo và bằng chứng từ mã, test, review và hành vi của hệ thống. Chỉ số giúp tìm nơi cần xem xét; khả năng hiểu và tính đúng đắn mới quyết định refactor có thực sự có ích hay không.

## Complexity đo điều gì và không đo điều gì?

Các công cụ có thể cung cấp nhiều loại complexity. Hai loại thường gặp là:

- **Cyclomatic complexity:** ước lượng số đường đi độc lập trong luồng điều khiển của một hàm hoặc phương thức. Các điểm rẽ nhánh như `if`, `case`, vòng lặp và toán tử điều kiện thường làm chỉ số tăng. Cách đếm chi tiết tùy ngôn ngữ và công cụ.
- **Cognitive complexity:** ước lượng mức nỗ lực người đọc cần để hiểu luồng điều khiển. Các cấu trúc lồng nhau, nhánh rẽ và luồng điều khiển gián đoạn có thể làm điểm tăng. Quy tắc tính cụ thể phụ thuộc công cụ.

Cyclomatic complexity thường hữu ích để suy nghĩ về số đường đi cần kiểm thử. Cognitive complexity hướng đến trải nghiệm đọc mã, nhưng vẫn chỉ là mô hình gần đúng. Hai công cụ hoặc phiên bản khác nhau có thể tính điểm khác nhau; không nên so sánh trực tiếp nếu chưa xác nhận định nghĩa.

Complexity không trực tiếp đo:

- Mã có diễn đạt đúng yêu cầu nghiệp vụ hay không.
- Tên hàm, biến và kiểu dữ liệu có giúp người đọc hiểu ý định hay không.
- Các module có phụ thuộc lẫn nhau quá nhiều hay không.
- Một hàm có tác dụng phụ, truy cập dữ liệu hoặc hành vi đồng thời khó dự đoán hay không.
- Test có kiểm tra đúng kết quả và trường hợp biên hay không.
- Người bảo trì có thể lần theo luồng xử lý mà không cần hiểu quá nhiều thành phần khác hay không.

Một hàm ngắn vẫn có thể khó hiểu nếu chứa nhiều trạng thái ngầm, tên gọi mơ hồ hoặc gọi nhiều dịch vụ có tác dụng phụ. Một hàm dài hơn có thể dễ đọc nếu thực hiện một quy trình tuyến tính, dùng tên rõ và có cấu trúc nhất quán. Vì vậy, không nên xem complexity như một điểm chất lượng tổng hợp.

## Đánh giá cải thiện ở nhiều lớp

Khi review một thay đổi nhằm giảm complexity, hãy xem đồng thời bốn lớp:

| Lớp đánh giá | Câu hỏi cần trả lời | Bằng chứng phù hợp |
|---|---|---|
| **Chỉ số** | Metric nào thay đổi, ở hàm/module nào và theo cùng cách đo không? | Báo cáo scanner trước/sau, cùng commit cơ sở, cùng phiên bản rule và phạm vi. |
| **Khả năng hiểu** | Người đọc có hiểu ý định, trách nhiệm và luồng xử lý nhanh hơn không? | Tên hàm/biến, cấu trúc nhánh, mức lồng nhau, ranh giới module và review độc lập. |
| **Hành vi** | Kết quả, lỗi, thứ tự tác dụng phụ và các hợp đồng có được giữ đúng không? | Test hồi quy, test biên, kiểm thử tích hợp và xác minh yêu cầu. |
| **Khả năng bảo trì** | Thay đổi tiếp theo có dễ thực hiện và ít rủi ro hơn không? | Cohesion, coupling, số nơi cần sửa, độ ổn định của API và kinh nghiệm review. |

Một cải thiện đáng tin cậy thường có bằng chứng ở nhiều lớp. Ví dụ, complexity giảm, nhánh lồng nhau ít hơn, tên hàm mô tả đúng chính sách, test vẫn xác nhận các trường hợp cũ và reviewer hiểu được luồng xử lý mà không phải lần theo nhiều lớp không cần thiết.

## Dấu hiệu mã thực sự dễ hiểu hơn

Không có một công thức duy nhất cho khả năng hiểu, nhưng có thể quan sát các dấu hiệu sau:

- **Ý định rõ:** tên hàm, biến, kiểu và điều kiện mô tả lý do nghiệp vụ thay vì chỉ mô tả thao tác kỹ thuật.
- **Trách nhiệm tập trung:** một hàm hoặc module có mục đích rõ; các bước được nhóm theo một khái niệm có ý nghĩa.
- **Luồng điều khiển dễ theo dõi:** ít nhánh lồng nhau không cần thiết; đường đi chính và các trường hợp ngoại lệ được phân biệt rõ.
- **Trạng thái có thể quan sát:** dữ liệu đầu vào, đầu ra và tác dụng phụ không bị che giấu sau nhiều lớp gọi.
- **Phụ thuộc có chủ đích:** hàm không cần biết quá nhiều chi tiết của module khác; abstraction có hợp đồng rõ.
- **Không tạo gián đoạn đọc:** người đọc không phải nhảy qua nhiều hàm rất nhỏ chỉ để ghép lại một biểu thức đơn giản.
- **Test mô tả hành vi:** tên test và assertion giúp hiểu hợp đồng của chức năng mà không phải suy đoán từ triển khai.

Những dấu hiệu này cần được đánh giá trong bối cảnh. Tách một hàm dài thành các hàm theo từng bước nghiệp vụ thường giúp đọc dễ hơn. Chia một biểu thức đơn giản thành nhiều hàm một dòng với tên chung chung như `process`, `handle` hoặc `doWork` có thể làm mã dài đường dẫn hơn mà không tăng khả năng hiểu.

## Ví dụ: giảm lồng nhau nhưng giữ rõ quy tắc nghiệp vụ

Giả sử một hàm quyết định có thể hoàn tiền cho đơn hàng. Cách viết ban đầu có nhiều nhánh lồng nhau:

```java
// Pseudocode minh họa.
RefundResult refund(Order order, User user) {
    if (order != null) {
        if (user != null) {
            if (user.isOwnerOf(order)) {
                if (order.isPaid()) {
                    if (!order.isRefunded()) {
                        return paymentGateway.refund(order);
                    }
                }
            }
        }
    }
    return RefundResult.rejected();
}
```

Có thể làm rõ đường đi chính bằng guard clauses:

```java
// Pseudocode minh họa.
RefundResult refund(Order order, User user) {
    if (order == null || user == null) {
        return RefundResult.rejected();
    }
    if (!user.isOwnerOf(order)) {
        return RefundResult.rejected();
    }
    if (!order.isPaid() || order.isRefunded()) {
        return RefundResult.rejected();
    }

    return paymentGateway.refund(order);
}
```

Phiên bản sau có ít mức lồng nhau hơn và các điều kiện từ chối được đọc theo thứ tự. Nhưng chỉ số giảm không đủ để kết luận refactor đúng. Cần xác nhận thêm:

- Khi `order` hoặc `user` là null, kết quả vẫn như hợp đồng trước.
- Người không sở hữu đơn hàng không thể hoàn tiền.
- Đơn hàng chưa thanh toán hoặc đã hoàn tiền vẫn bị từ chối.
- Lệnh gọi cổng thanh toán chỉ xảy ra khi mọi điều kiện đều hợp lệ.
- Thứ tự kiểm tra và tác dụng phụ không thay đổi ngoài ý muốn.

Nếu quy tắc từ chối khác nhau theo nghiệp vụ, có thể cần kết quả hoặc mã lỗi riêng thay vì dùng chung `rejected()`. Mục tiêu là làm rõ hành vi và ý định, không chỉ rút ngắn mã.

## Khi tách hàm giúp ích và khi làm mã khó hiểu hơn

Tách hàm thường hữu ích khi phần được tách có một ý nghĩa có thể đặt tên, có thể được kiểm tra độc lập hoặc được dùng lại trong cùng một khái niệm. Ví dụ, `isEligibleForRefund(order, user)` có thể diễn đạt một quy tắc nghiệp vụ rõ ràng nếu điều kiện đó có ý nghĩa riêng và có hợp đồng ổn định.

Ngược lại, tách hàm có thể gây hại khi:

- Hàm mới chỉ bọc một biểu thức đơn giản và không thêm ý nghĩa.
- Tên hàm chung chung khiến người đọc phải mở nội dung mới biết nó làm gì.
- Luồng điều khiển bị phân tán qua nhiều lớp gọi không cần thiết.
- Dữ liệu phải truyền qua nhiều tham số chỉ để tránh một vài dòng mã.
- Trạng thái hoặc tác dụng phụ bị ẩn trong helper, khiến thứ tự thực thi khó đoán.
- Một quy tắc nghiệp vụ bị tách thành nhiều mảnh mà không có abstraction thể hiện quy tắc tổng thể.

Hãy đặt câu hỏi: “Nếu người đọc chỉ nhìn tên hàm và vị trí gọi, họ có hiểu mục đích của bước này không?” Nếu câu trả lời là không, việc tách hàm có thể chưa tạo ra abstraction hữu ích.

### Không chuyển complexity sang nơi khác

Một refactor có thể làm complexity của hàm đang được đo giảm nhưng chuyển nhánh sang một helper, một lớp điều phối hoặc một module khác. Nếu helper mới trở thành điểm tập trung của mọi điều kiện, complexity toàn hệ thống không giảm đáng kể. Nếu logic được phân tán, việc hiểu hành vi có thể khó hơn.

Khi đánh giá, xem cả:

- Complexity của hàm ban đầu và các hàm mới được tạo.
- Số lớp hoặc module cần đọc để hiểu một yêu cầu.
- Số phụ thuộc và điểm gọi mới.
- Mức độ tập trung của quy tắc nghiệp vụ.
- Số nơi phải thay đổi khi yêu cầu tương tự thay đổi.

Không nhất thiết phải giảm tổng complexity bằng mọi giá. Đôi khi phân tách trách nhiệm làm tổng số điểm đo tăng nhẹ nhưng từng đơn vị trở nên độc lập, có tên rõ và dễ kiểm thử. Khi đó, cần giải thích lý do và xem lợi ích bảo trì có thực sự tồn tại.

## Những cách “làm đẹp metric” nhưng không cải thiện mã

Một số thay đổi có thể làm số đo trông tốt hơn mà không cải thiện khả năng hiểu:

1. **Chia nhỏ tùy tiện:** tách một hàm thành nhiều helper rất nhỏ nhưng không có ý nghĩa riêng, khiến người đọc phải nhảy qua nhiều file/hàm.
2. **Chuyển điều kiện sang abstraction mơ hồ:** thay nhiều nhánh bằng một chuỗi strategy/factory hoặc callback khó theo dõi, làm luồng thực tế bị ẩn.
3. **Ẩn logic trong biểu thức phức tạp:** giảm số dòng hoặc điểm của một rule nhưng tạo điều kiện ghép, toán tử lồng hoặc trạng thái khó đọc.
4. **Loại trừ file khỏi phân tích:** số complexity trung bình giảm vì phạm vi đo bị thu hẹp, không phải vì mã tốt hơn.
5. **Tắt hoặc nới rule:** báo cáo ít cảnh báo hơn do chính sách thay đổi, không phải do refactor.
6. **Xóa nhánh hoặc xử lý lỗi:** metric giảm vì một trường hợp nghiệp vụ bị bỏ quên.
7. **Chuyển logic sang cấu hình hoặc mã sinh:** phần phức tạp không còn nằm trong metric của file nguồn nhưng vẫn tồn tại trong hệ thống.

Để tránh metric gaming, hãy so sánh cùng commit cơ sở, cùng phạm vi file, cùng phiên bản scanner và cùng cấu hình rule. Ghi nhận các thay đổi include/exclude, profile hoặc ngưỡng. Nếu metric cải thiện do thay đổi cách đo, báo cáo phải nói rõ.

## Xác nhận hành vi trước và sau refactor

Refactor nhằm cải thiện cấu trúc thường yêu cầu giữ nguyên hành vi quan sát được. Tuy nhiên, “hành vi” bao gồm nhiều thứ hơn giá trị trả về:

- Kết quả và trạng thái trả về.
- Loại lỗi hoặc exception được ném ra.
- Thứ tự ghi dữ liệu, gửi thông điệp hoặc gọi dịch vụ bên ngoài.
- Quyền truy cập và các nhánh từ chối.
- Tính nhất quán giao dịch và xử lý retry.
- Log, metric, audit event và các tác dụng phụ có ý nghĩa.
- Hành vi khi dữ liệu null, rỗng, không hợp lệ hoặc ở giới hạn.

Trước khi refactor, xác định hợp đồng cần giữ. Dùng test hiện có và bổ sung test cho các trường hợp chưa được mô tả. Với thay đổi có tác động lớn, có thể so sánh đầu ra của phiên bản cũ và mới trên cùng tập dữ liệu hoặc dùng characterization tests để ghi nhận hành vi hiện tại.

Test pass không phải bằng chứng tuyệt đối rằng hành vi không đổi nếu test chưa bao phủ nhánh quan trọng. Coverage cao cũng không chứng minh assertion đúng. Cần xem test có kiểm tra kết quả, lỗi và tác dụng phụ cần giữ hay không.

### Bằng chứng kiểm thử phù hợp

| Loại bằng chứng | Khi hữu ích | Giới hạn |
|---|---|---|
| Unit test | Kiểm tra quy tắc nhỏ, nhánh và trường hợp biên. | Có thể bỏ sót tương tác với database, queue hoặc dịch vụ ngoài. |
| Integration test | Kiểm tra hợp đồng giữa các thành phần và thứ tự tác dụng phụ. | Có thể chậm và không bao phủ mọi nhánh. |
| Characterization test | Ghi lại hành vi hiện tại trước khi refactor vùng legacy ít tài liệu. | Có thể đóng băng cả hành vi sai; cần phân biệt hành vi được cam kết và lỗi cần sửa. |
| Property-based test | Kiểm tra các thuộc tính đúng với nhiều bộ dữ liệu. | Cần xác định property có ý nghĩa và chiến lược sinh dữ liệu phù hợp. |
| Contract test | Xác nhận API hoặc giao tiếp giữa thành phần vẫn tuân thủ hợp đồng. | Không tự xác nhận toàn bộ hành vi nội bộ. |
| Review và trace | Kiểm tra thứ tự gọi, tác dụng phụ và ý định nghiệp vụ. | Phụ thuộc kiến thức reviewer; nên đi cùng test và bằng chứng chạy. |

Với refactor lớn, chia thành bước nhỏ: trước hết thêm test mô tả hành vi, sau đó thay đổi cấu trúc từng phần, chạy lại test và review diff. Cách này giúp xác định bước nào gây regression nếu có lỗi.

## Đo và so sánh complexity một cách công bằng

Khi so sánh trước/sau, hãy giữ điều kiện đo nhất quán:

1. Cùng source scope và danh sách file, hoặc ghi rõ file được thêm/xóa/loại trừ.
2. Cùng scanner, phiên bản rule và cách tính metric.
3. Cùng loại complexity, chẳng hạn không so cyclomatic với cognitive.
4. Cùng đơn vị tổng hợp: hàm, class, module hay repository.
5. Cùng baseline và cách xác định mã mới.
6. Lưu cả phân bố và các điểm nóng, không chỉ một giá trị trung bình.

Một bảng so sánh hữu ích có thể gồm:

| Chỉ số | Trước refactor | Sau refactor | Cách diễn giải |
|---|---:|---:|---|
| Cyclomatic complexity của hàm chính | 18 | 9 | Số đường đi độc lập tại hàm chính giảm; cần xem complexity ở helper mới. |
| Cognitive complexity của luồng xử lý | 24 | 13 | Có thể dễ đọc hơn nếu nesting giảm và helper có tên thể hiện ý nghĩa. |
| Số hàm liên quan | 1 | 4 | Tăng số đơn vị cần đọc; cần xác nhận các hàm mới có trách nhiệm rõ. |
| Test cho các nhánh nghiệp vụ | 6 | 10 | Có thêm bằng chứng cho trường hợp hợp lệ, từ chối và biên. |
| Hành vi quan sát được | Baseline | Giữ theo hợp đồng | Test và kiểm tra tích hợp xác nhận kết quả, lỗi và tác dụng phụ. |

Các con số trên chỉ minh họa cách báo cáo. Không có ngưỡng complexity chung cho mọi ngôn ngữ và module. Cần giải thích cả điểm được cải thiện lẫn chi phí mới, chẳng hạn thêm lớp gọi hoặc thêm abstraction.

## Đánh giá theo cấp hàm, module và hệ thống

Một hàm có complexity cao có thể là điểm nóng cần xử lý, nhưng quyết định refactor nên xem vị trí của nó trong kiến trúc.

- **Cấp hàm:** kiểm tra số nhánh, nesting, tên biến, độ dài, tác dụng phụ và khả năng test.
- **Cấp class/module:** kiểm tra trách nhiệm, cohesion, coupling, số phụ thuộc và mức độ tập trung của quy tắc nghiệp vụ.
- **Cấp hệ thống:** kiểm tra luồng qua service, thứ tự tương tác, chính sách lỗi, retry, giao dịch và khả năng quan sát.

Nếu complexity của một hàm giảm nhưng module mới phải phụ thuộc vào nhiều module khác hoặc một quy tắc bị phân tán qua nhiều service, khả năng hiểu toàn hệ thống có thể giảm. Ngược lại, tách một module có trách nhiệm rõ có thể giúp từng phần độc lập hơn dù tổng số hàm tăng.

Đừng chỉ xếp hạng module bằng complexity trung bình. Hãy xem các hàm vượt ngưỡng, giá trị lớn nhất, phân vị, tần suất thay đổi và số lỗi từng phát sinh. Một hàm phức tạp nằm trong luồng thanh toán được thay đổi thường xuyên có thể cần ưu tiên hơn một hàm lớn nhưng ổn định trong công cụ nội bộ.

## Quy trình review một thay đổi nhằm giảm complexity

Reviewer và người viết có thể dùng trình tự sau:

1. **Nêu vấn đề thực tế:** hàm khó kiểm thử, nhiều nhánh lồng nhau, thường phát sinh lỗi hay khó thay đổi ở điểm nào?
2. **Ghi nhận baseline:** lưu complexity theo loại metric, file/hàm, scanner và cấu hình đang dùng.
3. **Xác định hành vi cần giữ:** liệt kê hợp đồng, trường hợp biên, lỗi và tác dụng phụ.
4. **Chọn refactor có ý nghĩa:** đặt tên cho quy tắc, tách trách nhiệm hoặc đơn giản hóa luồng điều khiển; tránh tách nhỏ chỉ để giảm điểm.
5. **Bổ sung hoặc điều chỉnh test:** kiểm tra các nhánh quan trọng, đầu vào biên và hành vi quan sát được.
6. **Review cấu trúc mới:** đọc từ điểm vào đến helper, xem trách nhiệm và phụ thuộc có rõ không.
7. **Chạy test và phân tích lại:** xác nhận hành vi và đo trên cùng phạm vi/configuration.
8. **Đối chiếu metric với mã:** tìm nơi complexity giảm, nơi có thể đã được chuyển đến và tác động lên module khác.
9. **Ghi nhận trade-off:** giải thích lý do giữ một hàm phức tạp hoặc chấp nhận thêm abstraction nếu lợi ích rõ.

Không phải mọi hàm vượt ngưỡng đều cần refactor ngay. Nếu hàm phức tạp nhưng ổn định, được kiểm thử tốt và ít thay đổi, có thể lên kế hoạch theo rủi ro. Nếu đang sửa hàm đó, đây là thời điểm phù hợp để cải thiện phần liên quan khi phạm vi an toàn.

## Ví dụ: metric giảm nhưng khả năng hiểu không tăng

Một hàm tính giá có 25 điểm complexity. Người viết chia nó thành 12 helper một dòng với tên `step1`, `step2`, `checkA` và `checkB`. Scanner báo mỗi helper có complexity thấp, nhưng reviewer phải mở nhiều hàm để hiểu quy tắc giảm giá, thứ tự áp coupon và giới hạn theo khách hàng. Test chỉ kiểm tra tổng tiền của một trường hợp.

Metric theo từng hàm đã giảm, nhưng khả năng hiểu chưa được cải thiện. Một phương án tốt hơn là nhóm logic theo khái niệm nghiệp vụ có tên rõ, chẳng hạn `calculateEligibleDiscount`, `applyCoupon` và `enforceCustomerLimit`, đồng thời giữ một hàm điều phối ngắn thể hiện thứ tự chính sách. Test cần xác nhận coupon được áp dụng trước hay sau giới hạn, cách làm tròn, trường hợp khách hàng không đủ điều kiện và hành vi khi coupon hết hạn.

Sau refactor, reviewer có thể đọc luồng chính như một chuỗi quyết định có ý nghĩa; các hàm con có trách nhiệm rõ và được test ở mức phù hợp. Chỉ số là một phần bằng chứng, còn cấu trúc và test cho thấy thay đổi có thực sự giúp bảo trì hay không.

## Theo dõi hiệu quả sau khi hợp nhất

Refactor không kết thúc khi PR được merge. Nhóm có thể theo dõi:

- Complexity của các hàm được thay đổi qua những snapshot tiếp theo.
- Số lần phải sửa cùng một khu vực để đáp ứng yêu cầu mới.
- Bug hoặc regression phát sinh ở luồng vừa refactor.
- Thời gian review và thời gian điều tra khi có sự cố.
- Số nơi cần cập nhật khi quy tắc nghiệp vụ thay đổi.
- Xu hướng test cho các nhánh và trường hợp biên quan trọng.

Các số liệu này cần được đọc cùng quy mô thay đổi và bối cảnh release. Thời gian review ngắn hơn có thể do PR nhỏ hơn, không nhất thiết do mã dễ hiểu hơn. Số bug giảm có thể do ít thay đổi ở module. Hãy kết hợp metric với phản hồi của người bảo trì và bằng chứng sự cố.

## Checklist: chỉ số tốt hơn có đi cùng mã tốt hơn không?

- [ ] Đã xác định loại complexity và công cụ/phiên bản dùng để đo.
- [ ] Phạm vi file, baseline và cấu hình trước/sau có thể so sánh.
- [ ] Complexity giảm ở đúng đơn vị cần cải thiện, không chỉ do loại trừ file hoặc thay đổi rule.
- [ ] Logic không bị chuyển sang helper/module khác theo cách làm khó theo dõi hơn.
- [ ] Tên hàm, biến và abstraction mới thể hiện rõ ý định.
- [ ] Trách nhiệm và ranh giới module rõ hơn hoặc ít nhất không bị suy giảm.
- [ ] Luồng điều khiển và tác dụng phụ dễ quan sát.
- [ ] Test xác nhận hành vi cũ, nhánh lỗi, dữ liệu biên và thứ tự tác dụng phụ cần giữ.
- [ ] Assertion kiểm tra kết quả có ý nghĩa; coverage không được dùng làm bằng chứng duy nhất.
- [ ] Reviewer có thể giải thích luồng xử lý từ điểm vào đến kết quả mà không phải lần theo quá nhiều lớp không cần thiết.
- [ ] Trade-off và lý do giữ lại complexity được ghi nhận khi cần.
- [ ] Sau hợp nhất có cách theo dõi regression và khả năng bảo trì của khu vực đã sửa.

Một lần cải thiện complexity chỉ thực sự có giá trị khi chỉ số được diễn giải đúng và mã trở nên dễ hiểu, dễ kiểm thử, dễ thay đổi hơn mà vẫn giữ hành vi theo hợp đồng. Hãy dùng metric để tìm điểm nóng, dùng review để đánh giá cấu trúc và dùng test cùng bằng chứng vận hành để xác nhận hành vi. Khi cả ba góc nhìn cùng hỗ trợ kết luận, nhóm có thể phân biệt refactor có ích với việc chỉ làm đẹp con số trên dashboard.
