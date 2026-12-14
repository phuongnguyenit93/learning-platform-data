# Giới hạn của công cụ khi yêu cầu, oracle hoặc phạm vi đã sai

## 1. Công cụ có thể kiểm tra rất chính xác một điều sai

Một nhóm tự động hóa kiểm thử chức năng tính thuế. Ticket ghi thuế suất 8%, nhưng chính sách đã được phê duyệt và có hiệu lực là 10%. Test automation dùng expected value 8%, gọi API tính hóa đơn rồi so sánh kết quả. API trả đúng 8% theo code hiện tại. Pipeline xanh, tất cả test đều PASS.

Nhóm vừa tự động hóa thành công một kết luận sai. Công cụ đã làm đúng điều được yêu cầu: gửi input, nhận response và so sánh với expected value. Nó không biết ticket đã lỗi thời, không tự xác định chính sách thuế nào có thẩm quyền và không thể suy ra rằng 10% mới là quy tắc đúng nếu không có nguồn thông tin đó.

Đây là giới hạn nền tảng của công cụ kiểm thử:

- Công cụ có thể thực thi test nhanh, lặp lại và nhất quán.
- Công cụ có thể so sánh actual với expected, phát hiện sai khác và thu thập evidence.
- Công cụ có thể phân tích mã, giao diện, log, hiệu năng hoặc cấu hình theo quy tắc đã thiết lập.
- Nhưng công cụ không tự bảo đảm requirement đúng, oracle đúng, phạm vi đầy đủ hoặc kết luận phù hợp với nhu cầu kinh doanh.

**Công cụ kiểm thử (testing tool)** hỗ trợ một hoặc nhiều hoạt động như thiết kế, quản lý, chuẩn bị dữ liệu, thực thi, quan sát, phân tích hoặc báo cáo kiểm thử. Công cụ tăng năng lực thực hiện; chất lượng kết luận vẫn phụ thuộc vào test basis, oracle, phạm vi, dữ liệu, cấu hình và phán đoán của con người.

Một pipeline xanh chỉ chứng minh rằng các kiểm tra đã cấu hình đạt kết quả theo điều kiện và tiêu chí đã cung cấp. Nó không tự chứng minh rằng phần mềm đáp ứng mọi nhu cầu đúng đắn.

Trong module **VALIDATION_TESTING_FUNDAMENTALS**, người học xây dựng nền tảng kiểm thử từ phân biệt error, defect và failure đến verification, validation, cấp độ và loại kiểm thử; biết thiết kế test case, chuẩn bị dữ liệu/môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá coverage theo rủi ro. Bài học thuộc chương **Công cụ và tích hợp**, tập trung vào giới hạn của công cụ khi yêu cầu, oracle hoặc phạm vi kiểm thử đã sai.

Sau bài học, bạn có thể:

- Phân biệt khả năng thực thi của công cụ với tính đúng đắn của căn cứ kiểm thử.
- Giải thích vì sao automation có thể kiểm tra chính xác một expected result sai.
- Nhận diện yêu cầu mơ hồ, mâu thuẫn hoặc lỗi thời trước khi viết test.
- Phân biệt false positive và false negative trong kết quả kiểm thử.
- Thiết kế oracle có nguồn, phiên bản và mức độc lập phù hợp.
- Tổ chức domain review để xác minh quy tắc và expected result.
- Đánh giá coverage gap và rủi ro mà công cụ không thể tự loại bỏ.
- Kết hợp tự động hóa với phán đoán của con người và quyết định có thẩm quyền.

## 2. Công cụ kiểm tra điều đã được mô tả, không tự xác nhận mô tả đúng

Một test tự động thường thực hiện chuỗi:

1. Chuẩn bị môi trường và dữ liệu.
2. Gửi stimulus hoặc thực hiện hành động.
3. Quan sát actual result.
4. So sánh với expected result hoặc một thuộc tính đã định nghĩa.
5. Ghi PASS, FAIL, ERROR hoặc trạng thái tương ứng.

Các bước có thể hoàn toàn chính xác về kỹ thuật nhưng vẫn không trả lời đúng câu hỏi nghiệp vụ nếu test basis sai.

### 2.1. Ba lớp cần phân biệt

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Test basis** | Điều gì được yêu cầu hoặc cần xác minh? | Chính sách thuế được phê duyệt quy định 10% |
| **Oracle/expected result** | Dựa vào đâu để kết luận đúng/sai? | Hóa đơn có thuế bằng 10% trên taxable amount theo policy V4 |
| **Tool execution** | Công cụ đã thực hiện và so sánh như thế nào? | API test gửi request rồi assert tax amount |

Nếu test basis sai, expected result có thể sai. Nếu oracle sai, tool có thể báo PASS cho behavior sai hoặc FAIL cho behavior đúng. Nếu phạm vi sai, test có thể không chạy tới tình huống quan trọng.

### 2.2. Tự động hóa một quy tắc sai

~~~python
def calculate_tax(amount):
    return amount * 0.08

def test_tax():
    amount = 1_000_000
    expected = 80_000
    assert calculate_tax(amount) == expected
~~~

Test PASS. Nhưng nếu policy có hiệu lực là 10%, kết quả đúng phải là 100.000. Test đã xác minh implementation khớp với expected được viết trong test; nó chưa xác minh expected có đúng theo chính sách hay không.

Một cách tốt hơn là truy nguyên expected về policy có thẩm quyền và dùng phép tính độc lập:

~~~python
from decimal import Decimal

def test_tax_against_approved_policy():
    taxable_amount = Decimal("1000000")
    approved_rate = Decimal("0.10")
    expected_tax = taxable_amount * approved_rate
    actual_tax = tax_service.calculate(taxable_amount)
    assert actual_tax == expected_tax
~~~

Đoạn mã chỉ minh họa cách tách nguồn expected khỏi implementation. Trong dự án thật, policy version, rounding, miễn giảm, loại giao dịch và đơn vị tiền phải được xác định. Nếu approved_rate cũng được nạp từ cùng nguồn dữ liệu sai với production, nguy cơ common-mode failure vẫn tồn tại.

### 2.3. Automation khuếch đại cả chất lượng lẫn sai lầm

Khi một test sai được chạy thủ công, tác động có thể giới hạn ở một lần kiểm tra. Khi test sai được đưa vào CI:

- Nó có thể chạy hàng trăm lần và tạo cảm giác tin cậy.
- Nó có thể chặn thay đổi đúng vì expected sai.
- Nó có thể cho phép defect đi qua vì assertion yếu.
- Nó có thể trở thành cơ sở cho dashboard, release gate hoặc báo cáo quản lý.

Vì vậy, càng tự động hóa rộng thì càng cần quản lý nguồn requirement, oracle, test data và review thay đổi.

## 3. Yêu cầu mơ hồ làm cho kết quả PASS/FAIL mất căn cứ

Một công cụ cần tiêu chí đủ rõ để thực thi hoặc so sánh. Nếu requirement có nhiều cách hiểu hợp lý, test writer có thể chọn một cách hiểu mà không nhận ra còn cách khác.

### 3.1. Ví dụ: “được hủy trong vòng 30 ngày”

Câu “khách được hủy trong vòng 30 ngày” chưa trả lời:

- 30 ngày tính từ ngày đặt, ngày thanh toán hay ngày giao?
- Ngày thứ 30 có được tính không?
- Tính theo 30 × 24 giờ hay theo ngày lịch?
- Timezone nào được dùng?
- Ngày nghỉ hoặc thời gian hệ thống gián đoạn có được loại trừ?
- Có ngoại lệ theo loại sản phẩm hoặc trạng thái không?

Tester có thể viết:

~~~python
assert cancellation_allowed(order_age_days=30) is True
~~~

Nhưng nếu policy thật quy định “trước thời điểm đủ 30 × 24 giờ”, kết quả đúng tại đúng mốc có thể là False. Cả test và code có thể nhất quán mà vẫn không có căn cứ chung.

### 3.2. Các dấu hiệu requirement chưa đủ rõ

- Dùng từ định tính: nhanh, hợp lý, gần đây, thường xuyên, an toàn.
- Không định nghĩa ranh giới: tối đa, ít nhất, trong vòng, trước ngày.
- Thiếu đơn vị hoặc timezone.
- Không nói trạng thái đầu vào hoặc actor.
- Có hai tài liệu quy định khác nhau.
- Không ghi phiên bản hoặc ngày hiệu lực.
- Mô tả hành vi nhưng không xác định ngoại lệ.
- Acceptance criteria chỉ nêu happy path.

### 3.3. Làm rõ trước khi biến thành assertion

Một quy trình thực tế:

1. Trích câu yêu cầu và xác định thuật ngữ có thể hiểu nhiều cách.
2. Tạo ví dụ ở trường hợp thông thường, biên và ngoại lệ.
3. Ghi các cách hiểu khác nhau và tác động của từng cách.
4. Hỏi domain owner hoặc người có thẩm quyền quyết định.
5. Ghi quyết định, nguồn, phiên bản và ngày hiệu lực.
6. Cập nhật test condition, oracle và dữ liệu.
7. Lưu liên kết giữa test và requirement đã làm rõ.

Không tự chọn một cách hiểu chỉ vì cách đó dễ viết code hoặc dễ tự động hóa.

## 4. False positive và false negative

Kết quả của công cụ có thể sai lệch theo hai hướng. Trong ngữ cảnh kiểm thử chức năng:

- **False positive (dương tính giả):** công cụ/test báo có lỗi hoặc FAIL trong khi behavior thực tế đáp ứng requirement đã được xác nhận.
- **False negative (âm tính giả):** công cụ/test báo PASS hoặc không phát hiện vấn đề trong khi có defect liên quan.

Quy ước thuật ngữ có thể khác trong một số lĩnh vực như security scanning hoặc thống kê; luôn đọc định nghĩa của metric/tool đang dùng.

### 4.1. Ví dụ false positive

Requirement đã được xác nhận rằng tên hiển thị có thể chứa dấu tiếng Việt. Test dùng assertion chỉ chấp nhận ASCII:

~~~python
assert display_name.isascii()
~~~

Người dùng nhập “Nguyễn An”; sản phẩm lưu và hiển thị đúng theo requirement, nhưng test FAIL. Đây là false positive do oracle/assertion sai.

Các nguyên nhân thường gặp:

- Expected value lỗi thời.
- Test dùng dữ liệu không đúng trạng thái ban đầu.
- Assertion kiểm tra chi tiết không thuộc contract.
- Môi trường hoặc dependency không đáp ứng precondition.
- Tool scanner đánh dấu một pattern hợp lệ là lỗi.
- Test bị flaky do timing hoặc dữ liệu dùng chung.

### 4.2. Ví dụ false negative

API tạo đơn trả HTTP 201 như mong đợi. Test chỉ kiểm tra status code:

~~~python
assert response.status_code == 201
~~~

Nhưng order total bị tính sai, payment record bị tạo hai lần hoặc dữ liệu không được commit. Test PASS dù defect tồn tại. Assertion yếu đã tạo false negative.

Các nguyên nhân thường gặp:

- Expected result quá rộng hoặc không đủ chi tiết.
- Chỉ kiểm tra status code, không kiểm tra state và side effect.
- Thiếu phân vùng, biên hoặc trạng thái rủi ro cao.
- Scope test không bao gồm dependency quan trọng.
- Scanner không có rule cho loại defect cần tìm.
- Test data không kích hoạt nhánh có lỗi.

### 4.3. Bảng phân biệt

| Tình huống thực tế | Kết quả công cụ | Diễn giải |
| --- | --- | --- |
| Sản phẩm đúng theo requirement | FAIL | False positive |
| Sản phẩm có defect trong phạm vi test | PASS | False negative |
| Sản phẩm đúng, test PASS | PASS | Kết quả phù hợp |
| Sản phẩm sai, test FAIL | FAIL | Test phát hiện đúng vấn đề |

Không thể xác định false positive/negative chỉ bằng màu xanh/đỏ. Cần một căn cứ độc lập để biết behavior thực tế có đúng hay không.

## 5. Oracle là giới hạn quan trọng của công cụ

**Test oracle** là căn cứ hoặc cơ chế xác định actual result có đáp ứng yêu cầu hay không. Oracle có thể là:

- Requirement/acceptance criteria đã được xác nhận.
- Chính sách nghiệp vụ hoặc hợp đồng có thẩm quyền.
- Phép tính độc lập hoặc reference model.
- Golden data đã được review.
- Invariant/property phải luôn đúng.
- Kết quả của hệ thống độc lập có thẩm quyền.
- Đánh giá của chuyên gia/người dùng theo tiêu chí rõ.

Một tool assertion chỉ thực thi oracle mà người viết đã cung cấp. Nếu oracle sai, việc chạy nhanh và nhất quán không làm nó đúng.

### 5.1. Dấu hiệu oracle yếu

- Expected được tạo bằng chính function đang kiểm thử.
- Expected sao chép cùng công thức hoặc cùng bảng dữ liệu chưa xác minh.
- Chỉ kiểm tra response code mà không kiểm tra nội dung cần thiết.
- Dùng snapshot cũ mà không xác định version.
- Không xác định đơn vị, precision, rounding hoặc timezone.
- Chỉ kiểm tra “không crash” dù requirement đòi kết quả nghiệp vụ chính xác.
- Dùng AI-generated expected mà không có nguồn hoặc review.

### 5.2. Thiết kế oracle có thể truy nguyên

Với mỗi expected result quan trọng, ghi:

| Thành phần | Nội dung cần xác định |
| --- | --- |
| Source | Requirement, policy, contract hoặc reference nào? |
| Authority | Ai có thẩm quyền xác nhận nguồn đó? |
| Version/effective date | Phiên bản và thời điểm áp dụng? |
| Input domain | Oracle đúng trong phạm vi input nào? |
| Assumptions | Có giả định hoặc ngoại lệ nào? |
| Calculation/decision | Công thức, bảng quyết định hoặc rule nào? |
| Precision/units | Đơn vị, rounding, timezone? |
| Review evidence | Ai đã review và bằng chứng nào? |

### 5.3. Giảm common-mode failure

Nếu production và oracle dùng chung một nguồn sai, chúng có thể đồng ý với nhau nhưng cùng sai. Có thể tăng độc lập bằng cách:

- Dùng policy được domain owner phê duyệt thay vì sao chép implementation.
- Tính tay một số known-answer cases.
- Xây reference model đơn giản theo cách biểu diễn khác.
- Đối chiếu với bảng chuẩn đã được kiểm chứng.
- Nhờ người review độc lập kiểm tra công thức và biên.
- Kiểm tra invariant bổ sung ngoài expected value cụ thể.

Không có một kỹ thuật nào bảo đảm oracle tuyệt đối đúng. Mục tiêu là giảm nguy cơ cùng mắc một lỗi và làm nguồn kết luận có thể kiểm tra lại.

## 6. Worked example: tự động hóa đúng phép so sánh nhưng sai chính sách

Giả sử một hệ thống tính thuế trên taxable amount. Policy V4 đã được phê duyệt quy định thuế suất 10%. Một test cũ vẫn giữ policy V3 với 8%.

### 6.1. Test hiện tại

~~~python
def test_invoice_tax():
    taxable_amount = 1_000_000
    expected_tax = 80_000  # Expected từ policy cũ
    result = invoice_api.calculate_tax(taxable_amount)
    assert result["tax"] == expected_tax
~~~

API hiện cũng trả 80.000 vì implementation chưa được cập nhật. Test PASS, nhưng hệ thống vi phạm policy V4.

### 6.2. Xác minh căn cứ

Trước khi sửa assertion, nhóm cần:

1. Xác minh policy V4 có hiệu lực cho loại giao dịch và ngày test.
2. Xác nhận taxable amount là 1.000.000 VND theo quy tắc khấu trừ.
3. Làm rõ rounding và các miễn giảm có liên quan.
4. Tính expected độc lập: 1.000.000 × 10% = 100.000 VND.
5. Domain owner review expected.
6. Cập nhật test data, policy fixture và test version.

### 6.3. Test sau khi oracle được xác minh

~~~python
from decimal import Decimal

def test_invoice_tax_policy_v4():
    taxable_amount = Decimal("1000000")
    approved_rate = Decimal("0.10")
    expected_tax = taxable_amount * approved_rate
    result = invoice_api.calculate_tax(
        amount=str(taxable_amount),
        policy_version="V4",
    )
    assert Decimal(result["tax"]) == expected_tax
    assert result["policy_version"] == "V4"
~~~

Đoạn mã minh họa việc liên kết test với policy version. Trong hệ thống thật, cần kiểm tra API có cho phép chỉ định policy version hay version được quyết định theo ngày/tenant; không được thêm tham số không có trong contract chỉ để làm test tiện hơn.

### 6.4. Bằng chứng cần giữ

- Link policy V4 và ngày hiệu lực.
- Review/approval của domain owner.
- Test case ID và version.
- Input, taxable amount và trạng thái miễn giảm.
- Expected calculation.
- Build, config và actual response.
- Kết quả test trước/sau cập nhật.

Điểm quan trọng: sửa test để phù hợp với policy đã xác nhận, không sửa expected chỉ vì implementation hiện tại trả về giá trị khác.

## 7. Worked example: yêu cầu mơ hồ và oracle chưa thể xác định

Requirement: “Hệ thống khóa tài khoản sau nhiều lần đăng nhập sai.”

Các câu hỏi chưa rõ:

- “Nhiều lần” là 3, 5 hay 10?
- Đếm theo user, IP, thiết bị hay kết hợp?
- Cửa sổ thời gian là bao lâu?
- Lần đăng nhập thành công có reset bộ đếm không?
- Tài khoản bị khóa bao lâu?
- Admin có thể mở khóa không?
- Hành vi khác nhau giữa password login và SSO không?

Một tester có thể viết test:

~~~text
Given account ACTIVE
When nhập sai mật khẩu 5 lần
Then account becomes LOCKED
~~~

Test có thể chạy ổn định, nhưng số 5 là giả định của tester nếu chưa có nguồn xác nhận. Một nhóm khác có thể viết 3 lần. Hai test đều deterministic nhưng không có oracle thống nhất.

### 7.1. Làm rõ thành rule có thể kiểm tra

Ví dụ sau khi domain/security owner quyết định:

- Tối đa 5 lần sai trong cửa sổ 15 phút theo account.
- Lần sai thứ 5 kích hoạt khóa tạm thời 30 phút.
- Đăng nhập thành công trước khi đủ 5 lần reset bộ đếm.
- Admin có quyền mở khóa theo audit policy.

Sau đó mới thiết kế phân vùng và biên:

| Số lần sai trong cửa sổ | Expected |
| ---: | --- |
| 4 | Tài khoản chưa bị khóa bởi rule này |
| 5 | Tài khoản chuyển sang LOCKED_TEMPORARY |
| 6 | Tài khoản vẫn bị khóa; xử lý theo policy |

Test bổ sung cần kiểm tra cửa sổ thời gian, nhiều IP, concurrent requests, reset counter và audit. Công cụ thực thi các scenario; domain/security owner xác nhận rule và trade-off giữa bảo mật với trải nghiệm người dùng.

### 7.2. Khi chưa có quyết định

Nếu owner chưa làm rõ requirement:

- Đánh dấu oracle chưa xác định hoặc test INCONCLUSIVE/BLOCKED theo quy ước.
- Ghi các cách hiểu và tác động.
- Không tự chọn một ngưỡng rồi tuyên bố đã xác minh requirement.
- Không dùng PASS của test theo giả định làm bằng chứng release cho rule chưa được duyệt.

## 8. Công cụ phân tích và scanner cũng có giới hạn

Static analysis, security scanner, accessibility checker và performance profiler có thể tìm ra tín hiệu hữu ích. Nhưng chúng dựa trên rule, model, heuristic, dữ liệu quan sát hoặc phạm vi cấu hình.

### 8.1. Static analysis

Có thể phát hiện:

- Pattern code đáng ngờ.
- Null dereference có khả năng xảy ra.
- API deprecated.
- Một số lỗi kiểu dữ liệu hoặc resource leak.

Giới hạn:

- Không biết toàn bộ ý nghĩa nghiệp vụ.
- Có thể báo pattern an toàn là lỗi.
- Có thể bỏ sót lỗi phụ thuộc runtime, dữ liệu hoặc concurrency.
- Kết quả phụ thuộc rule set, language support và cấu hình.

### 8.2. Security scanner

Có thể tìm:

- Dependency có CVE đã biết.
- Secret pattern bị lộ.
- Một số cấu hình không an toàn.
- Lỗ hổng web phổ biến theo rule.

Giới hạn:

- Không chứng minh hệ thống an toàn trước mọi tấn công.
- Có thể không biết context của endpoint hoặc quyền thực tế.
- Có thể bỏ sót logic authorization sai.
- Kết quả phụ thuộc database vulnerability, rule version và cách scan.

Một scanner báo “không phát hiện critical vulnerability” không đồng nghĩa “không có lỗ hổng critical”.

### 8.3. Coverage tool

Coverage tool có thể đo dòng, nhánh hoặc function đã được thực thi. Nó không tự đánh giá:

- Assertion có đúng không.
- Expected result có hợp lệ không.
- Requirement nào bị bỏ sót.
- Test data có đại diện không.
- Một nhánh có được kiểm tra với oracle đủ mạnh không.

100% line coverage vẫn có thể có test không phát hiện defect nếu assertion yếu hoặc expected sai.

### 8.4. AI-assisted testing

AI có thể gợi ý test case, sinh dữ liệu, tóm tắt log hoặc đề xuất nguyên nhân. Nhưng output có thể:

- Bỏ sót điều kiện domain.
- Bịa expected result hoặc giả định.
- Sinh test trùng lặp.
- Tạo dữ liệu không nhất quán.
- Diễn giải sai log hoặc ngữ cảnh.

Kết quả AI cần được kiểm tra với requirement, oracle và domain knowledge. Không coi test do AI sinh là đã được xác minh chỉ vì code chạy được.

## 9. Công cụ không thể tự quyết định phạm vi đúng

Scope xác định những requirement, component, dữ liệu, trạng thái, môi trường và loại rủi ro nào thuộc hoạt động kiểm thử. Công cụ chỉ thực thi phần được đưa vào scope.

### 9.1. Scope thiếu tạo ra coverage giả

Ví dụ một hệ thống phân quyền chỉ kiểm thử:

- Admin xem dữ liệu tenant của mình.
- Staff xem dữ liệu tenant của mình.

Nhưng không có test cho:

- Staff tenant A truy cập tenant B.
- Admin tenant A truy cập tenant B khi không có cross-tenant permission.
- Tài nguyên không có owner.
- API export hoặc endpoint phụ.

Dashboard có thể báo 100% test đã chọn PASS, nhưng scope chưa bao gồm các ranh giới quan trọng.

### 9.2. Công cụ không biết điều gì chưa được mô hình hóa

Coverage report chỉ đo trên source/test model mà tool nhận diện. Nếu requirement “không truy cập chéo tenant” không được đưa vào traceability hoặc test design, tool không thể tự phát hiện rằng nhóm đã bỏ sót yêu cầu đó.

### 9.3. Scope cần được review theo risk và change impact

Trước khi chốt scope:

- Liệt kê requirement và acceptance criteria.
- Xác định component, interface và dependency thay đổi.
- Xác định actor, role, tenant và data ownership.
- Xem xét boundary, state transition và failure modes.
- Đánh giá non-functional risks.
- Xác định điều kiện ngoài scope và lý do.
- Ghi rõ phần chưa kiểm tra và người chấp nhận residual risk.

Không nên dùng “tool coverage 100%” thay cho review scope.

## 10. Vai trò của domain review và con người

Con người không thay thế công cụ ở mọi hoạt động. Công cụ phù hợp với việc lặp lại, so sánh chính xác và thu thập dữ liệu quy mô lớn. Con người cần đảm nhiệm những quyết định đòi hỏi hiểu ngữ cảnh, giá trị nghiệp vụ và trách nhiệm.

### 10.1. Ai cần tham gia?

| Vai trò | Đóng góp |
| --- | --- |
| Product/domain owner | Xác nhận quy tắc nghiệp vụ, ngoại lệ và ưu tiên |
| Business analyst | Làm rõ requirement, thuật ngữ, acceptance criteria |
| Developer/architect | Giải thích implementation, boundary và failure modes |
| Tester/QA | Thiết kế test, oracle, dữ liệu, scope và phân tích evidence |
| Security/privacy specialist | Review threat, permission, data handling và control |
| Operations/SRE | Cung cấp điều kiện vận hành, monitoring và recovery |
| Release/risk owner | Quyết định chấp nhận residual risk theo thẩm quyền |

Một người có thể đảm nhiệm nhiều vai trò trong nhóm nhỏ, nhưng trách nhiệm xác nhận quy tắc và chấp nhận rủi ro cần được chỉ rõ.

### 10.2. Những câu hỏi cần con người phán đoán

- Requirement có phản ánh nhu cầu thật và quy định có thẩm quyền không?
- Hành vi nào là đúng trong tình huống chưa được mô tả?
- Một khác biệt là defect hay thay đổi có chủ đích?
- Mức impact và exposure có chấp nhận được không?
- Mẫu dữ liệu có đại diện cho nhóm người dùng quan trọng không?
- Scanner finding là exploitable vulnerability hay false positive?
- Bằng chứng hiện có đủ để đưa ra quyết định release nào?

### 10.3. Human judgment phải có dấu vết

Không nên dùng “đã review bằng mắt” làm bằng chứng mơ hồ. Ghi:

- Người review và vai trò.
- Tài liệu hoặc dữ liệu đã xem.
- Câu hỏi/giả định đã được giải quyết.
- Quyết định và rationale.
- Ngày, phiên bản và phạm vi áp dụng.

Với quyết định quan trọng, nên có review độc lập hoặc phê duyệt theo governance.

## 11. Kết hợp công cụ với review oracle

Một quy trình hữu ích là đặt điểm kiểm soát trước khi tự động hóa và trước khi dùng kết quả làm gate.

### 11.1. Quy trình xác minh oracle

1. Xác định requirement hoặc policy nguồn.
2. Kiểm tra owner, version và effective date.
3. Làm rõ thuật ngữ, điều kiện và ngoại lệ.
4. Tạo ví dụ thông thường và ví dụ biên.
5. Tính expected độc lập hoặc tạo decision table.
6. Nhờ domain owner review.
7. Kiểm tra test không gọi lại implementation để tạo expected.
8. Review assertion có bao phủ outcome và side effect cần thiết.
9. Version hóa oracle/test data.
10. Khi policy đổi, review lại expected và các test bị ảnh hưởng.

### 11.2. Ví dụ oracle cho API tạo đơn

Không nên chỉ viết:

~~~python
assert response.status_code == 201
~~~

Nếu contract yêu cầu tạo đơn và giữ tồn kho đúng, có thể kiểm tra thêm:

~~~python
assert response.status_code == 201
assert response.json()["order_id"] is not None
assert order_repository.get(order_id).status == "PENDING_PAYMENT"
assert inventory_repository.available(sku) == initial_stock - quantity
assert payment_repository.count_for_order(order_id) == 0
~~~

Đoạn mã là pseudocode. Trong thực tế, điểm quan sát phải tuân theo transaction consistency, authorization và test architecture. Không đọc trạng thái qua một đường truy cập khác mà chưa hiểu commit/replication timing.

### 11.3. Kiểm tra cả positive và negative behavior

Với quyền truy cập:

- Actor có quyền truy cập resource hợp lệ: cho phép.
- Actor không có quyền: từ chối.
- Actor có role nhưng khác tenant: từ chối theo policy.
- Token hết hạn: từ chối và không lộ dữ liệu.

Chỉ kiểm tra trường hợp được phép có thể tạo false negative cho lỗi authorization.

## 12. Quản lý false positives và false negatives trong workflow

### 12.1. Khi tool báo FAIL

Trước khi mở defect:

1. Xác nhận build và môi trường.
2. Kiểm tra test data và initial state.
3. Kiểm tra requirement/oracle version.
4. Tái hiện bằng cách độc lập nếu có thể.
5. So sánh actual với policy/contract đã được xác nhận.
6. Phân loại product defect, test defect, environment issue hoặc oracle issue.

Không đóng một failure là false positive chỉ vì developer không tái hiện được ngay. Cần evidence và điều kiện tái hiện.

### 12.2. Khi tool báo PASS

PASS vẫn cần xem xét:

- Assertion có kiểm tra behavior thực sự cần thiết không?
- Có bỏ sót side effect hoặc state transition không?
- Test data có kích hoạt đúng nhánh không?
- Scope có chứa risk/actor/partition liên quan không?
- Expected có nguồn độc lập không?
- Có test nào bị skip/quarantine hoặc retry không?

PASS không miễn trừ review chất lượng test.

### 12.3. Ghi nhận false positive/negative

Nên lưu:

- Tool/rule/test ID và version.
- Finding hoặc behavior quan sát.
- Căn cứ xác định false positive/negative.
- Người review và quyết định.
- Điều chỉnh rule/oracle/test.
- Ảnh hưởng tới kết quả lịch sử nếu cần.

Nếu scanner finding được suppress, cần rationale, scope, owner và ngày xem lại. Không suppress hàng loạt để làm sạch dashboard.

## 13. Đánh giá công cụ theo rủi ro và mục đích

Không có một tool duy nhất có thể xác minh mọi loại chất lượng.

| Mục đích | Công cụ có thể hỗ trợ | Điều con người cần xác minh |
| --- | --- | --- |
| Functional automation | Chạy test, assertion, report | Requirement, oracle, test data và scope |
| Test management | Traceability, coverage, workflow | Mapping requirement có đúng và đầy đủ không |
| Code coverage | Line/branch/function execution | Assertion và behavior có giá trị không |
| Static analysis | Pattern code và một số defect | Finding có đúng ngữ cảnh và mức impact không |
| Security scanning | Dependency, secret, cấu hình, pattern lỗ hổng | Exploitability, threat model và logic authorization |
| Performance testing | Latency, throughput, resource metrics | Workload đại diện, SLO và điều kiện môi trường |
| AI-assisted test generation | Gợi ý scenario, code và data | Tính đúng của rule, tính mới, trùng lặp và oracle |
| Monitoring/observability | Phát hiện anomaly sau deploy | Alert có bao phủ failure mode và có action phù hợp không |

### 13.1. Chọn tool theo câu hỏi cần trả lời

Trước khi mua hoặc tích hợp tool, xác định:

- Câu hỏi kiểm thử cụ thể.
- Test level/type và phạm vi.
- Nguồn dữ liệu tool cần truy cập.
- Khả năng false positive/negative.
- Khả năng tích hợp với pipeline và defect workflow.
- Bảo mật, quyền và retention.
- Chi phí vận hành, bảo trì rule và triage.
- Giới hạn đã biết và bằng chứng cần có từ con người.

Đừng chọn công cụ chỉ vì nó tạo dashboard đẹp hoặc có nhiều tính năng.

## 14. Safeguards: các điểm kiểm soát để tránh tin mù quáng vào tool

### 14.1. Trước khi viết automation

- Requirement có owner và version.
- Thuật ngữ, boundary và ngoại lệ đã được làm rõ.
- Test objective và scope được review.
- Oracle có nguồn và expected độc lập phù hợp.
- Dữ liệu và môi trường tạo được trạng thái cần thiết.

### 14.2. Trước khi đưa test vào release gate

- Assertion kiểm tra outcome quan trọng và side effect liên quan.
- Có positive, negative và boundary tests phù hợp.
- Test ổn định và không che failure bằng rerun.
- Coverage gap được hiển thị.
- Test có owner và quy trình cập nhật.
- Kết quả liên kết với build, config và evidence.

### 14.3. Khi sử dụng scanner hoặc AI

- Rule/model version được ghi.
- Finding có quy trình triage.
- Suppression có lý do, owner và hạn xem lại.
- Kết quả quan trọng được review độc lập.
- Không coi “không tìm thấy” là “không tồn tại”.
- Không đưa secret hoặc dữ liệu nhạy cảm vào tool ngoài policy.

### 14.4. Khi thay đổi requirement hoặc policy

- Xác định test và oracle bị ảnh hưởng.
- Review golden data và reference model.
- Cập nhật version/effective date.
- Chạy regression phù hợp.
- Lưu lý do thay đổi expected.
- Không âm thầm sửa expected chỉ để pipeline xanh.

## 15. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
| --- | --- | --- |
| Pipeline xanh nên kết luận sản phẩm đúng | Automation có thể kiểm tra expected sai | Truy nguyên requirement và oracle |
| Expected lấy từ chính function đang test | Cùng defect ở cả actual và expected | Dùng nguồn độc lập và known-answer cases |
| Chọn cách hiểu requirement mà không hỏi owner | Test deterministic nhưng không có oracle hợp lệ | Làm rõ ambiguity và lưu quyết định |
| Chỉ assert HTTP status | Bỏ sót dữ liệu, state hoặc side effect sai | Assert contract và invariant quan trọng |
| 100% code coverage nghĩa là không có lỗi | Coverage không đo chất lượng oracle | Kết hợp risk coverage và assertion review |
| Scanner không báo lỗi nên hệ thống an toàn | Tool chỉ phát hiện trong phạm vi rule và dữ liệu | Nêu giới hạn, kết hợp review và test khác |
| Mọi finding đều là defect | False positive làm lãng phí triage | Xác minh context và căn cứ |
| Mọi intermittent failure đều là lỗi automation | Có thể bỏ sót race condition sản phẩm | Triage theo product/test/data/environment/infra |
| Dùng AI-generated test không review | Expected hoặc scenario có thể sai | Domain review và traceability |
| Suppress finding để dashboard sạch | Che rủi ro chưa xử lý | Suppression có owner, rationale và expiry |
| Công cụ tự quyết định release | Bỏ qua residual risk và trách nhiệm | Con người có thẩm quyền quyết định dựa trên evidence |

## 16. Quy trình thực hành từ requirement đến kết luận

1. **Xác định câu hỏi:** cần xác minh behavior, requirement hay risk nào?
2. **Xác nhận test basis:** tìm nguồn có thẩm quyền, version và effective date.
3. **Làm rõ ambiguity:** liệt kê cách hiểu, ví dụ và câu hỏi chưa được quyết định.
4. **Xác định scope:** requirement, partition, state, role, dependency và môi trường.
5. **Thiết kế oracle:** expected, invariant hoặc decision table có thể truy nguyên.
6. **Domain review:** nhờ người hiểu nghiệp vụ/chuyên môn xác nhận rule và ngoại lệ.
7. **Chọn tool:** phù hợp với test level, loại bằng chứng và rủi ro.
8. **Review automation:** kiểm tra assertion, data setup, false positive/negative và side effect.
9. **Thực thi:** lưu build, config, test data, tool version và evidence.
10. **Triage kết quả:** phân loại product defect, test defect, oracle issue, environment issue hoặc inconclusive.
11. **Đánh giá coverage/residual risk:** nêu rõ phần đã chạy và chưa chạy.
12. **Quyết định:** người có thẩm quyền dùng evidence và risk để quyết định release hoặc bước tiếp theo.

### 16.1. Mẫu review test/oracle

~~~text
Test ID:
Requirement / policy source:
Owner / version / effective date:
Test objective:
Risk / scope:

Ambiguities:
  - Câu hỏi:
  - Quyết định:
  - Người xác nhận:

Input / initial state:
Expected result / oracle:
  - Nguồn:
  - Phép tính / rule:
  - Assumptions:

Tool / version / rule set:
Assertions:
  - Outcome:
  - State / side effects:
  - Negative / boundary conditions:

Known limitations:
Reviewers:
Evidence:
Decision / follow-up:
~~~

## 17. Bài tập thực hành

### Bài 1 — Automation kiểm tra expected sai

Policy đã được phê duyệt quy định phí dịch vụ là 5%, nhưng test đang assert 3%. Implementation trả 3% và test PASS.

**Câu hỏi:** Vì sao test PASS không chứng minh behavior đúng? Bạn sẽ làm gì trước khi sửa test?

**Gợi ý:** PASS chỉ cho thấy actual khớp expected 3%. Xác minh policy/version/effective date, taxable/service base, rounding và ngoại lệ; nhờ domain owner review rồi tính expected độc lập.

### Bài 2 — Làm rõ requirement mơ hồ

Requirement nói: “Link đặt lại mật khẩu có hiệu lực trong 24 giờ.”

Hãy liệt kê ít nhất năm câu hỏi cần làm rõ trước khi viết test.

**Gợi ý:** 24 giờ tính từ lúc tạo hay gửi email; đúng mốc có hiệu lực không; timezone/clock; link dùng một lần hay nhiều lần; khi user đổi mật khẩu link cũ có bị vô hiệu; retry email có tạo token mới; clock skew giữa service.

### Bài 3 — Phân loại false positive/negative

1. Test báo FAIL vì so sánh chuỗi Unicode bằng ASCII dù requirement cho phép Unicode.
2. Test báo PASS khi API trả 201 nhưng không lưu bản ghi.
3. Scanner báo secret nhưng chuỗi đó là placeholder không thể dùng.
4. Security test PASS nhưng không kiểm tra truy cập chéo tenant.

**Gợi ý:** (1) false positive; (2) false negative; (3) có thể là false positive sau khi xác minh context; (4) coverage gap/false negative tiềm tàng vì scope thiếu.

### Bài 4 — Thiết kế oracle độc lập

Một API tính tổng hóa đơn. Test hiện gọi cùng endpoint hai lần để tạo expected và actual.

Hãy đề xuất oracle thay thế và bằng chứng cần review.

**Gợi ý:** Dùng policy pricing có version, bảng quyết định hoặc phép tính độc lập cho subtotal/discount/tax/shipping; xác minh rounding, cap, exemption và nhờ domain owner review. Assert cả breakdown và total.

### Bài 5 — Đánh giá giới hạn scanner

Security scanner không phát hiện vấn đề trong API quản lý đơn hàng. Bạn được yêu cầu kết luận API an toàn.

Hãy nêu vì sao kết luận đó không hợp lệ và cần bằng chứng bổ sung nào.

**Gợi ý:** Scanner chỉ bao phủ rule và pattern hỗ trợ; cần threat model, role/tenant matrix, negative authorization tests, review logic access control, API configuration và evidence runtime phù hợp.

### Bài 6 — Review một test trước release gate

Chọn một test automation trong dự án hoặc ví dụ tự tạo. Review theo mẫu mục 16.1, xác định ít nhất:

- Một rủi ro về requirement/oracle.
- Một rủi ro về scope hoặc dữ liệu.
- Một khả năng false positive hoặc false negative.
- Một safeguard và người cần review.

**Gợi ý:** Không chỉ đánh giá code test. Truy nguyên căn cứ, trạng thái ban đầu, assertion, môi trường, tool version và quyết định domain.

## 18. Checklist đánh giá giới hạn của công cụ

- [ ] Requirement/test basis có nguồn, owner và version.
- [ ] Thuật ngữ, điều kiện biên và ngoại lệ đã được làm rõ.
- [ ] Scope bao gồm các risk, role, state và dependency quan trọng.
- [ ] Expected result không được tạo từ chính implementation đang test.
- [ ] Oracle có nguồn và được review độc lập phù hợp.
- [ ] Test data kích hoạt đúng hành vi và trạng thái.
- [ ] Assertion kiểm tra outcome và side effect cần thiết.
- [ ] False positives và false negatives có quy trình triage.
- [ ] Tool/rule/model version và cấu hình được ghi.
- [ ] Coverage report được diễn giải theo giới hạn của tool.
- [ ] AI/scanner output được review theo context và risk.
- [ ] Con người có thẩm quyền xác nhận rule và chấp nhận residual risk.
- [ ] Kết luận không vượt quá bằng chứng thực tế.

## 19. Ghi nhớ

**Công cụ kiểm thử có thể thực thi và so sánh rất chính xác, nhưng không thể tự biến một requirement sai, oracle sai hoặc scope thiếu thành kết luận đúng.** Automation có thể PASS khi implementation và expected cùng sai; scanner có thể báo false positive hoặc bỏ sót defect; coverage tool có thể báo 100% trên một phạm vi chưa đầy đủ.

Hãy xác minh test basis, làm rõ ambiguity, thiết kế oracle có nguồn và đủ độc lập, review với domain owner, kiểm tra false positives/negatives và đánh giá khoảng trống theo rủi ro. Dùng công cụ để tăng tốc độ và tính nhất quán, đồng thời giữ phán đoán của con người ở những quyết định cần ngữ cảnh và trách nhiệm. **Kết quả đáng tin đến từ công cụ phù hợp được đặt trên căn cứ đúng, phạm vi rõ và bằng chứng được con người xem xét.**
