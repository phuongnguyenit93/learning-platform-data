# Đặt tên test để kết quả thất bại thể hiện rõ hành vi

Khi một test thất bại trong CI/CD, người đọc thường nhìn vào tên test trước khi mở mã nguồn hoặc log chi tiết. Một tên như `testLogin` chỉ cho biết khu vực đang được kiểm tra; nó không nói tình huống nào đã xảy ra hay hành vi nào được mong đợi. Tên như `rejectsLogin_whenPasswordIsIncorrect` giúp người đọc hiểu ngay ý định của test và định hướng việc điều tra.

**Đặt tên test tốt là mô tả hành vi có thể quan sát trong một tình huống cụ thể.** Tên cần đủ rõ để kết quả báo cáo có ý nghĩa độc lập, nhất quán trong toàn bộ suite và ổn định khi phần triển khai bên trong thay đổi. Tên test không thay thế assertion, log hay bằng chứng, nhưng giúp người đọc xác định nhanh điều gì đã được kiểm tra và điều gì không đáp ứng kỳ vọng.

## 1. Tên test cần trả lời điều gì?

Một tên test hữu ích thường thể hiện ba thành phần:

1. **Đối tượng hoặc hành vi:** chức năng, quy tắc nghiệp vụ hoặc kết quả mà test đang xác minh.
2. **Điều kiện hoặc tình huống:** dữ liệu, trạng thái ban đầu, quyền, sự kiện hoặc điều kiện biên làm phát sinh hành vi.
3. **Kết quả mong đợi:** điều gì phải xảy ra hoặc không được xảy ra.

Có thể dùng cấu trúc dễ nhớ:

`<hành_vi_mong_đợi>_when_<điều_kiện>`

Hoặc viết theo Given–When–Then:

- **Given:** trạng thái hoặc điều kiện ban đầu.
- **When:** hành động hoặc sự kiện được thực hiện.
- **Then:** hành vi hoặc kết quả cần xác minh.

Ví dụ, `rejectsLogin_whenPasswordIsIncorrect` cho biết hệ thống từ chối đăng nhập khi mật khẩu sai. Một tên dài hơn như `rejectsLoginAndDoesNotCreateSession_whenPasswordIsIncorrect` phù hợp khi việc không tạo session là một phần quan trọng của hợp đồng cần kiểm tra. Không cần đưa tất cả bước thao tác vào tên; chi tiết đó thuộc phần mô tả, precondition và test steps.

Tên test có thể viết bằng tiếng Việt trong công cụ quản lý kiểm thử hoặc bằng tiếng Anh trong mã nguồn tùy quy ước nhóm. Điều quan trọng là dùng một ngôn ngữ và cấu trúc nhất quán trong cùng một suite để báo cáo dễ đọc, tìm kiếm và lọc.

## 2. Quy tắc đặt tên dễ đọc và có giá trị chẩn đoán

### Nêu hành vi, không chỉ nêu chức năng

Tên `loginTest` hoặc `testCheckout` chỉ nêu khu vực. Hãy nói rõ hệ thống cần làm gì trong tình huống đang xét:

| Tên mơ hồ | Tên diễn đạt hành vi |
|---|---|
| `testLogin` | `allowsLogin_whenCredentialsAreValid` |
| `testWrongPassword` | `rejectsLogin_whenPasswordIsIncorrect` |
| `testCheckout` | `blocksCheckout_whenCartIsEmpty` |
| `testDiscount` | `appliesDiscount_whenOrderMeetsMinimumValue` |
| `testPermission` | `deniesAdminAction_whenUserHasReadOnlyRole` |

Khi test fail, tên ở cột bên phải cho biết rõ hơn nhánh hành vi cần kiểm tra. Người đọc có thể phân biệt test đăng nhập hợp lệ với test mật khẩu sai mà không phải mở từng file.

### Nêu điều kiện phân biệt giữa các tình huống

Nếu một chức năng có nhiều nhánh, tên cần cho biết điều kiện làm chúng khác nhau: dữ liệu hợp lệ/không hợp lệ, người dùng có/không có quyền, giá trị thấp hơn/bằng/lớn hơn ngưỡng, trạng thái trước/sau thời hạn. Tránh tên chung như `handlesInvalidInput` khi suite có nhiều loại input không hợp lệ.

Ví dụ:

- `rejectsOrder_whenQuantityIsZero`
- `acceptsOrder_whenQuantityIsOne`
- `appliesFreeShipping_whenSubtotalEqualsThreshold`
- `chargesShipping_whenSubtotalIsBelowThreshold`

### Diễn đạt kết quả quan sát được

Ưu tiên động từ thể hiện hành vi: `allows`, `rejects`, `creates`, `doesNotCreate`, `returns`, `persists`, `hides`, `shows`, `retries`, `timesOut`, `denies`. Tránh từ không rõ nghĩa như `works`, `handles`, `correct`, `validates` nếu không nói rõ điều gì được xác minh.

Tên `validatesUser` có thể mang nhiều nghĩa: kiểm tra dữ liệu, xác thực danh tính hay lưu người dùng. Tên `rejectsRegistration_whenEmailIsAlreadyRegistered` thể hiện kết quả cụ thể hơn.

### Giữ tên ngắn nhưng đủ nghĩa

Tên quá ngắn không có ngữ cảnh; tên quá dài lại khó đọc trong báo cáo và dễ lặp lại các bước triển khai. Chỉ đưa vào tên những chi tiết phân biệt mục tiêu kiểm thử. Thông tin về ID yêu cầu, dữ liệu đầy đủ, môi trường, build, người chạy và log nên được lưu trong metadata hoặc phần mô tả.

### Tránh chi tiết triển khai dễ thay đổi

Tên test nên mô tả hành vi quan sát được thay vì tên method nội bộ, selector giao diện, bảng cơ sở dữ liệu hoặc cách mock hiện tại. Ví dụ, `completesCheckout_whenPaymentIsAuthorized` vẫn phù hợp nếu phần triển khai được chuyển từ form sang API mà hành vi nghiệp vụ không đổi. Chi tiết triển khai có thể đặt trong mã, helper hoặc nhãn kỹ thuật.

### Không gắn trạng thái kết quả vào tên

Không đặt tên như `passingLoginTest`, `fixedBug2381` hoặc `testThatShouldPass`. Pass/fail là kết quả của lần chạy, không phải đặc tính cố định của test. Một test có thể pass ở build này và fail ở build khác; tên phải giữ nguyên để lịch sử và xu hướng dễ so sánh.

## 3. Chọn một quy ước và áp dụng nhất quán

Không có một mẫu tên duy nhất phù hợp cho mọi ngôn ngữ và framework. Nhóm nên chọn một quy ước, ghi lại trong hướng dẫn đóng góp và áp dụng cho test mới cũng như khi sửa test cũ.

| Quy ước | Cấu trúc | Ví dụ |
|---|---|---|
| Hành vi khi điều kiện | `should_<behavior>_when_<condition>` | `should_reject_login_when_password_is_wrong` |
| Kết quả trước điều kiện | `<behavior>_when_<condition>` | `rejectsLogin_whenPasswordIsWrong` |
| Given–When–Then | `given_<state>_when_<action>_then_<outcome>` | `givenReadOnlyUser_whenDeleteRequested_thenReturnsForbidden` |
| Tên mô tả tự nhiên | `Động từ + đối tượng + khi + điều kiện` | `Từ chối đăng nhập khi mật khẩu không đúng` |

Ví dụ dùng `should_..._when_...`:

```python
def test_should_reject_login_when_password_is_incorrect():
    response = login(username="mai", password="wrong-password")

    assert response.status_code == 401
    assert response.session is None
```

Tên test giúp người đọc biết mục tiêu. Assertion xác minh mã phản hồi và việc không tạo session. Nếu test thất bại, framework cần hiển thị assertion hoặc thông tin actual/expected để xác định chính xác điểm sai.

Ví dụ theo Given–When–Then trong Java:

```java
@Test
void givenReadOnlyUser_whenDeleteRequested_thenReturnsForbidden() {
    User user = userWithRole(READ_ONLY);

    Response response = apiAs(user).delete("/documents/42");

    assertEquals(403, response.statusCode());
}
```

Tên diễn đạt trạng thái người dùng, hành động và kết quả mong đợi. Người đọc không cần biết cách tạo user hoặc gọi API để hiểu ý định chính.

## 4. Đặt tên theo loại kiểm thử và tầng hệ thống

Mọi loại test đều cần tên có ý nghĩa, nhưng lượng ngữ cảnh nên đưa vào tên có thể khác nhau.

### Unit test

Unit test thường xác minh một quy tắc hoặc hành vi nhỏ. Nêu đầu vào hoặc trạng thái làm thay đổi kết quả và kết quả mong đợi. Tránh dùng tên class hoặc tên method làm toàn bộ nội dung vì báo cáo có thể hiển thị tên test mà không hiển thị đầy đủ ngữ cảnh class.

Ví dụ:

- `calculatesTax_withoutDiscount`
- `returnsZeroTax_whenCustomerIsTaxExempt`
- `throwsValidationError_whenEmailIsMalformed`

### Integration test

Integration test cần cho biết các thành phần hoặc ranh giới tích hợp đang được kiểm tra, cùng hành vi quan sát được. Không cần liệt kê mọi thành phần phụ trong tên nếu chúng đã được thể hiện bằng package hoặc tag.

Ví dụ:

- `persistsOrder_whenPaymentAuthorizationSucceeds`
- `rollsBackOrder_whenInventoryReservationFails`
- `returnsServiceUnavailable_whenPaymentProviderTimesOut`

### API test

Tên nên thể hiện endpoint hoặc hành động nghiệp vụ, điều kiện request quan trọng và phản hồi mong đợi. Không đưa toàn bộ URL dài hoặc payload vào tên; lưu chúng trong test data và báo cáo request/response.

Ví dụ:

- `GET_orders_returnsOnlyOrdersOwnedByCurrentUser`
- `POST_orders_returnsValidationError_whenItemsAreEmpty`
- `PATCH_profile_rejectsChange_whenEmailIsAlreadyUsed`

### UI hoặc end-to-end test

Tên nên mô tả hành trình người dùng và kết quả cuối có ý nghĩa. Tránh dùng tên selector hoặc tên page object như `clickSubmitButtonTest`, vì đó là thao tác kỹ thuật chứ không phải mục tiêu người dùng.

Ví dụ:

- `customerCompletesCheckout_withSavedAddress`
- `visitorSeesSignInPrompt_whenOpeningAccountPage`
- `userCanRecoverPassword_withValidResetLink`

### Smoke và regression test

Tên cần giúp người đọc xác định chức năng cốt lõi hoặc rủi ro hồi quy đang được bảo vệ. Có thể bổ sung tag như `smoke`, `regression`, `critical-path` để lọc suite, nhưng tag không thay thế tên mô tả hành vi.

## 5. Đặt tên cho test tham số hóa và nhiều bộ dữ liệu

Với parameterized test, một định nghĩa test có thể chạy nhiều lần với dữ liệu khác nhau. Nếu báo cáo chỉ hiện một tên chung, người đọc không biết dòng dữ liệu nào thất bại. Hãy cấu hình tên hiển thị có chứa giá trị hoặc nhãn đại diện cho tình huống.

Ví dụ với pytest, dùng `pytest.param(..., id="...")` để gắn nhãn trực tiếp cho từng bộ dữ liệu. Cách này rõ ràng và dễ bảo trì khi số lượng case tăng:

```python
import pytest

@pytest.mark.parametrize(
    "quantity, expected_status",
    [
        pytest.param(0, 400, id="zero-quantity-is-rejected"),
        pytest.param(-1, 400, id="negative-quantity-is-rejected"),
        pytest.param(1, 201, id="minimum-valid-quantity-is-accepted"),
    ],
)
def test_order_quantity_rules(quantity, expected_status):
    response = create_order(quantity=quantity)
    assert response.status_code == expected_status
```

ID của từng trường hợp nên nói rõ ý nghĩa dữ liệu, không chỉ ghi `case1`, `case2` hoặc một con số khó hiểu. Với dữ liệu nhạy cảm hoặc quá dài, dùng nhãn an toàn và dễ đọc thay vì đưa nguyên payload vào tên test.

## 6. Tên test và thông báo assertion bổ sung cho nhau

Tên test trả lời *đang xác minh hành vi nào*. Assertion và thông báo lỗi trả lời *điều gì đã không khớp*. Chỉ có tên tốt vẫn chưa đủ để điều tra nếu báo cáo không cho thấy expected và actual.

Ví dụ, tên `appliesFreeShipping_whenSubtotalMeetsThreshold` cho biết hành vi. Khi thất bại, báo cáo nên nêu ngưỡng, giá trị đơn hàng, phí vận chuyển mong đợi và phí thực tế. Có thể dùng assertion message hoặc log có cấu trúc:

```python
expected_shipping_fee = 0
actual_shipping_fee = checkout.shipping_fee

assert actual_shipping_fee == expected_shipping_fee, (
    "Free shipping should apply when subtotal meets the threshold; "
    f"expected={expected_shipping_fee}, actual={actual_shipping_fee}, "
    f"subtotal={checkout.subtotal}"
)
```

Khi test fail, thông tin hữu ích nên bao gồm:

- Tên test và ID test case ổn định.
- Bộ dữ liệu hoặc điều kiện cụ thể của lần chạy.
- Expected và actual, gồm giá trị hoặc trạng thái có ý nghĩa.
- Assertion hoặc bước thất bại, stack trace khi phù hợp.
- Build, commit, môi trường, cấu hình và run ID.
- Liên kết tới log, screenshot, trace hoặc request/response cần thiết.

Không đưa mật khẩu, token, session cookie, dữ liệu cá nhân thật hoặc bí mật khác vào tên test, assertion message hay log. Dùng dữ liệu giả lập và che thông tin nhạy cảm khi thu thập bằng chứng.

## 7. Những kiểu tên nên tránh

| Kiểu tên | Ví dụ | Vấn đề |
|---|---|---|
| Quá chung chung | `test1`, `testLogin`, `testApi` | Không chỉ ra tình huống hoặc kết quả. |
| Chỉ nêu thao tác | `clickSubmitButton`, `callCreateOrder` | Mô tả cách làm, không nêu hành vi cần xác minh. |
| Mơ hồ về kỳ vọng | `handlesBadData`, `validatesUser` | Không cho biết dữ liệu nào và kết quả nào được mong đợi. |
| Phụ thuộc chi tiết nội bộ | `testUserRepositorySaveV3` | Tên dễ lỗi thời khi cấu trúc triển khai thay đổi. |
| Gắn kết quả vào tên | `testThatPasses`, `knownFailingTest` | Kết quả thay đổi theo lần chạy; tên tạo thông tin sai lệch. |
| Chứa dữ liệu biến động | `testOrder12345OnDec11` | Khó tái sử dụng, tìm kiếm và so sánh giữa các lần chạy. |
| Quá dài và lặp bước | `openLoginPage_enterUsername_enterPassword_clickSubmit_then...` | Làm báo cáo khó đọc; bước thao tác nên nằm trong test body hoặc mô tả. |

Nếu một tên trở nên dài vì phải liệt kê nhiều điều kiện, có thể test đang kiểm tra quá nhiều hành vi. Hãy xem xét tách test theo mục tiêu độc lập. Tuy nhiên, không tách máy móc khi nhiều điều kiện chỉ là dữ liệu của cùng một quy tắc và có thể biểu diễn rõ bằng parameterized test.

## 8. Quy trình xây dựng và rà soát quy ước đặt tên

Nhóm có thể áp dụng quy trình ngắn sau khi tạo test mới hoặc refactor suite hiện có:

1. **Xác định mục tiêu:** viết một câu mô tả hành vi cần xác minh trước khi chọn tên.
2. **Chọn điều kiện phân biệt:** xác định trạng thái, dữ liệu hoặc sự kiện khiến test này khác test lân cận.
3. **Nêu kết quả mong đợi:** chọn động từ cụ thể thể hiện hệ thống phải làm gì.
4. **Áp dụng quy ước:** dùng đúng cấu trúc, ngôn ngữ, cách viết hoa và dấu phân cách mà nhóm thống nhất.
5. **Kiểm tra khi đọc độc lập:** chỉ nhìn tên trong báo cáo, người khác có đoán đúng hành vi và tình huống không?
6. **Kiểm tra khi thất bại:** tên có giúp khoanh vùng nhánh hành vi cần điều tra không? Expected/actual và log có bổ sung đủ chi tiết không?
7. **Giữ tính ổn định:** không đổi tên chỉ vì build, ngày chạy, người thực hiện hoặc kết quả thay đổi.

Trong review code, reviewer nên yêu cầu làm rõ các tên như `testSomething`, `testShouldWork` hoặc `testInvalid`. Có thể dùng checklist nhỏ:

- Tên có nói đến hành vi quan sát được không?
- Điều kiện phân biệt có xuất hiện khi cần không?
- Kết quả mong đợi có rõ ràng không?
- Tên có độc lập với chi tiết triển khai dễ thay đổi không?
- Các test cùng suite có theo một quy ước không?
- Báo cáo thất bại có hiển thị tên, dữ liệu và expected/actual đủ để điều tra không?

Khi đổi tên test đang tồn tại, giữ nguyên ID quản lý hoặc liên kết truy vết nếu công cụ hỗ trợ. Việc đổi tên không nên tạo ra một test case nghiệp vụ mới ngoài ý muốn hoặc làm mất lịch sử kết quả. Nếu công cụ dùng tên làm định danh, cần kiểm tra tác động tới lịch sử, dashboard, bộ lọc và pipeline trước khi đổi hàng loạt.

## 9. Ví dụ xuyên suốt: test đăng nhập

Giả sử suite xác minh đăng nhập có bốn tình huống. Nếu đặt tên chung, báo cáo có thể chỉ hiển thị bốn dòng `testLogin`, khiến người trực CI phải mở từng test để biết case nào thất bại. Đặt tên theo hành vi giúp kết quả tự giải thích hơn:

| Tình huống | Tên test đề xuất | Kết quả mong đợi |
|---|---|---|
| Thông tin đăng nhập hợp lệ | `allowsLogin_whenCredentialsAreValid` | Tạo phiên đăng nhập và chuyển tới trang phù hợp. |
| Mật khẩu sai | `rejectsLogin_whenPasswordIsIncorrect` | Từ chối đăng nhập và không tạo phiên. |
| Tài khoản bị khóa | `rejectsLogin_whenAccountIsLocked` | Từ chối đăng nhập và hiển thị thông báo theo chính sách. |
| Người dùng bị vô hiệu hóa | `rejectsLogin_whenAccountIsDisabled` | Từ chối đăng nhập, không cấp quyền truy cập. |

Giả sử pipeline báo `rejectsLogin_whenAccountIsLocked` thất bại. Người trực có thể tập trung vào chính sách khóa tài khoản, trạng thái dữ liệu và phản hồi thực tế. Họ vẫn cần mở log và assertion để biết lỗi cụ thể, nhưng không phải đoán test đang nói đến tình huống nào.

Nếu test tài khoản bị khóa được chạy với nhiều lần thử sai khác nhau, hãy đặt ID cho từng bộ dữ liệu như `lock-after-threshold`, `already-locked` hoặc `lock-expired`. Tên test gốc nêu quy tắc; ID tham số nêu tình huống cụ thể. Cách này giữ báo cáo ngắn mà vẫn phân biệt được từng lần thực thi.

## 10. Tên test trong vận hành CI/CD

Trong CI/CD, test có thể được chạy song song, retry hoặc phân phối qua nhiều job. Tên ổn định và có ý nghĩa giúp dashboard, log và thông báo thất bại dễ đọc. Một số nguyên tắc vận hành cần duy trì:

- Dùng tên test ổn định giữa các build để so sánh lịch sử và phát hiện xu hướng flaky.
- Đặt tên riêng cho từng tình huống tham số hóa để báo cáo không gộp các dữ liệu khác nhau thành một lỗi khó xác định.
- Giữ ID case hoặc liên kết tới test management tool để truy vết yêu cầu, suite, run và defect.
- Dùng tag hoặc metadata cho nhóm chạy như `smoke`, `regression`, `api`, `critical`; không nhồi các nhãn này vào mọi tên test.
- Khi retry, lưu từng attempt và giữ tên test nhất quán để nhận biết cùng một hành vi đã cho kết quả khác nhau.
- Khi test được quarantine, thể hiện trạng thái bằng metadata và lý do có người phụ trách; không đổi tên thành `ignore...` làm mất mục tiêu kiểm thử.
- Theo dõi tên trùng hoặc quá giống nhau trong cùng suite, vì chúng làm giảm khả năng xác định test cụ thể từ báo cáo.

Tên test không nên mã hóa build ID, branch, ngày chạy hoặc môi trường. Các thông tin này thuộc metadata của test run. Nhờ tách chúng ra, cùng một test có thể chạy trên nhiều build và môi trường mà vẫn giữ được danh tính ổn định.

## 11. Những sai lầm thường gặp

- **Chỉ ghi tên chức năng:** người đọc biết khu vực nhưng không biết nhánh hành vi bị lỗi.
- **Chỉ ghi điều kiện đầu vào:** tên như `invalidPassword` không nói hệ thống phải từ chối, khóa tài khoản hay hiển thị thông báo nào.
- **Dùng tên test thay cho assertion:** tên tốt không chứng minh kết quả; vẫn cần xác minh expected/actual và lưu bằng chứng.
- **Đưa quá nhiều bước vào tên:** khiến báo cáo dài và tên dễ gãy khi luồng thao tác thay đổi.
- **Trộn nhiều quy ước trong cùng suite:** làm người đọc mất thời gian giải mã cấu trúc tên.
- **Đặt tên theo cách triển khai:** refactor nội bộ làm tên lỗi thời dù hành vi không đổi.
- **Đổi tên theo kết quả hoặc từng build:** phá tính ổn định của lịch sử và gây khó khăn khi phân tích flaky test.
- **Quên tên hiển thị của dữ liệu tham số hóa:** báo cáo không chỉ ra bộ dữ liệu cụ thể đã thất bại.

Trước khi đưa test vào suite, hãy đọc tên như thể bạn chỉ nhìn thấy một dòng trong báo cáo CI. Tên nên cho biết hành vi nào đang được kiểm tra và trong điều kiện nào; phần assertion, dữ liệu, log và metadata sẽ cung cấp bằng chứng để xác định nguyên nhân khi thất bại. Khi quy ước được áp dụng nhất quán, kết quả kiểm thử dễ đọc, dễ truy vết và hỗ trợ xử lý sự cố nhanh hơn.
