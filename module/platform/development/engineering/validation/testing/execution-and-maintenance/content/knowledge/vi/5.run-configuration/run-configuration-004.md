# Chọn test bằng tên, tag, nhóm hoặc thay đổi liên quan

Một lần chạy kiểm thử thường không cần thực thi toàn bộ test suite. Khi phát triển hằng ngày, nhóm cần phản hồi nhanh trên phần mã vừa thay đổi; khi chuẩn bị phát hành, nhóm cần phạm vi kiểm thử rộng hơn và có căn cứ. Cấu hình chọn test giúp xác định chính xác những test case cần chạy theo tên, tag, nhóm hoặc mối liên hệ với thay đổi mã nguồn.

Chọn test là một phần của cấu hình lần chạy. Cấu hình tốt phải giải thích được vì sao một test được đưa vào, vì sao test khác bị loại, cách tái lập danh sách đã chọn và trường hợp nào cần mở rộng sang bộ kiểm thử lớn hơn. Nếu bộ lọc bỏ sót test quan trọng, pipeline có thể xanh trong khi thay đổi vẫn gây lỗi.

## 1. Mục tiêu và nguyên tắc chọn test

Chọn test nhằm cân bằng giữa thời gian phản hồi, mức độ bao phủ và rủi ro. Phạm vi chạy cần phù hợp với câu hỏi mà lần chạy muốn trả lời:

- Khi sửa một hàm nhỏ, chạy các test trực tiếp xác minh hành vi của hàm và các test liên quan.
- Khi thay đổi một miền nghiệp vụ, chạy test của miền đó cùng các luồng tích hợp bị ảnh hưởng.
- Khi sửa thành phần dùng chung, mở rộng phạm vi đến các thành phần phụ thuộc.
- Khi chuẩn bị phát hành, chạy các suite bắt buộc theo tiêu chí thoát và mức rủi ro.
- Khi điều tra một lỗi, chọn test tái hiện và các test liên quan đến điều kiện gây lỗi.

Một cấu hình chọn test cần tuân thủ các nguyên tắc:

1. **Có mục đích:** selector phản ánh nhu cầu thực thi cụ thể.
2. **Có thể tái lập:** cùng mã nguồn, metadata và cấu hình phải tạo ra danh sách test có thể kiểm tra lại.
3. **Có thể giải thích:** người đọc biết test được chọn theo tên, tag, suite hay quan hệ phụ thuộc nào.
4. **Không âm thầm bỏ sót:** test quan trọng, thay đổi hạ tầng và trường hợp không xác định phải có quy tắc xử lý.
5. **Có kiểm soát rủi ro:** phạm vi chọn lọc được bổ sung bằng các suite bắt buộc và các lần chạy rộng hơn.
6. **Giữ kết quả trung thực:** test bị bỏ qua, bị chặn hoặc không được khám phá phải thể hiện rõ trong báo cáo.

Chọn ít test hơn giúp rút ngắn thời gian, nhưng không tự động làm cho kết quả đáng tin cậy hơn. Độ tin cậy phụ thuộc vào chất lượng của quan hệ giữa thay đổi và test được chọn.

## 2. Các chiều chọn test thường dùng

| Chiều chọn | Dựa trên | Phù hợp khi |
|---|---|---|
| Theo tên | Tên class, method, test ID hoặc pattern | Chạy lại một test cụ thể hoặc điều tra lỗi |
| Theo tag | Metadata gắn vào test | Chọn smoke, regression, critical, slow hoặc nhóm đặc tính |
| Theo nhóm/suite | Danh sách test được quản lý theo mục đích | Chạy bộ test theo giai đoạn hoặc tiêu chí vận hành |
| Theo package hoặc đường dẫn | Vị trí mã kiểm thử | Chạy test thuộc một miền hoặc khu vực source |
| Theo thay đổi liên quan | File, module, dependency hoặc vùng mã bị tác động | Chọn test cho pull request hoặc commit |
| Theo tham số | Dataset, browser, tenant, locale hoặc cấu hình | Chạy cùng hành vi trên nhiều điều kiện đầu vào |

Các chiều này có thể kết hợp. Ví dụ, chọn các test có tag **smoke** trong package đơn hàng, hoặc chọn test bị ảnh hưởng bởi thay đổi rồi bổ sung mọi test có tag **critical**.

Cần phân biệt **selector** và **execution configuration**. Selector xác định test nào được đưa vào lần chạy. Execution configuration xác định chúng chạy trên môi trường nào, với dữ liệu, worker, timeout và retry ra sao. Hai phần nên được ghi riêng để khi kết quả thay đổi, nhóm có thể xác định thay đổi đến từ danh sách test hay điều kiện thực thi.

## 3. Chọn test theo tên

Chọn theo tên phù hợp khi cần chạy chính xác một class, method hoặc test case đã biết. Đây thường là cách nhanh nhất để tái hiện lỗi trong lúc phát triển.

Các cấp lựa chọn phổ biến:

- **Test method:** chạy một hành vi cụ thể.
- **Test class:** chạy toàn bộ test trong một lớp.
- **Package:** chạy các test được khám phá trong một namespace.
- **Test Case ID:** chọn theo mã ổn định nếu framework hoặc hệ thống quản lý test hỗ trợ metadata đó.
- **Pattern:** chọn các lớp hoặc test có tên khớp quy ước của runner.

Ví dụ với Gradle và JUnit:

~~~bash
./gradlew test --tests "com.acme.orders.OrderApiTest"
./gradlew test --tests "com.acme.orders.OrderApiTest.createsOrderWithValidInput"
~~~

Ví dụ dùng JUnit Platform ConsoleLauncher:

~~~bash
java -jar junit-platform-console-standalone.jar \
  execute \
  --select-class com.acme.orders.OrderApiTest \
  --select-method "com.acme.orders.OrderApiTest#createsOrderWithValidInput"
~~~

Cú pháp thực tế có thể khác theo phiên bản runner và build plugin. Hãy kiểm tra cấu hình của dự án để bảo đảm selector đang được hỗ trợ.

### 3.1. Ưu điểm và giới hạn

Chọn theo tên cho kết quả dễ hiểu và thuận tiện khi debug. Tuy nhiên, tên class hoặc method có thể đổi trong refactor. Một pattern rộng như **Order*Test** có thể chọn quá nhiều test; pattern quá hẹp có thể bỏ sót lớp mới.

Nên dùng tên method để chạy lại một test trong thao tác phát triển cục bộ. Với CI, ưu tiên suite, tag hoặc metadata ổn định hơn khi cần duy trì chính sách chạy lâu dài. Nếu test có Test Case ID trong test plan, giữ ID đó trong annotation, display name hoặc metadata để báo cáo vẫn truy vết được sau khi đổi tên method.

Không dùng tên file thay đổi làm bằng chứng duy nhất cho phạm vi test cần chạy. Một thay đổi trong lớp dùng chung có thể ảnh hưởng đến nhiều test ở các package khác.

## 4. Chọn test theo tag

Tag là nhãn metadata gắn với test để mô tả thuộc tính hoặc mục đích thực thi. Tag giúp chọn test theo tiêu chí mà không cần sao chép test method vào nhiều suite.

Một hệ thống tag nên có từ vựng thống nhất. Ví dụ:

| Nhóm tag | Ví dụ | Ý nghĩa |
|---|---|---|
| Mục đích chạy | smoke, regression, release | Test phục vụ giai đoạn hoặc mục tiêu nào |
| Tính chất | critical, security, accessibility | Mức độ quan trọng hoặc khía cạnh cần xác minh |
| Tầng kiểm thử | unit, api, integration, ui | Test thuộc tầng nào |
| Thời lượng | fast, slow | Dự kiến thời gian thực thi |
| Phụ thuộc | database, external-service, browser | Cần tài nguyên hoặc dịch vụ nào |
| Trạng thái vận hành | quarantined, manual-review | Cần xử lý theo chính sách đặc biệt nào |

Không nên tạo tag trùng nghĩa như quick, fast, short nếu nhóm chưa định nghĩa sự khác biệt. Một tag cần có mô tả, chủ sở hữu và quy tắc gắn hoặc gỡ. Tag không có người quản lý dễ trở nên lỗi thời và làm sai lệch selector.

### 4.1. Ví dụ với JUnit 5

Có thể gắn tag bằng annotation:

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

class OrderApiTest {

    @Test
    @Tag("smoke")
    @Tag("critical")
    void createsOrderWithValidInput() {
        // Thực hiện và xác minh luồng tạo đơn
    }

    @Test
    @Tag("regression")
    @Tag("api")
    void rejectsInvalidQuantity() {
        // Xác minh dữ liệu đầu vào không hợp lệ
    }

    @Test
    @Tag("slow")
    @Tag("integration")
    void handlesPaymentGatewayTimeout() {
        // Xác minh xử lý timeout của dịch vụ thanh toán
    }
}
~~~

JUnit Platform hỗ trợ tag expression để kết hợp điều kiện. Ví dụ, chọn test smoke hoặc critical nhưng loại các test đang quarantine:

~~~text
(smoke | critical) & !quarantined
~~~

Biểu thức tag nên được kiểm tra bằng test discovery trước khi dùng trong pipeline. Cần chú ý rằng ý nghĩa AND/OR phải được thể hiện rõ bằng ngoặc; không dựa vào thứ tự đọc hoặc cách hiểu ngầm của người cấu hình.

### 4.2. Ví dụ với pytest

pytest dùng marker để phân loại test. Khai báo marker trong cấu hình dự án giúp tránh marker tự phát và cảnh báo sai chính tả:

~~~ini
[pytest]
markers =
    smoke: luồng quan trọng cần chạy nhanh
    regression: kiểm thử hồi quy
    integration: kiểm thử tích hợp
    slow: test có thời gian chạy dài
    critical: test có ảnh hưởng cao
~~~

Gắn marker:

~~~python
import pytest

@pytest.mark.smoke
@pytest.mark.critical
def test_create_order_with_valid_input(api_client, valid_order_payload):
    response = api_client.post("/orders", json=valid_order_payload)
    assert response.status_code == 201

@pytest.mark.integration
@pytest.mark.slow
def test_payment_gateway_timeout(payment_client, timeout_fixture):
    response = payment_client.charge(timeout_fixture)
    assert response.status_code == 504
~~~

Chọn test bằng marker:

~~~bash
pytest -m "smoke or critical"
pytest -m "regression and not slow"
~~~

pytest cũng hỗ trợ tùy chọn -k để lọc theo tên node hoặc biểu thức tên:

~~~bash
pytest -k "order and not payment"
~~~

Các đoạn code chỉ minh họa cú pháp chọn test. Trong dự án thực tế, assertion phải kiểm tra hành vi thật và marker phải được khai báo theo quy ước của repository.

### 4.3. Quy tắc quản trị tag

Một quy ước tag nên xác định:

- Danh sách tag được phép và mô tả của từng tag.
- Tag nào được phép kết hợp với nhau.
- Ai có quyền thêm, xóa hoặc thay đổi tag.
- Tag nào làm test được đưa vào cổng kiểm soát bắt buộc.
- Cách xử lý test quarantine và thời hạn xem xét lại.
- Cách kiểm tra tag không còn được sử dụng hoặc gắn sai.

Không gắn tag smoke cho mọi test chỉ để tăng số lượng test chạy ở giai đoạn đầu pipeline. Smoke cần đại diện cho luồng có giá trị phát hiện lỗi sớm và phải đáp ứng giới hạn thời gian của giai đoạn đó.

## 5. Chọn test theo nhóm hoặc suite

Nhóm test là tập hợp được quản lý theo mục đích, phạm vi nghiệp vụ hoặc quy trình vận hành. Trong một framework, nhóm có thể được biểu diễn bằng suite class, suite file, test plan, package selector hoặc tag expression.

Ví dụ các suite thường dùng:

- **Pull Request suite:** test nhanh và các test liên quan đến thay đổi để phản hồi cho người tạo pull request.
- **Smoke suite:** các luồng tối thiểu cần hoạt động sau khi triển khai.
- **Regression suite:** kiểm tra các hành vi có nguy cơ bị ảnh hưởng.
- **Nightly suite:** phạm vi rộng hơn, có thể bao gồm test chậm hoặc phụ thuộc dịch vụ.
- **Release suite:** test bắt buộc để đánh giá tiêu chí phát hành.

Suite nên có tên, chủ sở hữu, mục tiêu, tiêu chí chọn, môi trường, thời gian dự kiến và điều kiện thành công. Không nên để tên suite là mô tả duy nhất; cần tài liệu hoặc cấu hình cho biết chính xác nó bao gồm gì.

### 5.1. Ví dụ suite dùng selector và tag

Với JUnit Platform Suite, có thể chọn package và lọc theo tag:

~~~java
import org.junit.platform.suite.api.IncludeTags;
import org.junit.platform.suite.api.SelectPackages;
import org.junit.platform.suite.api.Suite;

@Suite
@SelectPackages({
    "com.acme.identity",
    "com.acme.orders",
    "com.acme.payments"
})
@IncludeTags("smoke")
class PullRequestSmokeSuite {
}
~~~

Suite trên chỉ là một ví dụ. Nếu cần lọc phức tạp hơn, có thể dùng tag expression hoặc cấu hình launcher tương ứng. Không tạo một suite class mới cho mọi biến thể nhỏ của bộ lọc; hãy tái sử dụng selector và cấu hình được quản lý tập trung.

### 5.2. Chọn theo nhóm khác với chọn theo package

Package mô tả vị trí và namespace của mã kiểm thử. Suite mô tả tập test được chọn để thực thi. Một package có thể có test thuộc nhiều suite, và một suite có thể chọn test từ nhiều package. Không nên dùng cấu trúc thư mục để thay thế hoàn toàn metadata về mục đích chạy.

Ví dụ, package orders.api có thể chứa:

- Test smoke tạo đơn.
- Test regression cập nhật trạng thái.
- Test security kiểm tra truy cập chéo tenant.
- Test slow xác minh xử lý tải lớn.

Các test này cùng miền API đơn hàng nhưng có mục đích, thời lượng và thời điểm chạy khác nhau.

## 6. Chọn test theo thay đổi mã nguồn

Chọn test theo thay đổi (change-based selection hoặc test impact analysis) là cách xác định test có khả năng bị ảnh hưởng bởi các file, module hoặc thành phần thay đổi giữa hai commit. Mục tiêu là chạy đúng vùng rủi ro thay vì chỉ chạy test nằm cạnh file vừa sửa.

Một cách triển khai đơn giản có thể:

1. Lấy danh sách file thay đổi giữa commit cơ sở và commit hiện tại.
2. Phân loại file theo module, package, service hoặc thành phần.
3. Tra cứu quan hệ giữa thành phần thay đổi và test case.
4. Mở rộng đến các phụ thuộc trực tiếp hoặc gián tiếp có liên quan.
5. Bổ sung test quan trọng và suite bắt buộc theo chính sách.
6. Tạo danh sách test đã chọn cùng lý do lựa chọn.
7. Nếu không xác định được phạm vi an toàn, chạy suite rộng hơn hoặc toàn bộ bộ test liên quan.

Ví dụ: thay đổi trong module tính phí đơn hàng có thể ảnh hưởng đến unit test tính tổng, API test tạo đơn, integration test thanh toán và regression test xem chi tiết đơn. Nếu chỉ chạy test trong package tính phí, có thể bỏ sót lỗi ở luồng tích hợp.

### 6.1. Các nguồn dữ liệu cho test impact analysis

| Nguồn | Cách sử dụng | Giới hạn |
|---|---|---|
| Quy tắc file-to-test | Ánh xạ thư mục hoặc module với package/test | Dễ duy trì lúc đầu nhưng có thể bỏ sót phụ thuộc xuyên module |
| Dependency graph | Theo dõi module hoặc thành phần phụ thuộc lẫn nhau | Cần graph chính xác và cập nhật theo kiến trúc |
| Coverage từ lần chạy trước | Liên kết test với các dòng hoặc thành phần đã thực thi | Có thể thiếu đường chạy hiếm hoặc điều kiện runtime khác |
| Code ownership | Chọn test theo vùng do nhóm sở hữu | Quyền sở hữu không đồng nghĩa quan hệ tác động |
| Metadata của test | Liên kết test với feature, component hoặc requirement | Cần quy trình cập nhật metadata |
| Phân tích thay đổi dựa trên lịch sử | Dùng dữ liệu thay đổi và lỗi trước đây để ưu tiên test | Lịch sử không bảo đảm dự đoán đúng thay đổi mới |

Không có một nguồn đơn lẻ nào bảo đảm chọn đủ test trong mọi dự án. Nhiều nhóm kết hợp ánh xạ module, dependency graph, coverage và quy tắc rủi ro.

### 6.2. Ví dụ ánh xạ file với test

Một bảng ánh xạ ban đầu có thể được quản lý trong repository:

~~~yaml
components:
  order-pricing:
    source:
      - "src/main/java/com/acme/orders/pricing/**"
    tests:
      - "com.acme.orders.pricing.**"
      - "com.acme.orders.api.OrderApiTest"
      - "com.acme.payments.integration.OrderPaymentTest"

  identity:
    source:
      - "src/main/java/com/acme/identity/**"
    tests:
      - "com.acme.identity.**"
      - "com.acme.orders.security.**"
~~~

Đây là dữ liệu minh họa cho một công cụ chọn test nội bộ; wildcard và cú pháp cần được bộ chọn của dự án định nghĩa. Khi file thay đổi khớp nhiều component, hợp nhất danh sách test và loại trùng theo định danh ổn định.

Ánh xạ cần bao gồm cả file cấu hình, schema, migration, API contract, shared library và build script. Thay đổi ở những file này có thể ảnh hưởng rộng hơn thay đổi trong một class nghiệp vụ.

### 6.3. Xử lý thay đổi chưa được ánh xạ

Một bộ chọn an toàn cần có quy tắc fallback. Ví dụ:

- Thay đổi trong module đã biết: chạy test được ánh xạ và các test phụ thuộc.
- Thay đổi thư viện dùng chung: chạy test của mọi module phụ thuộc.
- Thay đổi cấu hình build, test framework hoặc pipeline: chạy suite rộng hoặc toàn bộ test liên quan.
- Thay đổi schema hoặc migration: chạy test của các dịch vụ và luồng sử dụng schema.
- File không nhận diện được hoặc thiếu mapping: mở rộng sang regression suite hoặc yêu cầu phân tích bổ sung.
- Không tìm thấy test nào: xác minh đây là thay đổi tài liệu/không ảnh hưởng hay là lỗi mapping trước khi cho phép pipeline bỏ qua.

Không được mặc định rằng “không tìm thấy test liên quan” có nghĩa là “không cần chạy test”. Đây có thể là dấu hiệu metadata chưa đầy đủ.

## 7. Kết hợp nhiều bộ lọc

Một lần chạy có thể kết hợp tên, tag, package, suite và thay đổi. Cần xác định rõ quy tắc kết hợp để không vô tình thu hẹp phạm vi quá mức.

Ví dụ về cách diễn đạt selector:

| Mục đích | Quy tắc chọn |
|---|---|
| Chạy một test cụ thể | Class và method chính xác |
| Chạy smoke toàn hệ thống | Tag smoke trên các package được chỉ định |
| Chạy regression của đơn hàng | Package orders và tag regression |
| Chạy test ảnh hưởng bởi thay đổi | Test từ mapping/dependency graph, cộng test critical |
| Chạy test nhanh trên pull request | Test liên quan thay đổi, cộng smoke, loại test slow nếu chính sách cho phép |
| Chạy release | Release suite và các test bắt buộc, không phụ thuộc vào phạm vi diff |

Cần phân biệt phép hợp (OR) và giao (AND). Chẳng hạn:

- **smoke OR critical:** chọn test có ít nhất một trong hai tag.
- **regression AND NOT slow:** chọn test regression nhưng loại test slow.
- **changed-tests OR critical:** chọn test bị ảnh hưởng hoặc test critical.
- **orders-package AND api-tag:** chọn test API trong miền đơn hàng.

Khi dùng nhiều bộ lọc, hãy ghi lại biểu thức cuối cùng và danh sách kết quả sau discovery. Không chỉ lưu từng tham số riêng vì cách kết hợp của runner có thể làm thay đổi kết quả.

## 8. Quy trình cấu hình lần chạy

Một quy trình chọn test có thể thực hiện theo các bước sau:

### Bước 1: Xác định mục tiêu

Làm rõ đây là chạy cục bộ, pull request, nightly, regression hay release. Xác định câu hỏi chất lượng mà lần chạy cần trả lời và tiêu chí dừng.

### Bước 2: Chọn phương pháp chính

Chọn tên nếu cần chạy một test đã biết; tag hoặc suite nếu cần nhóm theo mục đích; change-based selection nếu cần phản hồi theo diff. Không chọn nhiều cơ chế trùng lặp nếu chưa rõ vai trò từng cơ chế.

### Bước 3: Xác định phạm vi bắt buộc

Bổ sung test critical, smoke, security hoặc các test được quy định phải chạy bất kể thay đổi ở đâu. Quy tắc này nên được quản lý tập trung và có thể kiểm tra.

### Bước 4: Tính toán và kiểm tra danh sách

Thực hiện test discovery hoặc chế độ dry-run/list-tests. Xác nhận số lượng test, các test được chọn, test bị loại và lý do. Kiểm tra danh sách rỗng hoặc thay đổi bất thường so với lần chạy trước.

### Bước 5: Kiểm tra điều kiện thực thi

Xác nhận môi trường, tài khoản, quyền, dữ liệu, runner và phụ thuộc. Selector đúng nhưng môi trường sai vẫn tạo ra kết quả không đáng tin.

### Bước 6: Thực thi và thu thập kết quả

Ghi lại selector, cấu hình, commit, test list, thời gian, trạng thái từng test và bằng chứng. Giữ lịch sử retry và phân biệt FAIL với BLOCKED hoặc NOT RUN.

### Bước 7: Đánh giá phần chưa được chạy

Ghi rõ test không được chọn, test bị bỏ qua, test không được khám phá và phạm vi rủi ro còn lại. Nếu phạm vi chưa đủ, mở rộng suite hoặc yêu cầu chạy regression.

## 9. Chính sách chọn test trong CI/CD

Chính sách chọn test thường khác nhau theo giai đoạn pipeline:

| Giai đoạn | Phạm vi gợi ý | Mục tiêu |
|---|---|---|
| Local development | Test method/class liên quan trực tiếp | Phản hồi nhanh khi sửa mã |
| Pre-commit | Unit test và kiểm tra nhanh | Phát hiện lỗi cơ bản trước commit |
| Pull request | Test impact, smoke, critical và test theo module thay đổi | Đưa ra tín hiệu nhanh cho review |
| Main branch | Regression rộng hơn, integration và các test theo rủi ro | Kiểm tra thay đổi đã hợp nhất |
| Nightly | Full regression hoặc bộ test mở rộng | Phát hiện lỗi tích lũy và phụ thuộc dài hạn |
| Release candidate | Release suite, test bắt buộc và kiểm tra hồi quy | Cung cấp bằng chứng cho quyết định phát hành |

Đây là cách phân tầng tham khảo. Nhóm cần điều chỉnh theo thời gian chạy, mức độ quan trọng và khả năng của hạ tầng. Test critical hoặc yêu cầu pháp lý/chính sách có thể phải chạy ở nhiều giai đoạn, kể cả khi file liên quan không thay đổi.

Ví dụ cấu hình Gradle có thể chọn test theo tên ở dòng lệnh:

~~~bash
./gradlew test --tests "com.acme.orders.OrderApiTest"
~~~

Với JUnit Platform, cấu hình tag có thể được quản lý trong build script:

~~~groovy
tasks.test {
    useJUnitPlatform {
        includeTags("smoke")
    }
}
~~~

Cần lưu ý cấu hình tag áp dụng cho task test tương ứng. Nếu một dự án có nhiều task hoặc nhiều test suite, hãy xác nhận mỗi task có selector và phạm vi riêng đúng như mong đợi. Không để cấu hình cục bộ của developer vô tình trở thành cấu hình CI mặc định.

## 10. Ghi nhận cấu hình để tái lập và truy vết

Mỗi lần chạy nên lưu đủ dữ liệu để một người khác có thể biết chính xác danh sách test được chọn và cách danh sách đó được tạo ra.

Các trường nên lưu:

| Trường | Ý nghĩa |
|---|---|
| Run ID | Định danh lần chạy |
| Commit và base commit | Phiên bản hiện tại và mốc so sánh khi chọn theo thay đổi |
| Selector | Tên, package, tag expression, suite hoặc quy tắc diff |
| Test list | Danh sách test được phát hiện và thực thi |
| Excluded/skipped list | Test bị loại hoặc không chạy và lý do |
| Mapping version | Phiên bản quy tắc file-to-test hoặc dependency graph |
| Runner/framework | Phiên bản công cụ khám phá và thực thi |
| Environment | Môi trường, cấu hình và dữ liệu |
| Execution policy | Worker, shard, timeout, retry và điều kiện dừng |
| Evidence | Báo cáo discovery, log, kết quả và artifact |

Danh sách test thực thi cần được lưu như artifact hoặc metadata của pipeline. Khi selector hoặc mapping thay đổi, có thể so sánh hai danh sách để xác định test nào được thêm, bỏ hoặc thay đổi lý do lựa chọn.

Đối với change-based selection, ghi cả base commit và head commit. Nếu base commit không đúng, danh sách diff có thể thiếu thay đổi đã hợp nhất trước đó hoặc chọn quá nhiều test.

## 11. Đánh giá chất lượng của cơ chế chọn lọc

Không chỉ đo thời gian chạy. Cơ chế chọn test cần được đánh giá về khả năng tìm được lỗi và tránh bỏ sót test liên quan.

Có thể theo dõi:

- **Selection size:** số test được chọn so với tổng test có thể chạy.
- **Execution duration:** thời gian thực thi của danh sách đã chọn.
- **Discovery completeness:** số test dự kiến được khám phá so với số thực tế được runner phát hiện.
- **Mapping coverage:** tỷ lệ file hoặc component có quy tắc ánh xạ đến test.
- **Missed impact:** trường hợp lỗi được phát hiện về sau bởi test không nằm trong danh sách chọn lọc.
- **Fallback rate:** tần suất selector phải mở rộng vì thay đổi không nhận diện được.
- **Selection stability:** mức thay đổi của danh sách test khi diff hoặc metadata tương đương.

Một cơ chế chọn test nhanh nhưng thường xuyên bỏ sót lỗi không phải là tối ưu. Khi có lỗi được phát hiện ở nightly hoặc release mà pull request selection không chạy test liên quan, cần phân tích vì sao mapping, dependency graph hoặc tag không bao phủ thay đổi.

Định kỳ so sánh kết quả của test impact analysis với full regression. Có thể chạy song song hai cách chọn trên một số pull request hoặc chạy full suite theo lịch để đo mức bỏ sót. Kết quả đối chiếu giúp cải thiện mapping và chính sách fallback.

## 12. Các lỗi thường gặp khi chọn test

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Tag sai chính tả hoặc không được quản lý | Test bị bỏ khỏi suite | Khai báo danh sách tag hợp lệ và kiểm tra metadata |
| Selector quá rộng | Pipeline chậm và khó định vị lỗi | Dùng selector rõ ràng, kiểm tra danh sách discovery |
| Selector quá hẹp | Bỏ sót test có liên quan | Bổ sung dependency và test critical |
| Dựa hoàn toàn vào tên file thay đổi | Không phát hiện ảnh hưởng xuyên module | Dùng mapping, dependency graph và coverage |
| Không xử lý file cấu hình/schema | Bỏ sót test do thay đổi hạ tầng hoặc hợp đồng | Ánh xạ các file cross-cutting đến suite rộng |
| Không ghi base commit | Diff không tái lập | Lưu base/head SHA và quy tắc so sánh |
| Không kiểm tra test discovery | Pipeline xanh dù không có test chạy | Chặn danh sách rỗng bất thường và lưu test list |
| Quarantine không thời hạn | Test quan trọng biến mất khỏi tín hiệu CI | Gán chủ sở hữu, hạn xử lý và theo dõi riêng |
| Retry làm che lần FAIL đầu | Kết quả mất tính trung thực | Lưu từng attempt và trạng thái cuối có giải thích |
| Chỉ chạy test chọn lọc trước release | Bỏ sót lỗi ngoài phạm vi diff | Chạy release suite hoặc full regression theo tiêu chí |

Một trường hợp đặc biệt là thay đổi chỉ sửa test code. Thay đổi đó vẫn cần được kiểm tra: test mới có được discovery không, selector có chọn nó không, assertion có thực sự xác minh hành vi và fixture có làm ảnh hưởng test khác không. Không mặc định rằng thay đổi trong thư mục test không cần chạy kiểm thử.

## 13. Ví dụ: chọn test cho một pull request

Giả sử pull request thay đổi ba khu vực:

~~~text
src/main/java/com/acme/orders/pricing/OrderPricingService.java
src/main/java/com/acme/orders/api/OrderController.java
src/main/resources/db/migration/V18__order_discount.sql
~~~

Quy tắc mapping cho biết:

- OrderPricingService liên quan đến unit test tính giá, API test tạo đơn và regression test tính chiết khấu.
- OrderController liên quan đến API test tạo, xem và cập nhật đơn.
- Migration liên quan đến database integration test và các luồng sử dụng schema đơn hàng.
- Test critical của quy trình đặt hàng luôn được chạy trong pull request.

Danh sách lựa chọn có thể được tổng hợp:

| Nhóm | Lý do | Phạm vi |
|---|---|---|
| Unit pricing | Thay đổi trực tiếp service tính giá | Test của OrderPricingService |
| Order API | Thay đổi controller | Test tạo, xem và cập nhật đơn |
| Database integration | Thay đổi migration | Test schema và truy vấn liên quan |
| Critical order flow | Chính sách bắt buộc | Test luồng đặt hàng quan trọng |
| Smoke | Chính sách phản hồi nhanh | Test đại diện của các luồng chính |

Sau khi hợp nhất danh sách và loại trùng, runner thực hiện discovery. Nếu không phát hiện được database integration test dù migration đã thay đổi, pipeline phải báo lỗi mapping hoặc kích hoạt fallback. Không nên âm thầm tiếp tục với unit test và API test rồi kết luận phạm vi đã đầy đủ.

Khi các test được chạy, báo cáo cần cho biết mỗi test được chọn vì file nào, mapping nào và chính sách bắt buộc nào. Nếu một test FAIL, người điều tra có thể xem lại lý do nó nằm trong phạm vi và mở bằng chứng tương ứng.

## 14. Checklist trước khi chạy

~~~markdown
# Run selection checklist

## Thông tin lần chạy
- Run ID:
- Mục đích: local / pull request / nightly / release
- Commit hiện tại:
- Base commit:
- Runner và phiên bản:

## Selector
- [ ] Đã xác định chọn theo tên, tag, suite, package hay thay đổi
- [ ] Tag expression hoặc pattern đã được kiểm tra
- [ ] Suite có mục tiêu và phạm vi rõ ràng
- [ ] Test critical và test bắt buộc đã được bổ sung
- [ ] Quy tắc file-to-test hoặc dependency graph đúng phiên bản

## Discovery
- [ ] Danh sách test được phát hiện đã được lưu
- [ ] Số lượng test nằm trong ngưỡng dự kiến
- [ ] Không có test bị bỏ sót hoặc chạy trùng ngoài chủ đích
- [ ] File không nhận diện được đã được xử lý theo fallback
- [ ] Test bị loại hoặc quarantine có lý do và chủ sở hữu

## Thực thi và báo cáo
- [ ] Môi trường, tài khoản, quyền và dữ liệu sẵn sàng
- [ ] Timeout, worker, shard và retry được cấu hình rõ
- [ ] Test list thực thi được lưu cùng Run ID
- [ ] Lịch sử từng attempt được giữ lại
- [ ] FAIL, BLOCKED, NOT RUN và SKIPPED được phân biệt
- [ ] Phần phạm vi chưa kiểm chứng được nêu rõ
~~~

Checklist cần được điều chỉnh theo framework và loại pipeline. Mục tiêu là bảo đảm lần chạy có thể tái lập và người đọc hiểu phạm vi thực sự đã được kiểm tra.

## 15. Nguyên tắc vận hành lâu dài

Chọn test bằng tên phù hợp cho thao tác cục bộ và điều tra cụ thể. Tag giúp phân loại test theo thuộc tính ổn định. Suite hoặc nhóm thể hiện mục đích chạy. Chọn theo thay đổi giúp giảm thời gian phản hồi, nhưng cần mapping, dependency và fallback được bảo trì.

Một chính sách vận hành bền vững thường kết hợp các cách này: dùng test impact để chọn phần liên quan, bổ sung test critical và smoke theo quy định, chạy regression rộng hơn trên nhánh chính hoặc theo lịch, và chạy release suite trước quyết định phát hành. Mỗi lần chạy lưu selector, test list, commit, mapping version và kết quả discovery để có thể giải thích và tái lập.

Chuỗi kiểm soát cần giữ là: **mục tiêu lần chạy → selector và quy tắc → danh sách test được khám phá → danh sách thực thi → kết quả và bằng chứng → đánh giá phần chưa được kiểm chứng**. Khi chuỗi này rõ ràng, nhóm có thể tăng tốc phản hồi mà vẫn duy trì khả năng truy vết và kiểm soát rủi ro.

