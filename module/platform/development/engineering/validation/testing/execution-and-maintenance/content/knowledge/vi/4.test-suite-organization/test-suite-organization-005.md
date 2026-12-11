# Quan hệ giữa suite, package, lớp và từng test case

Một bộ kiểm thử dễ vận hành cần có cấu trúc để người đọc biết test nào thuộc phạm vi nào, được tổ chức ở đâu, chạy cùng nhóm nào và đang xác minh hành vi gì. Trong một dự án tự động hóa, bốn khái niệm thường gặp là **test suite**, **package**, **lớp kiểm thử (test class)** và **test case**. Chúng có quan hệ với nhau nhưng mỗi thành phần giải quyết một vấn đề riêng.

Có thể hình dung luồng tổ chức phổ biến như sau:

~~~text
Kế hoạch / pipeline kiểm thử
          |
          v
       Test suite
          |
          v
       Package
          |
          v
    Lớp kiểm thử
          |
          v
      Test case
~~~

Đây là mô hình giúp giải thích và quản lý. Trong công cụ thực tế, một suite có thể chọn test từ nhiều package bằng tag hoặc bộ lọc; package có thể chứa nhiều lớp; một lớp có thể chứa nhiều test case. Vì vậy, cấu trúc vật lý của source code và cách runner gom test để thực thi không nhất thiết là một cây cố định.

## 1. Vai trò của từng thành phần

### 1.1. Test suite: xác định phạm vi và mục đích thực thi

**Test suite** là một tập hợp test được chọn để chạy cùng nhau theo một mục đích, một giai đoạn hoặc một điều kiện vận hành. Suite trả lời câu hỏi: *Lần chạy này cần thực thi nhóm kiểm thử nào?*

Một suite có thể đại diện cho:

- **Smoke suite:** kiểm tra nhanh các luồng quan trọng để xác nhận bản triển khai có thể sử dụng ở mức cơ bản.
- **Regression suite:** chạy lại các kiểm thử liên quan để phát hiện chức năng cũ bị ảnh hưởng bởi thay đổi mới.
- **API suite:** kiểm tra hợp đồng, xác thực, phân quyền và hành vi của các API.
- **Integration suite:** xác minh tương tác giữa các thành phần hoặc dịch vụ.
- **Security suite:** kiểm tra các quy tắc bảo mật và ranh giới truy cập.
- **Release suite:** tập hợp các kiểm thử bắt buộc trước một mốc phát hành.

Suite thường chứa hoặc tham chiếu đến package, lớp, test case hay tag. Suite cũng có thể quy định môi trường, cấu hình, timeout, mức song song, retry policy và điều kiện dừng. Những cấu hình này quyết định cách thực thi, nhưng không nên làm thay đổi ý nghĩa của test case.

Một test case có thể thuộc nhiều suite. Ví dụ, kiểm tra đăng nhập thành công có thể nằm trong Smoke suite và Regression suite. Việc dùng chung test case giúp tránh sao chép mã, nhưng cần đảm bảo suite không vô tình chạy cùng test nhiều lần trong một pipeline nếu không có chủ đích.

### 1.2. Package: tổ chức mã theo namespace và phạm vi chức năng

**Package** là đơn vị tổ chức mã nguồn theo namespace, thường nhóm các lớp có liên quan về chức năng, tầng kiến trúc hoặc miền nghiệp vụ. Trong dự án Java, package thường tương ứng với cấu trúc thư mục dưới source root; trong ngôn ngữ hoặc framework khác, cách biểu diễn có thể khác.

Trong test automation, package giúp:

- Tách kiểm thử theo năng lực nghiệp vụ, chẳng hạn **orders**, **payments**, **identity**.
- Tách theo tầng, chẳng hạn **unit**, **api**, **integration**, **ui**.
- Giới hạn phạm vi khám phá test khi runner hỗ trợ chọn package.
- Giúp người phát triển tìm lớp kiểm thử gần với thành phần đang thay đổi.
- Tổ chức quyền sở hữu và review theo nhóm mã.

Package nên có tên ổn định, thể hiện rõ nội dung. Tránh gom mọi test vào một package chung như **tests** khi dự án đã lớn; cũng tránh tạo package cho từng test case vì làm cấu trúc vụn và khó điều hướng.

Package không nhất thiết là một suite. Một package **orders.api** có thể chứa test được chọn vào Smoke suite, Regression suite hoặc Security suite. Ngược lại, một suite có thể lấy test từ nhiều package khác nhau.

### 1.3. Lớp kiểm thử: gom test có chung ngữ cảnh và fixture

**Test class** là lớp chứa các test method và thường quản lý ngữ cảnh thực thi chung cho nhóm test có liên quan. Một lớp có thể dùng chung fixture, helper, cấu hình hoặc thao tác chuẩn bị và dọn dẹp.

Ví dụ, **OrderApiTest** có thể chứa các test kiểm tra tạo đơn, xem chi tiết đơn và cập nhật trạng thái đơn qua API. Các test này dùng chung base URL, client, dữ liệu xác thực hoặc helper tạo đơn.

Lớp kiểm thử nên có:

- Một mục đích rõ ràng, thể hiện qua tên lớp và nội dung test.
- Các test có quan hệ đủ gần để dùng chung ngữ cảnh.
- Setup và teardown nhỏ, dễ hiểu, có thể tái lập.
- Helper dùng chung được đặt ở vị trí phù hợp, không làm test phụ thuộc ngầm.
- Không chứa quá nhiều test không liên quan chỉ vì chúng cùng dùng một fixture lớn.

Một lớp quá lớn thường khó xác định test nào phụ thuộc vào trạng thái nào. Một lớp quá nhỏ cho từng assertion đơn giản lại làm tăng số lượng file và chi phí bảo trì. Chọn ranh giới lớp theo tính liên quan của hành vi và vòng đời fixture.

### 1.4. Test case: mô tả một hành vi có thể xác minh

**Test case** là đơn vị kiểm thử nhỏ nhất có mục tiêu và kết quả mong đợi rõ ràng. Nó mô tả một tình huống cần xác minh, gồm điều kiện đầu vào, hành động và kết quả kỳ vọng.

Một test case tốt thường có:

- Mã định danh hoặc tên dễ nhận biết.
- Mục tiêu hoặc yêu cầu được kiểm tra.
- Tiền điều kiện và dữ liệu cần thiết.
- Hành động hoặc bước thực thi.
- Kết quả mong đợi có thể quan sát hoặc đo lường.
- Kết quả thực tế và bằng chứng khi chạy.
- Trạng thái PASS, FAIL, BLOCKED hoặc trạng thái tương ứng của hệ thống.

Trong mã tự động, test case thường được hiện thực bằng một test method, một test function hoặc một lần gọi được sinh ra từ kiểm thử tham số hóa. Cần phân biệt test case trong tài liệu nghiệp vụ với test method trong source code: chúng thường liên kết với nhau, nhưng không phải lúc nào cũng là quan hệ một-một.

## 2. Quan hệ và ranh giới giữa các cấp

| Thành phần | Đơn vị quản lý | Trả lời câu hỏi | Ví dụ |
|---|---|---|---|
| Test suite | Tập hợp được chọn để thực thi | Chạy nhóm test nào và vì sao? | Smoke, Regression, Release |
| Package | Namespace hoặc nhóm mã liên quan | Test code nằm ở khu vực chức năng nào? | com.acme.orders.api |
| Test class | Nhóm test có chung ngữ cảnh | Các test nào có thể chia sẻ fixture hợp lý? | OrderApiTest |
| Test case | Một hành vi hoặc tình huống có kết quả mong đợi | Hệ thống phải làm gì trong tình huống này? | Tạo đơn với dữ liệu hợp lệ |

Một cách tổ chức điển hình là:

1. Suite chọn phạm vi thực thi theo mục tiêu.
2. Package tổ chức mã và giúp runner hoặc người phát triển tìm nhóm test.
3. Test class gom các test có chung ngữ cảnh.
4. Test case xác minh từng hành vi cụ thể.

Tuy nhiên, không nên hiểu quan hệ này là ràng buộc cứng. Suite có thể được định nghĩa bằng tag thay vì package. Một test class có thể được chọn vào nhiều suite. Một test case có thể được sinh thành nhiều lần chạy với dữ liệu khác nhau. Báo cáo của runner có thể hiển thị kết quả theo suite, class, method và từng invocation.

## 3. Tổ chức test theo năng lực nghiệp vụ và tầng kiểm thử

Một cấu trúc bền vững thường kết hợp hai chiều: **năng lực nghiệp vụ** và **loại kiểm thử**. Chỉ tổ chức theo loại kiểm thử có thể khiến mọi test API nằm chung một khu vực lớn; chỉ tổ chức theo nghiệp vụ có thể khiến người vận hành khó chọn nhanh nhóm unit, integration hoặc UI.

Ví dụ cấu trúc thư mục trong một dự án Java:

~~~text
src/
  test/
    java/
      com/
        acme/
          commerce/
            identity/
              unit/
                PasswordPolicyTest.java
              api/
                LoginApiTest.java
                SessionApiTest.java
            orders/
              unit/
                OrderTotalTest.java
                OrderStateTransitionTest.java
              api/
                OrderApiTest.java
              integration/
                OrderPaymentIntegrationTest.java
            payments/
              unit/
                PaymentValidationTest.java
              integration/
                PaymentGatewayIntegrationTest.java
            support/
              TestDataFactory.java
              ApiClientFactory.java
              TestEnvironment.java
~~~

Cấu trúc này cho phép người phát triển tìm test theo miền nghiệp vụ, đồng thời nhận biết tầng kiểm thử. **support** chứa thành phần dùng chung thật sự; không nên biến nó thành nơi chứa mọi logic test khó phân loại.

Nếu dự án nhỏ, có thể bắt đầu bằng ít package hơn rồi tách khi số lượng test và nhu cầu sở hữu tăng lên. Không cần tạo đủ mọi tầng cho mọi miền nếu dự án chưa có loại test tương ứng.

### 3.1. Khi nào nên tách package?

Nên cân nhắc tách package khi:

- Các test thuộc những miền nghiệp vụ khác nhau và hiếm khi cần dùng chung helper.
- Có sự khác biệt rõ về loại kiểm thử hoặc phụ thuộc môi trường.
- Nhóm cần chọn riêng phạm vi test bằng package selector.
- Quyền sở hữu, lịch thay đổi hoặc cách review khác nhau.
- Một package trở nên quá lớn, tên lớp khó tìm hoặc phụ thuộc chéo tăng.

Không nên tách chỉ vì một package có vài lớp. Mục tiêu là làm rõ cấu trúc và giảm phụ thuộc, không tối đa hóa số lượng thư mục.

### 3.2. Khi nào nên tách test class?

Tách lớp khi mục tiêu kiểm thử không còn thống nhất, fixture khác nhau đáng kể, setup quá phức tạp hoặc lớp có nhiều test độc lập khó đọc. Ví dụ, **OrderApiTest** có thể tách thành **OrderCreationApiTest**, **OrderQueryApiTest** và **OrderStateApiTest** khi mỗi nhóm có dữ liệu, quyền và vòng đời khác nhau.

Giữ chung lớp khi các test thực sự chia sẻ ngữ cảnh đơn giản và tên lớp vẫn mô tả đúng toàn bộ nội dung.

### 3.3. Khi nào nên tách test case?

Một test case nên tập trung vào một hành vi hoặc một quy tắc có thể xác minh. Tách case nếu:

- Các bước có kết quả mong đợi độc lập.
- Một lỗi có thể làm mất thông tin về những hành vi khác.
- Các tình huống cần dữ liệu hoặc quyền khác nhau.
- Có thể cần chạy lại, phân tích hoặc liên kết defect riêng.

Không nhất thiết tách mọi biến thể dữ liệu thành test method riêng. Kiểm thử tham số hóa phù hợp khi cùng một quy tắc được kiểm tra với nhiều bộ dữ liệu và mỗi invocation có kết quả độc lập, dễ nhận diện.

## 4. Từ test case nghiệp vụ đến test method

Trong tài liệu kiểm thử, một case có thể được mô tả như sau:

| Trường | Nội dung ví dụ |
|---|---|
| Test Case ID | ORD-CREATE-001 |
| Tên | Tạo đơn hàng với dữ liệu hợp lệ |
| Mục tiêu | Xác minh hệ thống tạo đơn và trả về mã đơn |
| Tiền điều kiện | Người dùng có quyền tạo đơn; danh mục hàng hóa đang hoạt động |
| Dữ liệu | Một mặt hàng còn hiệu lực và số lượng hợp lệ |
| Hành động | Gửi yêu cầu tạo đơn |
| Kết quả mong đợi | Phản hồi thành công, có mã đơn; dữ liệu đơn được lưu đúng |
| Bằng chứng | Request/response đã che dữ liệu nhạy cảm, mã đơn và log liên quan |

Case này có thể được triển khai bằng một test method. Ví dụ minh họa với JUnit:

~~~java
package com.acme.commerce.orders.api;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class OrderApiTest {

    @Test
    @Tag("smoke")
    @DisplayName("ORD-CREATE-001 - tạo đơn với dữ liệu hợp lệ")
    void createsOrderWithValidInput() {
        // Arrange: chuẩn bị người dùng, quyền và dữ liệu kiểm thử
        // Act: gọi API tạo đơn
        // Assert: xác minh mã phản hồi và dữ liệu đơn được tạo
    }

    @Test
    @Tag("regression")
    @DisplayName("ORD-CREATE-002 - từ chối số lượng không hợp lệ")
    void rejectsInvalidQuantity() {
        // Arrange: chuẩn bị dữ liệu có số lượng không hợp lệ
        // Act: gọi API tạo đơn
        // Assert: xác minh phản hồi validation theo hợp đồng
    }
}
~~~

Ví dụ tập trung vào cấu trúc và cách đặt tên; phần thân cần được triển khai bằng client, fixture và assertion thực tế của dự án. Mã test case trong DisplayName giúp người đọc đối chiếu báo cáo với test plan. Trong dự án lớn, có thể dùng annotation, metadata hoặc hệ thống quản lý test để lưu liên kết thay vì chỉ dựa vào tên hiển thị.

Một test method nên theo trình tự dễ đọc:

- **Arrange:** chuẩn bị dữ liệu, danh tính, quyền và trạng thái cần thiết.
- **Act:** thực hiện một hành động chính.
- **Assert:** xác minh kết quả quan sát được.

Có thể có nhiều assertion để xác minh một kết quả nghiệp vụ, nhưng nếu method chứa nhiều hành động độc lập và nhiều mục tiêu khác nhau, hãy cân nhắc tách case.

## 5. Fixture, setup và teardown ở cấp lớp

Lớp kiểm thử thường là nơi quản lý fixture dùng chung, nhưng cần chọn đúng phạm vi vòng đời:

- **Per test case:** tạo trạng thái mới cho từng test. Cách này tăng tính độc lập và thường phù hợp với dữ liệu có thể tạo nhanh.
- **Per test class:** khởi tạo tài nguyên một lần cho cả lớp khi chi phí tạo lớn và các test có thể dùng chung tài nguyên mà không thay đổi lẫn nhau.
- **Per suite hoặc session:** chỉ dùng cho tài nguyên thực sự an toàn khi chia sẻ, chẳng hạn cấu hình bất biến hoặc client không giữ trạng thái người dùng.
- **External fixture:** dữ liệu hoặc dịch vụ được chuẩn bị ngoài lớp, cần có định danh, phiên bản và cơ chế reset rõ ràng.

Không để test case phụ thuộc vào thứ tự thực thi. Ví dụ, test B không nên giả định test A đã tạo đơn hàng. Nếu cần dữ liệu đơn hàng, test B nên tự tạo fixture hoặc nhận một fixture độc lập được quản lý rõ ràng.

Setup quá lớn cũng là dấu hiệu cấu trúc chưa tốt. Nếu một lớp kiểm tra chỉ đọc nhưng setup lại tạo nhiều tài khoản, cấu hình quyền và dữ liệu không liên quan, hãy tách fixture theo nhu cầu hoặc chuyển phần chuẩn bị vào factory chuyên biệt.

Teardown phải có phạm vi an toàn. Chỉ xóa dữ liệu do test hoặc run tạo ra; tránh thao tác dọn dẹp diện rộng trên môi trường dùng chung. Khi cleanup thất bại, ghi nhận lỗi và định danh tài nguyên còn sót để xử lý.

## 6. Tổ chức suite theo mục đích chạy

Suite nên phản ánh cách nhóm sử dụng kết quả. Có thể tổ chức theo các nhóm sau:

| Suite | Tiêu chí chọn | Thời điểm chạy | Mục đích |
|---|---|---|---|
| Smoke | Một số test đại diện cho luồng quan trọng | Sau deploy hoặc đầu pipeline | Phát hiện lỗi nghiêm trọng sớm |
| Unit | Test đơn vị ít phụ thuộc bên ngoài | Mỗi thay đổi mã | Phản hồi nhanh cho logic nhỏ |
| API | Test hợp đồng và hành vi API | Pull request hoặc pipeline | Xác minh giao tiếp và quy tắc API |
| Integration | Test tương tác giữa thành phần | Theo pipeline hoặc lịch | Phát hiện lỗi tích hợp |
| Regression | Test các chức năng có nguy cơ bị ảnh hưởng | Trước release và sau thay đổi liên quan | Kiểm tra tác động ngoài dự kiến |
| Security | Test quyền, xác thực và ranh giới dữ liệu | Theo thay đổi rủi ro và lịch bảo mật | Phát hiện hành vi không an toàn |
| Release | Tập hợp test bắt buộc theo tiêu chí phát hành | Trước quyết định phát hành | Cung cấp bằng chứng cho GO/NO-GO |

Một test có thể xuất hiện trong nhiều suite. Dùng tag hoặc metadata để biểu diễn thuộc tính như **smoke**, **regression**, **critical**, **api** hoặc **slow**. Suite có thể chọn theo tag, package, class, đường dẫn hoặc một danh sách test tường minh.

Ví dụ một suite smoke có thể lấy một số test từ nhiều package:

~~~java
import org.junit.platform.suite.api.IncludeTags;
import org.junit.platform.suite.api.SelectPackages;
import org.junit.platform.suite.api.Suite;

@Suite
@SelectPackages({
    "com.acme.commerce.identity",
    "com.acme.commerce.orders",
    "com.acme.commerce.payments"
})
@IncludeTags("smoke")
class SmokeSuite {
}
~~~

Đây là ví dụ dùng JUnit Platform Suite với các selector và tag. Cần bảo đảm dự án đã cấu hình dependency suite engine tương ứng. Nếu công cụ hiện tại dùng cấu hình build hoặc file test plan, có thể biểu diễn cùng nguyên tắc bằng cấu hình đó.

Không nên để suite smoke trở thành một bản sao tùy tiện của toàn bộ regression. Suite cần nhỏ, ổn định và có thời gian chạy phù hợp với vị trí của nó trong pipeline. Suite release có thể rộng hơn và được kiểm soát bởi tiêu chí thoát.

## 7. Quy ước đặt tên và định danh

Tên rõ ràng giúp người đọc hiểu phạm vi mà không phải mở từng file. Có thể dùng các quy tắc sau:

| Thành phần | Quy ước gợi ý | Ví dụ |
|---|---|---|
| Suite | Mục đích + phạm vi | OrderSmokeSuite, ReleaseRegressionSuite |
| Package | Miền nghiệp vụ + tầng | com.acme.orders.api |
| Test class | Đối tượng hoặc hành vi được kiểm tra + loại test | OrderCreationApiTest |
| Test method | Hành vi và điều kiện chính | rejectsOrderWhenQuantityIsZero |
| Test case ID | Mã ổn định gắn với test plan | ORD-CREATE-001 |
| Tag | Thuộc tính lựa chọn hoặc vận hành | smoke, critical, slow |

Tránh các tên quá chung như **Test1**, **CommonTests**, **AllSuite** hoặc **TestUtils2**. Không nhúng thông tin dễ thay đổi như ngày chạy hoặc số build vào tên lớp và package.

ID test case cần ổn định qua các lần refactor. Nếu đổi tên method hoặc chuyển package, liên kết đến test plan và lịch sử kết quả vẫn cần được duy trì. Khi một case bị thay thế hoặc loại bỏ, ghi nhận trạng thái và quan hệ với case mới thay vì tái sử dụng ID cũ cho mục tiêu khác.

## 8. Truy vết từ yêu cầu đến kết quả thực thi

Cấu trúc tốt cần hỗ trợ truy vết theo cả hai hướng:

- Từ yêu cầu hoặc rủi ro, tìm được test case, method, lớp, package và suite xác minh.
- Từ một kết quả FAIL, tìm ngược được test case, dữ liệu, môi trường, build và yêu cầu liên quan.

Một bản đồ truy vết có thể dùng các trường:

| Định danh | Liên kết |
|---|---|
| Requirement ID | Yêu cầu hoặc quy tắc nghiệp vụ |
| Risk ID | Rủi ro cần kiểm soát |
| Test Case ID | Tình huống kiểm thử |
| Source location | Package, class và test method |
| Suite ID | Suite có chọn test |
| Run ID | Lần thực thi |
| Evidence ID | Log, trace, screenshot hoặc dữ liệu bằng chứng |
| Defect ID | Lỗi được tạo hoặc liên kết |

Một test case có thể nằm trong nhiều suite, vì vậy quan hệ giữa suite và test case thường là nhiều-nhiều. Một yêu cầu cũng có thể cần nhiều test case để kiểm tra luồng bình thường, dữ liệu biên và hành vi từ chối. Hệ thống quản lý test hoặc metadata trong code cần giữ các liên kết này mà không buộc nhóm sao chép cùng một test method.

## 9. Quản lý phụ thuộc và chạy song song

Test suite lớn thường được chạy song song để giảm thời gian pipeline. Việc tổ chức suite, package, class và case cần hỗ trợ khả năng này.

Các nguyên tắc chính:

- Test case tự chuẩn bị dữ liệu và trạng thái cần thiết.
- Không dùng chung tài khoản hoặc bản ghi có thể bị thay đổi đồng thời nếu không có cơ chế cô lập.
- Chỉ chia sẻ tài nguyên bất biến hoặc tài nguyên có cơ chế đồng bộ rõ ràng.
- Không dựa vào thứ tự package, class hoặc method để đạt kết quả đúng.
- Dùng namespace theo Run ID hoặc worker ID cho dữ liệu tạm.
- Định nghĩa timeout phù hợp và phân biệt timeout nghiệp vụ với timeout hạ tầng.
- Nếu suite có test cần chạy tuần tự, khai báo rõ lý do và giới hạn phạm vi tuần tự.

Một suite không nên trở thành nơi che giấu phụ thuộc thứ tự. Nếu test case chỉ chạy được sau một case khác, hãy xác định đó là một workflow tích hợp có chủ đích hay là lỗi cô lập. Trong trường hợp workflow phải chạy tuần tự, báo cáo vẫn nên cho thấy từng bước và kết quả riêng.

## 10. Tránh các cấu trúc gây khó bảo trì

| Vấn đề | Hệ quả | Cách cải thiện |
|---|---|---|
| Một package chứa tất cả test | Khó tìm, khó chọn phạm vi và khó giao quyền sở hữu | Tách theo miền nghiệp vụ hoặc tầng khi có lý do |
| Một lớp chứa test không liên quan | Fixture phức tạp, setup dư thừa và lỗi khó định vị | Tách lớp theo mục tiêu và ngữ cảnh |
| Một suite chứa toàn bộ test | Pipeline chậm, không có phản hồi theo mức rủi ro | Chia suite theo mục đích và thời gian chạy |
| Một test method kiểm tra nhiều hành vi độc lập | Khi FAIL khó biết phần nào hỏng | Tách thành các case có kết quả độc lập |
| Sao chép test method giữa các suite | Kết quả trùng, bảo trì nhiều nơi | Dùng tag hoặc selector để chọn lại cùng test |
| Helper dùng chung chứa nhiều logic nghiệp vụ | Test khó hiểu và phụ thuộc ẩn | Giữ helper nhỏ, đặt gần miền sử dụng |
| Setup toàn cục có trạng thái biến đổi | Test ảnh hưởng lẫn nhau và khó chạy song song | Tạo fixture độc lập hoặc cô lập theo run |
| Tên method không có mã hoặc mục tiêu rõ | Khó truy vết báo cáo với test plan | Dùng naming convention và metadata ổn định |

Refactor cấu trúc cần giữ lịch sử và liên kết. Khi chuyển một lớp sang package mới, cập nhật cấu hình selector, tag, test mapping và quyền sở hữu liên quan. Sau thay đổi, xác nhận suite vẫn chọn đúng số lượng và đúng test case dự kiến.

## 11. Ví dụ tổ chức một miền nghiệp vụ hoàn chỉnh

Giả sử hệ thống thương mại điện tử có miền đơn hàng. Nhóm muốn kiểm tra logic tính tổng, API tạo đơn, tích hợp thanh toán và các luồng quan trọng trước khi deploy.

Một cấu trúc có thể là:

~~~text
Test plans
  SmokeSuite
    ORD-CREATE-001
    ORD-QUERY-001
    PAY-AUTH-001

  OrderRegressionSuite
    ORD-CREATE-001
    ORD-CREATE-002
    ORD-STATE-001
    ORD-QUERY-001

  PaymentIntegrationSuite
    PAY-AUTH-001
    PAY-REFUND-001

Source packages
  com.acme.commerce.orders.unit
    OrderTotalTest
      calculatesTotalForValidItems
      rejectsNegativeQuantity
    OrderStateTransitionTest
      movesDraftOrderToSubmitted
      rejectsInvalidTransition

  com.acme.commerce.orders.api
    OrderApiTest
      createsOrderWithValidInput
      rejectsInvalidQuantity
      returnsOrderForAuthorizedUser

  com.acme.commerce.payments.integration
    PaymentGatewayIntegrationTest
      authorizesPayment
      handlesGatewayTimeout
~~~

Trong ví dụ này, **ORD-CREATE-001** được chọn vào cả SmokeSuite và OrderRegressionSuite. Test method chỉ có một bản triển khai; suite quyết định khi nào và trong phạm vi nào test đó được chạy. Package cho biết test thuộc miền đơn hàng và tầng API; lớp gom các test API có ngữ cảnh phù hợp; method hiện thực từng hành vi.

Khi API tạo đơn thất bại, báo cáo có thể dẫn đến **OrderApiTest.createsOrderWithValidInput**, mã **ORD-CREATE-001**, suite và Run ID. Người điều tra có thể mở đúng log và dữ liệu bằng chứng mà không cần tìm trong toàn bộ repository.

## 12. Kiểm tra cấu trúc suite trước khi đưa vào CI/CD

Trước khi tích hợp hoặc thay đổi cấu trúc, kiểm tra các điểm sau:

- [ ] Mỗi suite có mục đích, phạm vi và thời điểm chạy rõ ràng.
- [ ] Suite chọn đúng test bằng package, class, tag hoặc danh sách selector.
- [ ] Không có test bị bỏ sót hoặc chạy trùng ngoài chủ đích.
- [ ] Package phản ánh miền nghiệp vụ hoặc tầng kiểm thử có ý nghĩa.
- [ ] Tên package và lớp đủ rõ để người khác tìm được test.
- [ ] Mỗi lớp có mục đích nhất quán và fixture phù hợp.
- [ ] Mỗi test case có mục tiêu, dữ liệu, hành động và kết quả mong đợi rõ ràng.
- [ ] Test case có ID hoặc metadata liên kết được với test plan.
- [ ] Setup và teardown không tạo phụ thuộc thứ tự.
- [ ] Dữ liệu và tài nguyên có thể cô lập khi chạy song song.
- [ ] Tag và selector được cập nhật cùng với thay đổi mã.
- [ ] Báo cáo có thể truy vết từ suite đến case, class, evidence và defect.

Nên kiểm tra cả danh sách test được phát hiện (test discovery) và danh sách thực sự được thực thi. Một package có thể tồn tại nhưng không được runner quét; một test có tag nhưng suite không include tag đó; một lớp có thể bị loại do naming convention. Việc kiểm tra discovery giúp phát hiện trường hợp test không chạy mà pipeline vẫn xanh.

## 13. Duy trì cấu trúc theo thời gian

Cấu trúc test suite thay đổi cùng sản phẩm. Khi thêm tính năng, thay đổi kiến trúc hoặc chuyển tầng kiểm thử, cần xem xét tác động đến suite, package, lớp, case và các liên kết truy vết.

Nên duy trì:

- **Quy ước tổ chức:** ghi rõ cách đặt package, class, method, tag và test case ID.
- **Quyền sở hữu:** xác định nhóm chịu trách nhiệm cho từng miền hoặc suite.
- **Rà soát định kỳ:** tìm test trùng lặp, test không còn giá trị, lớp quá lớn và suite chạy quá lâu.
- **Theo dõi chất lượng:** đo thời gian chạy, tỷ lệ flaky, tỷ lệ blocked và số test bị bỏ qua.
- **Thay đổi có kiểm soát:** cập nhật selector và traceability khi di chuyển hoặc đổi tên test.
- **Tài liệu thực thi:** giải thích cách chạy từng suite, môi trường cần có và cách đọc kết quả.

Khi loại bỏ test case, kiểm tra xem nó có phải bằng chứng duy nhất cho một yêu cầu hoặc rủi ro không. Khi gộp test, giữ các điều kiện và kết quả cần xác minh. Khi chia suite, đảm bảo các suite mới vẫn phản ánh đúng mục đích và tiêu chí thoát.

## 14. Nguyên tắc thiết kế cần giữ

Một cấu trúc tốt giúp nhóm trả lời nhanh năm câu hỏi:

1. **Chạy gì?** Test suite xác định phạm vi và mục đích thực thi.
2. **Mã ở đâu?** Package tổ chức test theo namespace, miền nghiệp vụ hoặc tầng.
3. **Ngữ cảnh nào được chia sẻ?** Test class gom các case có fixture và mục tiêu liên quan.
4. **Hành vi nào được xác minh?** Test case mô tả đầu vào, hành động và kết quả mong đợi.
5. **Kết quả truy về đâu?** ID, metadata và báo cáo liên kết case với yêu cầu, suite, lần chạy, bằng chứng và defect.

Suite có thể chọn test từ nhiều package; một test có thể xuất hiện trong nhiều suite; một lớp chứa nhiều test case; và một case có thể có nhiều invocation theo dữ liệu. Khi phân biệt đúng vai trò của từng cấp, nhóm có thể tổ chức test code dễ tìm, chạy đúng phạm vi, mở rộng chạy song song và bảo trì test suite mà vẫn giữ được khả năng truy vết.

