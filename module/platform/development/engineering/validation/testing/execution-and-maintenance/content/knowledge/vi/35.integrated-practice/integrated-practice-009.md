# Cải tổ test lỗi thời khi API hoặc yêu cầu thay đổi

Khi API hoặc yêu cầu nghiệp vụ thay đổi, test suite cũ có thể tiếp tục chạy nhưng không còn kiểm tra đúng hành vi mà sản phẩm cần cung cấp. Một test có thể thất bại vì đang mong đợi hợp đồng cũ; test khác vẫn đạt nhưng chỉ vì assertion quá lỏng; một số test không còn được khám phá hoặc đang kiểm tra một quy tắc đã bị thay thế. Nếu chỉ sửa expected value cho tới khi pipeline xanh, nhóm có thể vô tình xóa mất mục tiêu kiểm thử hoặc bỏ qua regression mới.

Cải tổ test suite cần bắt đầu từ thay đổi của API/yêu cầu, xác định test nào bị ảnh hưởng, quyết định test nào giữ nguyên, cập nhật, thay thế hoặc loại bỏ, rồi chứng minh bộ test mới bao phủ đúng hợp đồng và quy tắc hiện hành. Mỗi quyết định cần liên kết tới yêu cầu, API version, test ID, defect hoặc pull request để người khác có thể hiểu vì sao test đã thay đổi.

Bài thực hành này dùng tình huống API tạo đơn hàng checkout chuyển từ v1 sang v2. Nhóm sẽ lập bản đồ tác động, phân loại test cũ, viết lại contract và test nghiệp vụ, kiểm tra tương thích phiên bản, chạy regression và cập nhật CI.

## 1. Mục tiêu và đầu ra của bài thực hành

Sau bài thực hành, người thực hiện có thể:

- Phát hiện test lỗi thời do API schema, behavior hoặc acceptance criteria thay đổi.
- Truy vết từ requirement/API change tới module, test case, fixture, mock và CI job bị ảnh hưởng.
- Phân loại test cần giữ, sửa, thay thế, tách phiên bản hoặc loại bỏ có căn cứ.
- Cập nhật expected behavior mà không làm yếu assertion hoặc mất coverage.
- Thiết kế lại positive, negative, boundary, contract, integration và regression test.
- Kiểm tra compatibility giữa API version cũ và mới.
- Xác minh test discovery, kết quả và báo cáo sau khi cải tổ.
- Ghi nhận bằng chứng và quyết định chấp thuận thay đổi test suite.

Đầu ra gồm change-impact matrix, mapping requirement-to-test, danh sách test disposition, bộ test đã cập nhật, kết quả CI trước/sau và quyết định đóng công việc. Không coi số lượng test giữ nguyên là mục tiêu; điều cần giữ là các rủi ro và hành vi quan trọng vẫn được kiểm tra đầy đủ.

## 2. Tình huống: API tạo đơn hàng chuyển từ v1 sang v2

Giả sử dịch vụ checkout có endpoint `POST /api/v1/orders`. Hợp đồng cũ nhận danh sách item và mã giảm giá tùy chọn; response trả `order_id`, `status` và `total`.

API v2 được thay đổi theo yêu cầu mới:

1. Client phải gửi header `Idempotency-Key` để tránh tạo đơn trùng khi retry.
2. Request phải nêu `currency` rõ ràng; server không tự suy ra currency mặc định.
3. Coupon không được áp dụng đồng thời với sản phẩm đang có giá khuyến mại.
4. Response chuyển sang cấu trúc `amount` có `value` và `currency`, kèm `tax_breakdown`.
5. Lỗi validation dùng cấu trúc Problem Details thống nhất; lỗi kết hợp coupon không hợp lệ trả mã `409` theo hợp đồng mới.

Ví dụ request v1:

```http
POST /api/v1/orders
Content-Type: application/json

{
  "items": [{"sku": "SKU-BOOK", "quantity": 1}],
  "coupon_code": "SAVE10"
}
```

Ví dụ request v2:

```http
POST /api/v2/orders
Content-Type: application/json
Idempotency-Key: test-run-8421-order-001

{
  "currency": "VND",
  "items": [{"sku": "SKU-BOOK", "quantity": 1}],
  "coupon_code": "SAVE10"
}
```

Response v2 minh họa:

```json
{
  "order_id": "ord-test-001",
  "state": "created",
  "amount": {
    "value": 99000,
    "currency": "VND"
  },
  "tax_breakdown": [
    {"code": "VAT", "amount": 9000}
  ]
}
```

Đây là hợp đồng giả định của bài tập. Khi áp dụng, dùng API specification và acceptance criteria đã được phê duyệt của dự án, không lấy ví dụ này làm chuẩn cho hệ thống thực.

## 3. Xác định thay đổi nào ảnh hưởng tới test

Đọc change request, API specification, schema diff, release note và quyết định sản phẩm. Tách thay đổi thành các loại để không bỏ sót test phụ thuộc gián tiếp.

| Loại thay đổi | Ví dụ trong tình huống | Khu vực test có thể ảnh hưởng |
|---|---|---|
| Request schema | `currency` trở thành bắt buộc | API validation, client adapter, fixture, test data |
| Header/protocol | Bắt buộc `Idempotency-Key` | Retry, duplicate request, client contract |
| Business rule | Không cho kết hợp coupon với sale item | Pricing, cart, checkout, negative/boundary test |
| Response schema | `total` đổi thành `amount.value/currency` | Assertion, parser, contract test, consumer integration |
| Error semantics | Validation conflict dùng Problem Details và mã 409 | Negative test, error mapping, client behavior |
| Versioning | v1 có thể tiếp tục được hỗ trợ | Compatibility suite và route/version test |

Với mỗi thay đổi, hỏi:

- Hành vi nào được thêm, bỏ, đổi hoặc giữ nguyên?
- Thay đổi có áp dụng cho mọi client hay chỉ API v2?
- Có giai đoạn chuyển tiếp hoặc deprecation cho v1 không?
- Dữ liệu hiện tại có cần migration không?
- Retry, concurrency, idempotency hoặc side effect có thay đổi không?
- Những consumer nào phụ thuộc response hoặc error schema cũ?

Không suy ra yêu cầu chỉ từ code mới. Nếu code và tài liệu mâu thuẫn, ghi nhận điểm chưa rõ và yêu cầu product/API owner quyết định trước khi sửa test expectation.

## 4. Lập bản đồ requirement-to-test

Traceability matrix liên kết từng yêu cầu với test chứng minh hành vi. Ma trận ban đầu cho tình huống này:

| Requirement ID | Thay đổi | Test hiện có | Đánh giá ban đầu |
|---|---|---|---|
| ORD-API-01 | `currency` bắt buộc trong v2 | `test_create_order_default_currency` | Không còn hợp lệ; thay bằng test thiếu currency bị từ chối |
| ORD-API-02 | Idempotency key bắt buộc | `test_create_order_without_key` | Cần tách test v1 và test v2 |
| ORD-BIZ-07 | Coupon không kết hợp với sale item | `test_coupon_applies_to_all_items` | Viết lại theo rule mới và giữ case sản phẩm thường |
| ORD-API-04 | Response có amount/currency/tax breakdown | `test_response_has_total` | Cập nhật contract assertion |
| ORD-ERR-03 | Lỗi trả Problem Details | `test_invalid_coupon_returns_message` | Cập nhật error schema và status theo contract |
| ORD-COMP-01 | v1 tiếp tục được hỗ trợ trong thời gian chuyển tiếp | `test_v1_create_order` | Giữ làm compatibility test |

Mỗi requirement cần có ít nhất một test hoặc một lý do được chấp thuận nếu không thể kiểm thử tự động. Một test có thể bao phủ nhiều requirement, nhưng tránh một test khổng lồ khiến khi thất bại không biết quy tắc nào bị vi phạm.

Traceability phải hai chiều: từ requirement tìm được test, và từ test biết nó đang bảo vệ requirement nào. Test không còn requirement tương ứng là ứng viên cần xem xét; requirement không có test là khoảng trống coverage cần xử lý.

## 5. Phân loại test cũ trước khi chỉnh sửa

Không phải test lỗi thời nào cũng nên xóa. Dùng một quyết định có chủ đích cho từng test:

| Disposition | Khi sử dụng | Hành động |
|---|---|---|
| Keep | Hành vi vẫn đúng và yêu cầu không đổi | Giữ test; chỉ cập nhật dependency nếu cần |
| Update | Mục tiêu kiểm thử còn đúng nhưng contract/expected result thay đổi | Sửa request, assertion, fixture hoặc dữ liệu |
| Split | Một test đang trộn nhiều hành vi hoặc API version | Tách thành test nhỏ theo rule/version |
| Replace | Cách kiểm thử cũ không còn đo đúng behavior | Tạo test mới phù hợp hơn, rồi gỡ test cũ sau khi xác minh |
| Retire | Tính năng hoặc contract không còn được hỗ trợ và không còn yêu cầu compatibility | Xóa có liên kết tới quyết định deprecation/removal |
| Preserve as compatibility | API cũ vẫn được hỗ trợ trong thời gian chuyển tiếp | Giữ test theo version và chạy ở job phù hợp |
| Needs clarification | Yêu cầu hoặc phạm vi version chưa rõ | Chưa sửa expected; chuyển câu hỏi tới owner |

Ví dụ, `test_create_order_without_key` không thể đơn giản bị xóa nếu API v1 vẫn cho phép request không có idempotency key. Cần tách rõ: v1 giữ behavior cũ, v2 phải từ chối request thiếu key. Một test không còn phù hợp với v2 có thể vẫn cần thiết cho compatibility v1.

## 6. Đánh giá rủi ro và ưu tiên cải tổ

Ưu tiên dựa trên tác động nghiệp vụ và khả năng test cũ đang đưa ra tín hiệu sai.

| Mức ưu tiên | Dấu hiệu | Hành động |
|---|---|---|
| Critical | Test cũ có thể chấp nhận giao dịch trùng, sai tiền hoặc bỏ qua kiểm soát bảo mật | Sửa trước khi dùng suite làm release gate |
| High | Contract chính thay đổi và nhiều consumer/test bị ảnh hưởng | Lập change set, owner và deadline rõ |
| Medium | Assertion hoặc fixture lỗi thời nhưng có kiểm tra thay thế | Cải tổ trong cùng chu kỳ nâng cấp |
| Low | Test trùng, tên cũ hoặc cấu trúc khó đọc nhưng behavior còn đúng | Refactor sau khi coverage quan trọng được bảo vệ |

Đánh giá thêm test cũ có thể gây false positive (báo fail vì expected đã cũ) hay false negative (vẫn pass nhưng không còn kiểm tra yêu cầu mới). False negative thường nguy hiểm hơn vì pipeline xanh tạo cảm giác an toàn giả.

## 7. Cập nhật test contract cho request và response

Contract test cần xác minh cấu trúc và ý nghĩa của request/response theo đúng API version. Không chỉ đổi tên field trong assertion; hãy kiểm tra required/optional, kiểu dữ liệu, format, enum, header và error schema.

Ví dụ assertion cũ:

```python
def test_create_order_response(api_v1_client):
    response = api_v1_client.post_order(
        items=[{"sku": "SKU-BOOK", "quantity": 1}],
    )

    assert response.status_code == 201
    assert response.json()["status"] == "created"
    assert response.json()["total"] == 99000
```

Test v2 cần kiểm tra currency và breakdown, không chỉ tổng số:

```python
def test_create_order_response_v2(api_v2_client):
    response = api_v2_client.post_order(
        headers={"Idempotency-Key": "test-order-001"},
        json={
            "currency": "VND",
            "items": [{"sku": "SKU-BOOK", "quantity": 1}],
        },
    )

    body = response.json()
    assert response.status_code == 201
    assert body["state"] == "created"
    assert body["amount"] == {"value": 99000, "currency": "VND"}
    assert body["tax_breakdown"]
```

Đây là ví dụ minh họa; trong test thực tế cần kiểm tra schema đầy đủ, kiểu dữ liệu, trường bắt buộc, rounding và tính nhất quán giữa amount với tax breakdown. Tránh assertion quá yếu như `assert response.status_code < 500` vì nó có thể cho phép response sai contract.

## 8. Cải tổ test idempotency và retry

Khi API v2 yêu cầu `Idempotency-Key`, test cần kiểm tra cả trường hợp đúng và sai:

| Trường hợp | Input | Kết quả mong đợi |
|---|---|---|
| Thiếu key | Request không có header | Bị từ chối theo schema/error contract v2 |
| Key mới | Key chưa từng dùng | Tạo một đơn hàng |
| Retry cùng key, cùng payload | Gửi lại request tương đương | Trả kết quả của thao tác đã ghi nhận; không tạo đơn thứ hai |
| Cùng key, payload khác | Thay item hoặc amount nhưng giữ key | Từ chối xung đột theo contract |
| Hai request đồng thời cùng key | Gửi song song | Chỉ một thao tác nghiệp vụ được thực hiện |
| Key khác nhau | Hai request độc lập | Hai đơn độc lập nếu nghiệp vụ cho phép |

Test cũ chỉ xác minh một request thành công sẽ không đủ để bảo vệ behavior mới. Cần kiểm tra số đơn, payment transaction và event được tạo, không chỉ status code. Dùng sandbox hoặc test double có kiểm soát để tránh tạo giao dịch thật.

Nếu v1 chưa yêu cầu idempotency key, giữ test v1 riêng và xác minh routing theo version. Không chuyển expectation v2 ngược sang v1 nếu hợp đồng cũ vẫn có hiệu lực.

## 9. Cải tổ test theo business rule mới

Rule coupon không kết hợp với sản phẩm sale cần có cả case được phép và không được phép. Không nên chỉ sửa test cũ để mong đợi 409 cho mọi giỏ hàng có coupon.

| Case | Dữ liệu | Kết quả mong đợi |
|---|---|---|
| Coupon + sản phẩm giá thường | Một sản phẩm không sale, coupon hợp lệ | Áp dụng coupon theo quy tắc hiện hành |
| Coupon + sản phẩm sale | Một sản phẩm đang có giá khuyến mại | Từ chối kết hợp theo contract v2 |
| Giỏ có cả sale và regular item | Hai nhóm sản phẩm | Hành vi theo quy tắc đã chốt: từ chối toàn giỏ hoặc chỉ loại item sale |
| Coupon hết hạn | Ngày hiện tại sau thời hạn | Từ chối với error code tương ứng |
| Coupon vượt giới hạn | Usage counter đã đạt ngưỡng | Không áp dụng coupon |
| Không có coupon | Giỏ hàng hợp lệ | Tính giá bình thường |

Case “giỏ có cả sale và regular item” cần đặc tả rõ trước khi viết assertion. Nếu yêu cầu không nói hệ thống từ chối toàn bộ hay chỉ bỏ coupon khỏi item sale, test không được tự chọn một cách hiểu.

## 10. Giữ đúng lớp kiểm thử

Khi API thay đổi, không nhất thiết mọi test đều cần gọi endpoint thật. Phân bổ kiểm tra theo mục tiêu:

| Lớp | Điều nên kiểm tra | Cách tổ chức |
|---|---|---|
| Unit | Quy tắc pricing, coupon, rounding và idempotency decision | Nhanh, tập trung vào logic thuần |
| API/contract | Header, request schema, response schema, status và error body | Kiểm tra hợp đồng từng version |
| Integration | Database, transaction, payment adapter và event publication | Dùng dependency thật trong môi trường cô lập |
| End-to-end | Luồng checkout từ cart đến order và payment outcome | Ít hơn nhưng bao phủ hành trình trọng yếu |
| Compatibility | Consumer cũ và v1 trong thời gian hỗ trợ | Chạy theo version hoặc consumer contract |
| Regression | Các behavior không đổi nhưng có nguy cơ bị ảnh hưởng | Chọn theo impact analysis |

Nếu một test unit mock mọi dependency, nó không chứng minh API contract hoặc database transaction đúng. Ngược lại, không cần biến mọi trường hợp boundary thành E2E vì suite sẽ chậm và khó chẩn đoán. Chọn tầng phù hợp với rủi ro cần kiểm tra.

## 11. Quản lý API version và thời gian chuyển tiếp

Nếu v1 và v2 cùng tồn tại, tổ chức test theo version rõ ràng:

```text
tests/
  contracts/
    v1/
      test_order_create.py
      test_order_errors.py
    v2/
      test_order_create.py
      test_idempotency.py
      test_order_errors.py
  compatibility/
    test_v1_consumer_contract.py
  business/
    test_coupon_rules.py
    test_pricing.py
```

Tên thư mục chỉ là ví dụ; cấu trúc thật cần theo quy ước repository. Test v1 nên được giữ tới khi hết thời hạn hỗ trợ hoặc có quyết định deprecation/removal được phê duyệt. Test v2 kiểm tra contract mới. Test business logic dùng chung cần xác định rule áp dụng chung hay khác nhau theo version.

Kế hoạch chuyển tiếp nên ghi:

- Ngày bắt đầu hỗ trợ v2 và thời điểm v1 bị deprecate.
- Consumer nào đã chuyển và consumer nào còn dùng v1.
- Metrics/log nào cho biết traffic v1 còn tồn tại.
- Tiêu chí để bỏ v1 và các test compatibility.
- Người phê duyệt việc loại bỏ.

Không xóa test v1 chỉ vì code v2 đã được triển khai. Cần bằng chứng rằng v1 không còn nằm trong phạm vi hỗ trợ hoặc traffic thực tế đã được chuyển theo chính sách.

## 12. Cập nhật fixture, factory và test data theo hợp đồng mới

Sau khi xác định test nào được giữ/sửa/thay, cập nhật dữ liệu đầu vào để phản ánh schema và business rule mới. Trong ví dụ v2, factory tạo request cần yêu cầu currency và có thể tạo idempotency key duy nhất cho từng test.

```python
from uuid import uuid4

def order_request(items, currency="VND", coupon_code=None):
    payload = {
        "currency": currency,
        "items": items,
    }
    if coupon_code is not None:
        payload["coupon_code"] = coupon_code
    return payload

def idempotency_key(test_name):
    return f"{test_name}-{uuid4().hex}"
```

Factory phải tạo dữ liệu hợp lệ mặc định và cho phép test cố ý tạo input không hợp lệ. Không tự động chèn currency hoặc key vào mọi test nếu mục tiêu là kiểm tra request thiếu field; negative test cần kiểm soát chính xác field nào bị bỏ.

Nếu response schema đổi, cập nhật parser hoặc helper assertion dùng chung. Tránh helper che mất khác biệt giữa API v1 và v2; dùng matcher theo version hoặc contract model tách biệt để sai khác được thể hiện rõ.

## 13. Tránh làm yếu test khi sửa expected result

Một anti-pattern thường gặp là thay assertion cụ thể bằng kiểm tra rất rộng để test vượt qua sau thay đổi.

Không nên:

- Đổi `assert status == 201` thành `assert status < 500`.
- Xóa assertion amount/tax vì field response đã đổi tên.
- Bỏ negative test vì API v2 trả error schema khác.
- Thêm retry để che lỗi idempotency hoặc race condition.
- Skip test cũ mà không tạo test thay thế.
- Cập nhật mock nhưng không xác minh nó còn khớp API contract.
- Gộp nhiều behavior khác nhau vào một test với assertion khó đọc.

Nên:

- Viết assertion mới theo ý nghĩa nghiệp vụ và schema hiện hành.
- Kiểm tra cả status, body, invariant và side effect.
- Giữ case boundary và negative tương ứng với yêu cầu mới.
- Liên kết test với requirement ID và API version.
- Xác minh test thất bại khi cố ý phá behavior cần bảo vệ (ví dụ bỏ header idempotency hoặc cho phép coupon trái rule).

## 14. Quy trình cải tổ theo từng bước

Một quy trình thực hiện an toàn:

1. **Intake change:** nhận change request, API diff, acceptance criteria và thời điểm hiệu lực.
2. **Clarify:** giải quyết các điểm mơ hồ về behavior, compatibility và error semantics.
3. **Impact analysis:** tìm endpoint, consumer, test, fixture, mock, data và CI job bị ảnh hưởng.
4. **Traceability:** lập mapping requirement-to-test và xác định coverage gap.
5. **Disposition:** quyết định Keep, Update, Split, Replace, Retire hoặc Preserve as compatibility cho từng test.
6. **Design:** xác định test layer, dữ liệu, oracle, positive/negative/boundary case và version.
7. **Implement:** sửa test, factory, contract, mock và assertion trong change set có liên kết.
8. **Review:** component/API owner và QA review expectation, không chỉ review cú pháp.
9. **Execute:** chạy test discovery, unit, contract, integration, compatibility và regression phù hợp.
10. **Compare:** so sánh test ID, số lượng, trạng thái và coverage trước/sau.
11. **Resolve:** xử lý failure, cập nhật traceability và lưu evidence.
12. **Close:** ghi quyết định, test còn thiếu, rủi ro, owner và thời hạn follow-up.

Thực hiện theo từng nhóm thay đổi có thể giúp khoanh vùng lỗi. Nếu đổi API schema, business rule, runner và fixture trong cùng một bước lớn, khi test thất bại sẽ khó xác định nguyên nhân.

## 15. Ví dụ change-impact matrix hoàn chỉnh

| Thành phần | Trước thay đổi | Sau thay đổi | Công việc | Owner minh họa |
|---|---|---|---|---|
| API v1 create order | Không bắt buộc key/currency | V1 giữ nguyên trong thời gian chuyển tiếp | Giữ contract test v1 | API team |
| API v2 create order | Chưa có | Key và currency bắt buộc | Thêm positive/negative contract tests | API team + QA |
| Idempotency | Chưa kiểm tra | Retry cùng key không tạo đơn trùng | Thêm integration/concurrency tests | Checkout team |
| Coupon rule | Có thể kết hợp coupon với sale | Không cho kết hợp | Cập nhật decision table và boundary tests | Product + QA |
| Response parser | Đọc `total` | Đọc `amount.value/currency` | Cập nhật client contract tests | Consumer team |
| Error handling | Message tự do | Problem Details | Cập nhật error mapping tests | API/Client team |
| CI | Chạy v1 suite | Chạy v1 compatibility và v2 suite | Cập nhật matrix và artifact | CI owner |

Ma trận này giúp nhìn thấy thay đổi không chỉ ở test file. API consumer, parser, fixture, CI và dữ liệu cũng có thể bị ảnh hưởng.

## 16. Xác minh sau khi cải tổ

Chạy kiểm tra theo tầng và so sánh với baseline:

### Test discovery và selection

- Danh sách test ID trước/sau có được đối chiếu không?
- Test mới có được khám phá và chọn đúng job không?
- Test cũ bị loại có lý do và traceability không?
- Marker, tag, version filter và CI path có còn đúng không?

### Kết quả thực thi

- Unit, contract, integration và E2E test liên quan đã chạy chưa?
- Pass/fail/skip/xfail/xpass/deselected có thay đổi gì?
- Test có bị retry hoặc quarantine ngoài kế hoạch không?
- Có test nào pass nhưng không còn assertion kiểm tra requirement không?

### Coverage và behavior

- Mỗi requirement mới có test liên kết không?
- Các invariant cũ vẫn được bảo vệ không?
- Negative và boundary case đã được cập nhật không?
- v1 compatibility còn được kiểm tra đúng phạm vi không?
- Side effect như order/payment/event có được kiểm tra không?

### Bằng chứng

- Báo cáo runner, CI run ID, commit, API version và dataset được lưu.
- Contract diff và requirement mapping có thể truy vết.
- Defect còn mở, exception và rủi ro có owner.

## 17. Tiêu chí chấp nhận cải tổ

Không chấp nhận chỉ vì pipeline xanh. Ví dụ tiêu chí:

- Mọi thay đổi API/yêu cầu có impact analysis và người duyệt.
- Test disposition đã được ghi cho các test bị ảnh hưởng.
- Mỗi requirement trọng yếu có test hoặc lý do chấp thuận nếu kiểm tra thủ công.
- API v2 contract được xác minh cho request, response và error semantics.
- Idempotency, coupon rule và currency có positive, negative và boundary coverage phù hợp.
- API v1 compatibility được duy trì nếu v1 còn trong thời hạn hỗ trợ.
- Không có test quan trọng bị xóa, skip hoặc yếu assertion ngoài chủ đích.
- Test discovery, execution count và CI artifact đầy đủ.
- Defect còn mở được phân loại, owner và quyết định release rõ ràng.
- Có bằng chứng trước/sau và traceability tới change request.

Nếu yêu cầu chưa rõ hoặc contract chưa được phê duyệt, trạng thái phù hợp là Needs clarification/Blocked, không tự chọn expected result rồi đánh dấu hoàn tất.

## 18. Mẫu kế hoạch cải tổ test

```text
TEST REFACTOR PLAN

Change ID:
Requirement/API version:
Effective date:
API owner / Product owner:
QA lead:

CHANGE SUMMARY
- Added behavior:
- Changed behavior:
- Removed behavior:
- Compatibility/deprecation:

IMPACT
- Endpoints / consumers:
- Test suites / test IDs:
- Fixtures / factories / mocks:
- Test data / migrations:
- CI jobs / gates:

TEST DISPOSITION
- Keep:
- Update:
- Split:
- Replace:
- Retire:
- Preserve for compatibility:
- Needs clarification:

VALIDATION
- Contract tests:
- Positive / negative / boundary:
- Integration / regression:
- Compatibility:
- Discovery and result comparison:

ACCEPTANCE / RISKS
- Acceptance criteria:
- Open defects:
- Exceptions:
- Owner and due date:
- Evidence links:
- Final decision / approver:
```

Mẫu này có thể đặt trong pull request hoặc ticket change management. Không cần sao chép log dài vào kế hoạch; liên kết tới artifact và test report là đủ.

## 19. Ví dụ tổng hợp quyết định cho tình huống checkout

Sau impact analysis, nhóm phát hiện 24 test liên quan API tạo đơn. Kết quả phân loại:

| Disposition | Số test | Lý do |
|---|---:|---|
| Keep | 8 | Kiểm tra behavior không đổi như tồn kho và trạng thái đơn |
| Update | 7 | Assertion và request schema cần theo API v2 |
| Split | 3 | Test cũ trộn v1/v2 hoặc nhiều business rule |
| Replace | 2 | Test chỉ kiểm tra message tự do, thay bằng Problem Details contract test |
| Preserve as compatibility | 4 | API v1 vẫn được hỗ trợ trong giai đoạn chuyển tiếp |
| Retire | 0 | Chưa có test nào đủ căn cứ để xóa hoàn toàn |

Sau khi cập nhật, nhóm chạy v1 compatibility suite, v2 contract suite, pricing/coupon unit tests, checkout integration và regression E2E. Một test thiếu idempotency key trong v2 thất bại đúng như mong đợi; một test coupon sale item trả sai error type và tạo defect; các test v1 vẫn đạt. Nhóm chưa thể chấp thuận thay đổi cho đến khi defect error mapping được sửa và xác minh.

Quyết định này thể hiện rằng cải tổ test là công việc kiểm soát hợp đồng. Một test thất bại sau thay đổi có thể chỉ ra test expectation lỗi thời, nhưng cũng có thể là regression thật trong implementation mới. Phải đối chiếu với yêu cầu đã duyệt trước khi phân loại.

## 20. Checklist cải tổ test lỗi thời

### Hiểu thay đổi

- [ ] Có change request, API specification và acceptance criteria có version.
- [ ] Đã xác định behavior thêm, đổi, bỏ và behavior cần giữ.
- [ ] Đã làm rõ API version, compatibility và deprecation.
- [ ] Đã xác định consumer, dữ liệu và side effect bị ảnh hưởng.

### Cải tổ test

- [ ] Có traceability matrix requirement-to-test.
- [ ] Mỗi test bị ảnh hưởng có disposition rõ ràng.
- [ ] Assertion kiểm tra ý nghĩa nghiệp vụ và contract hiện hành.
- [ ] Có positive, negative, boundary và idempotency case phù hợp.
- [ ] Fixture/mock/factory được cập nhật theo contract mới nhưng không che negative case.
- [ ] Test version cũ được giữ nếu còn yêu cầu compatibility.
- [ ] Không xóa test hoặc làm yếu assertion chỉ để pipeline xanh.

### Xác minh và đóng

- [ ] Test discovery và danh sách test ID đã được đối chiếu.
- [ ] Unit, contract, integration, compatibility và regression suite phù hợp đã chạy.
- [ ] Pass/fail/skip/xfail và test chưa chạy được giải thích.
- [ ] CI artifact, commit, API version và evidence được lưu.
- [ ] Defect còn mở có owner, severity/priority và next action.
- [ ] Kết quả được review và có quyết định chấp thuận rõ ràng.

## Kết luận

Cải tổ test khi API hoặc yêu cầu thay đổi cần đi từ hợp đồng và mục tiêu nghiệp vụ tới test case cụ thể. Nhóm phải lập traceability, phân loại test cần giữ/sửa/tách/thay/loại bỏ, cập nhật assertion theo behavior mới và duy trì compatibility cho version còn được hỗ trợ. Sau đó, xác minh discovery, contract, negative/boundary behavior, integration, regression và CI bằng bằng chứng trước/sau. Cách làm này giúp test suite tiếp tục phản ánh yêu cầu hiện hành, đồng thời giữ lại các kiểm soát cần thiết cho hành vi cũ trong giai đoạn chuyển tiếp.
