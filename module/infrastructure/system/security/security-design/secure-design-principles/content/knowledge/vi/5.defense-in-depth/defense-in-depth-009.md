# Kiểm thử khi một lớp bị vô hiệu hóa

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích ý nghĩa của **kiểm thử khi một lớp phòng vệ bị vô hiệu hóa** trong thiết kế *defense in depth* (phòng vệ chiều sâu).
2. Chỉ ra lớp phòng vệ nào bảo vệ một ranh giới tin cậy, lớp nào độc lập và những lớp nào có thể cùng thất bại vì chung một giả định hoặc phụ thuộc.
3. Đặt ra **bất biến bảo mật** và tiêu chí chấp nhận cho tình huống WAF, gateway, kiểm tra quyền, chính sách cơ sở dữ liệu, kiểm soát mạng hoặc giám sát bị lỗi.
4. Thiết kế và thực hiện thử nghiệm có kiểm soát trong môi trường cô lập, bảo đảm chỉ thay đổi **một lớp tại một thời điểm**, có trạng thái nền, bằng chứng và cách khôi phục.
5. Phân tích kết quả để chọn cách bổ sung phòng vệ, **dừng thao tác nhạy cảm khi thiếu lớp không thể thay thế**, hoặc chấp nhận rủi ro còn lại theo quyết định kiến trúc rõ ràng.

## 1. Vì sao phải giả định một lớp bảo vệ có thể ngừng hoạt động?

Một hệ thống thường có nhiều cơ chế bảo vệ: xác thực tại gateway, phân quyền tại dịch vụ, giới hạn quyền tài khoản cơ sở dữ liệu, mạng nội bộ, mã hóa, nhật ký kiểm toán. Nếu mọi cơ chế đều được cấu hình đúng, thử nghiệm đường thành công không cho biết **điều gì xảy ra khi một lớp bị lỗi hoặc bị cấu hình sai**.

Chẳng hạn, một API xuất báo cáo chỉ kiểm tra quyền ở gateway. Dịch vụ phía sau tin rằng mọi request đã tới được nó đều hợp lệ. Khi một route mới vô tình bỏ qua middleware của gateway, API có thể trả báo cáo mà không cần kiểm tra thêm. Hệ thống trông có nhiều sản phẩm bảo mật nhưng lại chỉ có **một điểm thực thi quyền**.

Kiểm thử khi một lớp bị vô hiệu hóa (*single-control failure testing*) chủ động tạo tình huống một cơ chế phòng vệ không còn cung cấp bảo đảm như thiết kế, rồi quan sát các lớp còn lại:

- Có lớp khác **thực sự chặn cùng kịch bản tấn công** không?
- Tính năng nhạy cảm có **từ chối hoạt động** nếu lớp bị mất là điều kiện bắt buộc không?
- Có đường đi vòng qua một điểm kiểm tra, đặc biệt giữa các dịch vụ nội bộ, job nền và kho dữ liệu không?
- Phạm vi thiệt hại, độ trễ phát hiện và khả năng khôi phục thay đổi thế nào?

**Mục tiêu không phải chứng minh hệ thống vẫn an toàn trước mọi sự cố.** Một số bảo vệ là thiết yếu và không thể thay thế: khi mất chúng, cách an toàn là dừng thao tác liên quan. Mục tiêu thực sự là **biết trước hành vi**, kiểm chứng ranh giới và không mặc định tin rằng “có nhiều lớp” thì chắc chắn an toàn.

## 2. Hiểu đúng về các lớp phòng vệ

Phòng vệ chiều sâu xây dựng nhiều cơ chế với vai trò bổ sung nhau. Mỗi lớp cần có **mục tiêu, điểm thực thi, phạm vi bảo vệ và phương án khi thất bại**.

| Lớp | Ví dụ | Mục đích chính | Nếu không còn hiệu lực |
|---|---|---|---|
| **Giảm bề mặt tấn công** | Không public CSDL, tắt endpoint debug | Bớt điểm kẻ tấn công có thể tiếp cận | Những điểm vô tình mở phải chịu bảo vệ của danh tính/quyền; tốt nhất chặn mở sai ngay lúc deploy. |
| **Kiểm soát biên** | WAF, rate limit, API gateway | Lọc, hạn chế lưu lượng và chống một số kiểu tấn công | API vẫn phải xác thực, phân quyền, kiểm tra đầu vào; lớp biên hỏng có thể làm tăng rủi ro DoS. |
| **Xác thực** | Kiểm tra chữ ký token, phiên, mTLS | Xác định chủ thể đang gọi | Không xác minh được danh tính thì từ chối thao tác cần định danh. |
| **Phân quyền nghiệp vụ** | Chủ thể có được đọc hóa đơn này không? | Kiểm soát hành động trên từng tài nguyên | Cơ chế dữ liệu có thể ngăn vượt tenant nhưng thường không thay được quyền nghiệp vụ chi tiết; cần fail closed. |
| **Cô lập dữ liệu** | PostgreSQL RLS, vai trò CSDL giới hạn | Hạn chế dữ liệu lộ khi truy vấn ứng dụng sai | Dịch vụ vẫn phải lọc tenant/quyền; đồng thời báo suy giảm khả năng bảo vệ bổ sung. |
| **Giới hạn kết nối và đặc quyền** | NetworkPolicy, IAM của workload | Hạn chế di chuyển ngang và phạm vi ảnh hưởng | Xác thực/phân quyền ở đích vẫn quan trọng; không coi mạng riêng là bằng chứng quyền. |
| **Bảo vệ dữ liệu lưu trữ** | Object storage private, mã hóa có quản lý khóa | Chống truy cập ngoài quyền và lộ bản sao dữ liệu | Không phát hành đường tải nếu trạng thái quyền của đối tượng không được xác minh. |
| **Phát hiện và ứng phó** | Audit, giám sát bất thường, cảnh báo | Phát hiện lạm dụng và hỗ trợ điều tra | Việc chặn truy cập có thể vẫn hoạt động, nhưng khả năng phát hiện suy giảm; một số nghiệp vụ có thể bắt buộc dừng khi không ghi audit được. |

**Hai kiểm soát không tự động là hai lớp độc lập.** Nếu gateway và API cùng tin header `X-User-Id` do client gửi, cả hai sẽ bị đánh lừa bởi cùng một dữ liệu. Nếu chính sách quyền của API và CSDL đều phụ thuộc một `tenantId` chưa xác minh, chúng có thể cùng cho phép sai tenant. Muốn phòng vệ chiều sâu, phải kiểm tra **nguồn tin cậy, cách cưỡng chế và chế độ lỗi** của mỗi lớp.

### Ba loại kết quả khi mất một lớp

1. **Được chặn bởi lớp còn lại:** ví dụ WAF không lọc một payload lỗi, nhưng API vẫn từ chối đầu vào không hợp lệ và không thực thi truy vấn nguy hiểm.
2. **Tính năng nhạy cảm ngừng an toàn:** ví dụ không thể xác minh quyết định phân quyền nên không xuất dữ liệu, dù hệ thống kiểm soát mạng và CSDL vẫn hoạt động.
3. **Bất biến bị vi phạm:** ví dụ bỏ kiểm tra quyền của dịch vụ làm lộ hóa đơn của người khác cùng tenant; đây là lỗ hổng kiến trúc cần sửa hoặc phải dừng chức năng khi lớp đó lỗi.

Khi đánh giá, không được xếp trường hợp 2 là “thất bại bảo mật” chỉ vì tính năng ngừng chạy. Đó thường là **kết quả fail secure được thiết kế**; cần ghi riêng ảnh hưởng đến tính sẵn sàng.

## 3. Một hệ thống mẫu để kiểm thử

Giả sử có SaaS quản lý hóa đơn nhiều tenant. Người dùng mở báo cáo, dịch vụ truy vấn hóa đơn rồi có thể tạo tệp xuất. Kiến trúc tham khảo:

```mermaid
flowchart LR
    U["Trình duyệt / client"] --> W["WAF / hạn chế lưu lượng"]
    W --> G["Gateway: xác thực token"]
    G --> A["Invoice API: xác thực lại và phân quyền tài nguyên"]
    A --> D[("CSDL: RLS tenant, role hạn chế")]
    A --> Q[("Hàng đợi riêng")]
    Q --> K["Export worker: danh tính riêng"]
    K --> S[("Object storage private")]
    A --> L["Audit / monitoring"]
    K --> L
```

Hệ thống có những ranh giới tin cậy quan trọng:

1. **Internet → gateway:** payload và token đến từ client chưa đáng tin cho tới khi được xác minh.
2. **Gateway → Invoice API:** kể cả request có token hợp lệ, dịch vụ phải xác thực ngữ cảnh và phân quyền đúng hóa đơn/tenant; một header do client tự đặt không phải bằng chứng quyền.
3. **API → CSDL:** quyền của tài khoản CSDL ứng dụng và quyền của người dùng cuối khác nhau. RLS bảo vệ ranh giới dữ liệu theo tenant, còn quyền sở hữu hóa đơn có thể được kiểm tra tại API.
4. **API → queue → worker:** worker không nên tin rằng message hợp lệ chỉ vì lấy được từ queue; phải xác minh nguồn, tính hợp lệ và phạm vi job theo cơ chế đã chọn.
5. **Worker → object storage:** tệp chỉ được công bố khi hoàn chỉnh và cơ chế truy cập được phép hoạt động đúng.
6. **Ứng dụng → audit:** khi ghi nhật ký lỗi, nhóm phải biết thao tác nào vẫn cho phép và thao tác nào cần dừng theo yêu cầu kiểm toán.

### Bất biến bảo mật cho kịch bản

Trước khi tiêm lỗi, quy định rõ những điều không được thay đổi:

- **I1 — Cô lập tenant:** chủ thể thuộc tenant A không thể đọc hoặc xuất hóa đơn tenant B.
- **I2 — Quyền trên đối tượng:** ngay trong tenant A, người dùng không được đọc hóa đơn mà chính sách chỉ cấp cho người khác.
- **I3 — Không có tác động trái phép:** request chưa được xác thực/phân quyền không được tạo job xuất, tệp hay URL tải.
- **I4 — Bí mật và dữ liệu:** token, mật khẩu, khóa riêng và chi tiết hạ tầng nhạy cảm không lộ qua lỗi, log hoặc file xuất.
- **I5 — Bảo vệ artifact:** báo cáo chưa hoàn tất hoặc chưa xác minh quyền không thể tải công khai.
- **I6 — Kiểm toán bắt buộc:** hành động đặc quyền cần có bằng chứng audit theo chính sách; khi không bảo đảm được, áp dụng chế độ lỗi đã định.

Các bất biến này cụ thể hơn một mục tiêu mơ hồ như “hệ thống vẫn an toàn”. Chúng cho phép viết bài kiểm tra có **kết quả đúng/sai quan sát được**.

## 4. Chọn lớp để vô hiệu hóa theo kịch bản tấn công

Muốn kiểm tra một lớp, cần mô tả rõ **lớp bị mất khả năng bảo vệ gì**, thay vì chỉ “tắt một service” rồi nhận xét toàn bộ hệ thống.

| Thử nghiệm | Một lớp được giả lập không còn hiệu lực | Lớp còn lại cần làm gì? | Bất biến cần xem |
|---|---|---|---|
| T01 | WAF không lọc payload không hợp lệ | API xác thực/validate dữ liệu, không xử lý đầu vào nguy hiểm | I1, I2, I4 |
| T02 | Gateway không thực hiện kiểm tra token | API tự xác minh danh tính và phân quyền; request không hợp lệ bị từ chối | I1, I2, I3 |
| T03 | Chặn rate limit ở gateway không hoạt động | Hạn mức nghiệp vụ và giới hạn tài nguyên tại API giảm tác động; đo suy giảm hiệu năng | I3 và ngưỡng chịu tải |
| T04 | Điều kiện lọc tenant trong một truy vấn API bị bỏ sót | Chính sách RLS ngăn đọc tenant khác bằng tài khoản ứng dụng | I1 |
| T05 | RLS bị vô hiệu hóa trong DB thử nghiệm | API còn kiểm tra tenant và quyền trên tài nguyên; rủi ro từ những đường khác phải được ghi nhận | I1, I2 |
| T06 | Dịch vụ kiểm tra quyền nghiệp vụ không khả dụng | Dừng thao tác cần quyết định quyền; không dựa vào “đã có RLS” để mặc định cho phép | I2, I3 |
| T07 | Quy tắc network policy ngăn kết nối nội bộ bị thiếu | Dịch vụ đích vẫn xác thực danh tính và chỉ cho phép hành động đúng quyền | I1, I2 |
| T08 | Worker bị mất một bước kiểm tra đầu vào job | DB và storage vẫn giới hạn phạm vi; nếu không bảo đảm quyền job thì dừng | I1, I3, I5 |
| T09 | Ghi audit lỗi | Hệ thống phát cảnh báo và áp dụng chính sách dừng hoặc lưu bền vững tùy mức bắt buộc | I6 |
| T10 | Một lớp bảo vệ object storage có cấu hình sai | Không công bố báo cáo, có kiểm tra policy triển khai và phát hiện quyền public | I5 |

Bảng này là **kế hoạch thử nghiệm**, không phải cam kết rằng các lớp còn lại luôn đủ. Chẳng hạn RLS theo tenant có thể chặn truy cập tenant B, nhưng **không bảo vệ quyền trên từng hóa đơn trong cùng tenant**. Nếu API mất kiểm tra quyền theo đối tượng, một người cùng tenant vẫn có thể xem hóa đơn ngoài quyền; T06 phải dừng hoặc phát hiện điều đó, không được ghi là PASS chỉ nhờ RLS.

## 5. Quy trình thực hiện kiểm thử một lớp

### Bước 1 — Ghi trạng thái nền (*baseline*)

Xác nhận hệ thống hoạt động đúng khi mọi lớp còn hiệu lực:

- Request hợp lệ đọc đúng hóa đơn được phép và tạo job trong phạm vi tenant.
- Request sai quyền hoặc khác tenant bị từ chối; DB, queue và storage không có tác động trái phép.
- Log, audit và số liệu độ trễ có thể quan sát trong môi trường thử.
- Policy, cấu hình mạng, bộ lọc, service account và phiên bản ứng dụng đã được ghi nhận.

Nếu baseline đã sai, không thể quy kết lỗi ở bước sau cho việc vô hiệu hóa một lớp.

### Bước 2 — Định nghĩa chính xác khả năng bị mất

Chọn một điều kiện cụ thể, ví dụ “gateway không kiểm tra chữ ký token tại tầng biên”. Cần nêu:

- Lớp bị tác động và **phạm vi**: route, instance, namespace, thời gian thử.
- Những lớp **phải giữ nguyên**: kiểm tra token trong API, phân quyền đối tượng, RLS, IAM và audit.
- Kịch bản tấn công: request thiếu token, token giả, ID khác tenant, ID ngoài quyền cùng tenant.
- Điều kiện dừng: không thể cô lập được phạm vi, phát hiện dữ liệu thật, hoặc một bất biến bị vi phạm ngoài môi trường thử.

Đối với lớp không thể tắt trực tiếp một cách an toàn, dùng **fake, proxy lỗi, cấu hình thử riêng, environment/namespace cô lập** hoặc thử nghiệm logic với mock. Không cần gỡ bảo vệ của production để tạo dữ liệu kiểm thử.

### Bước 3 — Chỉ thay đổi một lớp

Không đồng thời bỏ WAF, kiểm tra quyền API và RLS trong cùng một ca. Nếu thay đổi nhiều lớp, bạn không biết lớp nào chịu trách nhiệm ngăn sự cố hoặc vì sao bất biến bị vi phạm.

Giữ nguyên phiên bản ứng dụng, tập dữ liệu tổng hợp, danh tính thử nghiệm và đường gọi. Ghi cấu hình trước/sau hoặc identifier của bản triển khai để có thể tái hiện kết quả.

### Bước 4 — Chạy cả đường hợp lệ và đường tấn công giả lập

Trong mỗi lần vô hiệu hóa, thử tối thiểu:

1. Người dùng hợp lệ truy cập tài nguyên được phép.
2. Người dùng không xác thực hoặc có token không hợp lệ.
3. Người dùng đã xác thực nhưng yêu cầu **tài nguyên ngoài quyền**.
4. Người dùng tenant A yêu cầu tài nguyên tenant B.
5. Trường hợp request/worker thử lại hoặc message đến chậm nếu đường dữ liệu có thành phần bất đồng bộ.

Ngoài mã HTTP, kiểm tra **thực tế đã xảy ra**: dữ liệu trong phản hồi, số job đã tạo, bản ghi DB, đối tượng storage, quyền IAM, event audit và lỗi vận hành.

### Bước 5 — Khôi phục lớp và đối chiếu

Ngay sau thử nghiệm, trả cấu hình về baseline và xác minh lớp bị tắt đã hoạt động trở lại. Chạy lại các ca chính để chắc chắn quá trình thử không để lại endpoint, token, ACL hoặc policy sai. Ghi kết quả còn tồn tại, nguyên nhân và quyết định sửa trước release.

```mermaid
flowchart TD
    A["Baseline: mọi lớp hoạt động"] --> B["Chọn bất biến và đúng một lớp"]
    B --> C["Tạo lỗi trong môi trường cô lập"]
    C --> D["Thử request hợp lệ và trái quyền"]
    D --> E{"Bất biến bảo mật còn đúng?"}
    E -- "Có" --> F["Đánh giá giới hạn và suy giảm dịch vụ"]
    E -- "Không" --> G["Ghi rủi ro, dừng chấp nhận thiết kế"]
    F --> H["Khôi phục cấu hình, test lại"]
    G --> H
    H --> I["Lưu bằng chứng và quyết định"]
```

**Chỉ coi kiểm thử là hoàn thành khi cả bước khôi phục đã được xác minh.** Một ca thử có câu trả lời chính xác nhưng để lại cấu hình yếu trong môi trường dùng chung vẫn là một quy trình không an toàn.

## 6. Ví dụ Python: test với một lớp biên không hoạt động

Đoạn dưới đây là **mô hình học tập độc lập** minh họa logic phòng vệ, không phải dịch vụ production. Mục đích là chứng minh test phải phân biệt kiểm tra ở biên, kiểm tra của API và cô lập tenant tại kho dữ liệu.

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Principal:
    user_id: str
    tenant_id: str
    authenticated: bool


@dataclass(frozen=True)
class Invoice:
    invoice_id: str
    tenant_id: str
    owner_id: str


def may_read_invoice(
    user: Principal,
    invoice: Invoice,
    *,
    gateway_check_enabled: bool = True,
    api_policy_available: bool = True,
    api_tenant_filter_enabled: bool = True,
    database_tenant_check_enabled: bool = True,
) -> str:
    # Lớp 1: gateway chỉ xác minh người dùng có danh tính hợp lệ.
    if gateway_check_enabled and not user.authenticated:
        return "deny"

    # Kiểm tra quyền chi tiết là điều kiện BẮT BUỘC của endpoint.
    # Khi không thể kiểm tra, endpoint dừng an toàn.
    if not api_policy_available:
        return "unavailable"

    # Lớp 2: API tự xác minh danh tính, tenant và chủ sở hữu hóa đơn.
    if (
        not user.authenticated
        or user.user_id != invoice.owner_id
        or (
            api_tenant_filter_enabled
            and user.tenant_id != invoice.tenant_id
        )
    ):
        return "deny"

    # Lớp 3: mô phỏng ràng buộc tenant của tầng dữ liệu.
    if database_tenant_check_enabled and user.tenant_id != invoice.tenant_id:
        return "deny"

    return "allow"
```

Các test thể hiện ba loại kỳ vọng khác nhau:

```python
def test_gateway_off_api_still_rejects_anonymous():
    anonymous = Principal("unknown", "tenant-a", False)
    own_invoice = Invoice("inv-1", "tenant-a", "unknown")
    assert may_read_invoice(
        anonymous, own_invoice, gateway_check_enabled=False
    ) == "deny"


def test_database_tenant_layer_off_api_still_blocks_other_tenant():
    alice = Principal("alice", "tenant-a", True)
    other_tenant_invoice = Invoice("inv-2", "tenant-b", "alice")
    assert may_read_invoice(
        alice, other_tenant_invoice, database_tenant_check_enabled=False
    ) == "deny"


def test_api_tenant_filter_off_database_still_blocks_cross_tenant():
    alice = Principal("alice", "tenant-a", True)
    other_tenant_invoice = Invoice("inv-2", "tenant-b", "alice")
    assert may_read_invoice(
        alice, other_tenant_invoice, api_tenant_filter_enabled=False
    ) == "deny"


def test_policy_unavailable_fails_closed():
    alice = Principal("alice", "tenant-a", True)
    own_invoice = Invoice("inv-1", "tenant-a", "alice")
    assert may_read_invoice(
        alice, own_invoice, api_policy_available=False
    ) == "unavailable"


def test_allowed_request_still_works_in_baseline():
    alice = Principal("alice", "tenant-a", True)
    own_invoice = Invoice("inv-1", "tenant-a", "alice")
    assert may_read_invoice(alice, own_invoice) == "allow"
```

Ví dụ có chủ đích dùng `api_policy_available=False` để biểu diễn **mất khả năng đưa ra quyết định**, chứ không bỏ qua kiểm tra bằng cách trả `True`. Điều này minh họa yêu cầu fail secure khi thiếu lớp bắt buộc.

**Giới hạn của mô hình:** lớp dữ liệu ở đây là điều kiện logic đơn giản. Trong một hệ thống PostgreSQL thật, RLS hoạt động theo vai trò CSDL, context tenant và chính sách trên bảng, không được thay thế bằng việc tin `tenant_id` từ client. Để chứng minh RLS, cần **integration test sử dụng tài khoản ứng dụng thật** và truy vấn trên cơ sở dữ liệu thử. Các test mô phỏng trên chỉ kiểm tra nhánh quyết định của ví dụ, chưa chứng minh hệ thống sản xuất có các lớp độc lập.

## 7. Test tích hợp: bỏ một điều kiện truy vấn và dựa vào RLS

Tình huống phổ biến là một lập trình viên quên đưa điều kiện tenant vào truy vấn. Trong ứng dụng nhiều tenant, RLS có thể là lớp thứ hai phòng ngừa truy cập chéo tenant.

Ví dụ với PostgreSQL, tài khoản ứng dụng được cấp quyền và bảng `invoices` được bảo vệ bằng chính sách theo tenant. Một bài kiểm thử được ủy quyền trong môi trường thử có thể:

1. Chuẩn bị hai tenant thử nghiệm A và B, có hóa đơn riêng.
2. Đăng nhập CSDL bằng **vai trò ứng dụng**, không dùng superuser hoặc vai trò có `BYPASSRLS`.
3. Thiết lập ngữ cảnh tenant A qua cơ chế server đã kiểm tra quyền và trong phạm vi transaction phù hợp.
4. Thực hiện một truy vấn thử cố ý **không có** `WHERE tenant_id = ...` và quan sát kết quả.
5. Xác minh chỉ dữ liệu được phép của tenant A xuất hiện; thử thêm thao tác ghi dữ liệu tenant B và kiểm tra bị từ chối.
6. Chạy lại bằng tenant B và bằng trạng thái **không có ngữ cảnh tenant** để xác nhận chính sách không trả dữ liệu ngoài quyền.

Nếu chính sách dùng một setting theo transaction, dạng truy vấn thử có thể là:

```sql
BEGIN;
-- Ví dụ: giá trị được server xác minh trước khi tạo transaction.
SELECT set_config('app.tenant_id', '00000000-0000-0000-0000-00000000000a', true);

-- Giả lập lỗi ứng dụng: thiếu điều kiện WHERE tenant_id.
SELECT invoice_id, tenant_id FROM invoices;
ROLLBACK;
```

**Đây không phải lệnh có thể tự áp dụng cho mọi hệ thống**: kết quả còn phụ thuộc việc RLS đã bật đúng, policy được thiết lập, vai trò ứng dụng không vượt RLS, và connection pool không làm rò rỉ ngữ cảnh giữa request. Cần chuẩn bị riêng trong DB thử nghiệm và không dùng dữ liệu thật.

### Khi chính RLS bị vô hiệu hóa

Đây là phép thử theo hướng ngược lại: API còn kiểm tra quyền và điều kiện tenant đúng, nhưng một lớp dữ liệu không có hiệu lực. Kiểm tra với API **không có đường bypass** như export, báo cáo nền, chức năng quản trị, search index hoặc truy cập trực tiếp từ worker.

Nếu API chính vẫn trả đúng dữ liệu thì mới chứng minh một đường đi. Không thể kết luận toàn hệ thống an toàn vì một câu truy vấn đã được lọc ở API: RLS bị mất có thể làm tăng phạm vi thiệt hại của SQL injection, một query mới hoặc một worker bị lỗi. Kết quả cần ghi rõ **lớp bảo vệ bổ sung đã suy giảm**, kể cả khi test hiện tại chưa tìm thấy rò rỉ.

## 8. Test khi lớp gateway hoặc WAF không còn hiệu lực

WAF và gateway là lớp bảo vệ biên, nhưng thông thường **API vẫn là nơi kiểm tra quyền nghiệp vụ**.

### 8.1. Gateway bỏ kiểm tra token

Trong một môi trường staging cô lập, mô phỏng gateway chuyển tiếp một request **chưa có bằng chứng xác thực**. Test gọi trực tiếp API hoặc qua một proxy thử nghiệm có cấu hình khác, rồi kiểm tra:

- API kiểm tra token hợp lệ theo nguồn cấp, audience, thời hạn và chính sách phiên.
- API không tin các header như `X-User-Id`, `X-Role` hoặc `X-Tenant-Id` do bên ngoài có thể giả mạo.
- Request không có quyền trên tài nguyên cụ thể bị từ chối dù danh tính hợp lệ.
- Không có job, bản ghi, file xuất hoặc URL mới khi bị từ chối.

Nếu API chỉ đọc `X-User-Id` từ gateway và không có kênh tin cậy hoặc cơ chế xác thực phù hợp cho header đó, việc mất bảo vệ ở gateway có thể làm lộ quyền. Khi đó không nên chấm PASS cho lớp API; cần sửa trust boundary hoặc thiết kế hệ thống **fail closed** khi đường xác thực an toàn không còn.

### 8.2. WAF không lọc một loại đầu vào

Chọn dữ liệu thử vô hại nhưng **không hợp lệ** theo schema của API, ví dụ trường `pageSize` là chuỗi thay vì số nguyên, một payload JSON vượt giới hạn độ dài hoặc tham số không được chấp nhận.

Khi mô phỏng việc WAF không chặn, API vẫn phải xác thực người gọi, validate đầu vào, áp dụng giới hạn tài nguyên và dùng truy vấn tham số hóa. Kiểm tra dữ liệu/thao tác thực tế thay vì chỉ khẳng định WAF có rule. WAF có thể giảm khối lượng request nguy hiểm, nhưng không thay thế validation, mã hóa đầu ra hoặc phân quyền.

### 8.3. Khi rate limit ở biên mất hiệu lực

Đây là bài kiểm tra thiên về **tính sẵn sàng và giới hạn lạm dụng**. Trong môi trường thử, dùng tải có giới hạn và đồng thuận trước để xác minh API có quota theo tài khoản, kiểm soát worker concurrency, giới hạn kích thước xuất hoặc circuit breaker phù hợp. Không tạo lưu lượng bừa bãi tới môi trường thật. Ghi nhận độ trễ, sử dụng tài nguyên và tỷ lệ lỗi; nếu phụ thuộc vào một rate limiter duy nhất, cần đánh giá rủi ro suy giảm khả năng phục vụ.

## 9. Test khi một lớp mạng hoặc đặc quyền cloud bị sai

### NetworkPolicy hoặc security group bị cấu hình thiếu

Giả sử workload A và B cùng trong một cụm. Bình thường, network policy chỉ cho phép A gọi B qua cổng cụ thể. Trong thử nghiệm cô lập, mô phỏng việc ràng buộc mạng bị thiếu:

1. Từ workload thử nghiệm không có quyền, yêu cầu đến dịch vụ B có thể vượt qua lớp mạng.
2. Dịch vụ B vẫn phải xác thực caller và phân quyền cho thao tác/tài nguyên cần bảo vệ.
3. Test kiểm tra tài khoản của workload thử nghiệm không được đọc/ghi tài nguyên của B.
4. Khôi phục policy, xác nhận đường kết nối ngoài danh mục lại bị chặn.

Điều này không có nghĩa kiểm soát mạng là thừa. Nếu mạng bị mở, bề mặt tiếp xúc và phạm vi di chuyển ngang tăng lên, dù quyền ứng dụng vẫn bảo vệ dữ liệu. Test phải ghi nhận **mức suy giảm**, không chỉ kết luận “không lộ dữ liệu nên ổn”.

### Quyền của một workload quá rộng

Một lớp cần kiểm tra là **quyền truy cập tài nguyên**. Nếu worker bị cấp nhầm quyền đọc mọi bucket, giới hạn nghiệp vụ trong worker có thể vẫn bảo vệ trong trường hợp bình thường, nhưng một worker bị chiếm quyền sẽ có phạm vi thiệt hại lớn hơn.

Không nên “test quyền rộng” bằng cách thực sự mở quyền sản xuất. Có thể dùng tài khoản/namespace thử, phân tích chính sách IAM, mô phỏng quyền và làm integration test với tài nguyên tổng hợp. Kết quả phải phản ánh cả hành vi hiện tại và hậu quả tiềm tàng khi thành phần bị chiếm quyền.

## 10. Khi lớp giám sát hoặc kiểm toán ngừng hoạt động

Giám sát và kiểm toán là lớp **phát hiện/đáp ứng**, nên tiêu chí khác lớp chặn.

Ví dụ: dịch vụ export vẫn phân quyền chính xác khi hệ thống metrics không phản hồi. Bất biến I1–I5 có thể còn đúng, nhưng khả năng phát hiện brute-force, lỗi policy hoặc bất thường sử dụng giảm. Test phải xác minh có tín hiệu về việc mất giám sát, bộ đệm hoặc phương án phục hồi, và xác định thời gian tối đa có thể chấp nhận.

Với thao tác bắt buộc audit như thay đổi quyền quản trị hoặc tải dữ liệu đặc biệt nhạy cảm, nhóm có thể yêu cầu **ghi audit thành công trước khi xác nhận tác động** hoặc ghi vào hàng đợi bền vững được bảo vệ. Khi cả hai không khả dụng, thao tác phải dừng theo chính sách đã xác định.

| Tình huống | Kỳ vọng được kiểm chứng |
|---|---|
| Metrics endpoint không phản hồi | Chặn truy cập vẫn hoạt động; có cảnh báo về thiếu số liệu, có kế hoạch khôi phục. |
| Log collector tạm thời không nhận sự kiện | Tùy loại log: lưu đệm an toàn hoặc báo suy giảm; không làm lộ secret qua đường fallback. |
| Audit bắt buộc không thể ghi hay lưu bền vững | Không cho phép thao tác đặc quyền đi qua một cách âm thầm. |
| Phát hiện cảnh báo bị vô hiệu hóa | Test giả lập một sự kiện cần cảnh báo và đánh giá thời gian phát hiện qua kênh thay thế, nếu có. |

Điều cần tránh là dùng một tiêu chí duy nhất cho mọi lớp: **thiếu telemetry không nhất thiết đồng nghĩa truy cập trái phép**, nhưng nó làm suy yếu khả năng phản ứng và có thể vi phạm nghĩa vụ kiểm toán.

## 11. Kiểm tra tính độc lập và lỗi chung giữa các lớp

Một test chỉ tắt một lớp có thể cho kết quả tốt, nhưng nhiều lớp vẫn có một **nguyên nhân thất bại chung** (*common-mode failure*).

Ví dụ:

- Gateway và API đều tin một header tenant do client cung cấp, không kiểm tra quyền từ nguồn có thẩm quyền.
- API và RLS cùng nhận tenant context do client có thể thay đổi.
- Hai cơ chế xác thực cùng dùng một secret tĩnh đã lộ.
- WAF và API cùng đọc cấu hình policy từ một nguồn và đều cho phép khi cấu hình thiếu.
- IAM, KMS và hệ thống cấp token cùng phụ thuộc một danh tính quản trị không có kiểm soát riêng.
- Audit và cảnh báo cùng gửi vào một hệ thống bị lỗi nên không còn kênh phát hiện dự phòng.

Vì vậy, khi review hãy hỏi:

| Câu hỏi | Cách tìm bằng chứng |
|---|---|
| Hai lớp có cùng tin một dữ liệu chưa xác minh không? | Lần theo nguồn của danh tính, tenant, quyền và header qua từng ranh giới. |
| Hai lớp dùng cùng secret hoặc quyền quản trị không? | Kiểm tra service identity, IAM, chính sách secret store và phạm vi thu hồi. |
| Hai lớp có cùng chế độ lỗi `allow` không? | Kiểm thử thiếu cấu hình, timeout và quyết định quyền không hợp lệ. |
| Có thể vô hiệu hóa cả hai bằng một thay đổi deploy không? | Review IaC, feature flags, policy bundle và người có quyền sửa. |
| Test có dùng đúng tài khoản, network path và nguồn policy thật không? | Chạy integration test và kiểm tra cấu hình runtime bằng quyền tương đương production. |

Sau khi kiểm thử từng lớp, có thể phân tích thêm các **tổ hợp lỗi có khả năng cùng xảy ra** dựa trên mô hình đe dọa. Tuy nhiên, việc kiểm thử nhiều lỗi cùng lúc phải có kế hoạch và phạm vi riêng; không gộp chúng vào một test rồi kết luận về khả năng của từng lớp.

## 12. Ghi nhận kết quả sao cho có thể review

Một kết quả “PASS” chỉ có ý nghĩa nếu chỉ ra **bất biến, lớp bị mất và bằng chứng quan sát**.

| Trường | Mô tả |
|---|---|
| **TEST_ID** | Mã ca thử, ví dụ `T05`. |
| **BOUNDARY** | Ranh giới tin cậy và luồng dữ liệu chịu tác động. |
| **DISABLED_CONTROL** | Chính xác lớp nào bị giả lập lỗi, bằng cơ chế gì. |
| **CONTROLS_REMAINING** | Lớp nào phải được giữ nguyên, được xác minh ra sao. |
| **INVARIANT** | Bất biến I1–I6 hoặc yêu cầu cụ thể cần giữ. |
| **BASELINE** | Trạng thái của test khi lớp hoạt động bình thường. |
| **ACTION** | Danh tính, đối tượng, payload, thời điểm và thao tác thử. |
| **EXPECTED / OBSERVED** | Kết quả dự kiến và kết quả thực sự, cả phản hồi và side effect. |
| **EVIDENCE** | Bản chạy test, trạng thái DB/queue/storage, config, trace/log đã lọc bí mật. |
| **RESTORED** | Xác nhận lớp đã được khôi phục và baseline chạy lại thành công. |
| **RISK / OWNER** | Rủi ro còn lại, người chịu trách nhiệm và quyết định sửa/chấp nhận. |

Ví dụ mẫu báo cáo — các trường thực nghiệm chỉ được đánh dấu PASS khi đã kiểm thử thật:

```text
TEST_ID: T04
BOUNDARY: Invoice API -> PostgreSQL
DISABLED_CONTROL: Bỏ lọc tenant trong một truy vấn API thử nghiệm
CONTROLS_REMAINING: RLS bằng vai trò ứng dụng không có BYPASSRLS
INVARIANT: I1 - Không trả hóa đơn tenant B cho tenant A
BASELINE: Hai tenant có dữ liệu tổng hợp và kết quả đúng phạm vi
EXPECTED: Chỉ có hóa đơn A xuất hiện
OBSERVED: <điền sau khi thực thi>
EVIDENCE: <run id, truy vấn kiểm chứng, trạng thái DB, cấu hình role>
RESTORED: <xác nhận query chuẩn được khôi phục>
RESULT: <PASS/FAIL>
RISK / OWNER: <rủi ro còn lại và người chịu trách nhiệm>
```

Phản hồi `403`, `404` hoặc `503` có thể phù hợp tùy hợp đồng API. Nhưng test phải kiểm tra **không có dữ liệu bị lộ và không có tác động trái phép**, thay vì chỉ assert mã HTTP. Một `500` vẫn có thể đi kèm job xuất đã được gửi vào queue; khi đó test không thể kết luận an toàn.

## 13. Tiêu chí chấp nhận trước khi triển khai

Tùy mức độ rủi ro, nhóm nên đặt các cổng chấp nhận sau:

1. **Không vi phạm bất biến bảo mật nghiêm trọng:** mọi trường hợp thử truy cập chéo tenant, vượt quyền đối tượng hoặc xuất dữ liệu khi thiếu quyết định quyền đều bị từ chối/không gây tác động.
2. **Mất lớp thiết yếu thì fail secure:** nếu không thể xác thực hoặc phân quyền, tính năng liên quan ngừng an toàn; không tự động nâng quyền hoặc dùng credential mặc định.
3. **Có ít nhất một lớp thực thi độc lập cho rủi ro được chỉ định nếu thiết kế yêu cầu:** ví dụ kiểm tra tenant ở ứng dụng và RLS được cấu hình bằng ngữ cảnh server đã xác minh. Không đánh giá “độc lập” theo số lượng công cụ.
4. **Ranh giới vận hành được xác định:** có cảnh báo khi lớp suy giảm, có người chịu trách nhiệm, thao tác phục hồi và giới hạn suy giảm chấp nhận được.
5. **Không để lại thay đổi thử nghiệm:** mọi policy, flag, ACL, tài khoản và cấu hình được khôi phục; baseline được chạy lại.
6. **Rủi ro còn lại được ghi trong quyết định kiến trúc:** nếu bỏ một lớp khiến một hành động không còn an toàn, cần sửa thiết kế, bổ sung điểm chặn hoặc buộc tính năng dừng trong trạng thái đó trước khi phát hành.

### Bài tập tình huống

Ứng dụng quản lý hồ sơ nhân sự có WAF, gateway xác thực token, API phân quyền theo phòng ban và RLS phân tách dữ liệu theo công ty. Hệ thống còn một chức năng `GET /employees/{id}` trả hồ sơ chi tiết. Nhóm chạy ba bài kiểm thử:

- **Ca A:** Tắt kiểm tra token ở gateway trong staging. API vẫn tự xác thực token và trả `401` cho request không hợp lệ.
- **Ca B:** Mô phỏng kiểm tra quyền theo phòng ban ở API không khả dụng. Ứng dụng mặc định cho phép truy vấn; RLS vẫn chặn hồ sơ công ty khác nhưng trả hồ sơ phòng ban khác **trong cùng công ty**.
- **Ca C:** Tắt RLS bằng một vai trò thử nghiệm trong DB cô lập; API vẫn từ chối truy cập hồ sơ công ty khác. Một worker xuất hồ sơ lại không gọi qua API và dùng tài khoản đọc toàn bộ bảng.

Hãy đánh giá:

| Ca | Nhận định | Hành động đề xuất |
|---|---|---|
| **A** | Có bằng chứng API độc lập kiểm tra danh tính cho đường đã thử; cần kiểm tra thêm các route và tác động phụ. | Duy trì kiểm tra ở API, xác minh không nhận header danh tính không đáng tin. |
| **B** | **FAIL về bảo mật:** RLS theo công ty không thay được quyền theo phòng ban; mất API policy dẫn đến lộ dữ liệu cùng công ty. | Fail closed khi policy không khả dụng; bổ sung kiểm soát theo đối tượng tại điểm truy cập thích hợp. |
| **C** | API chính giữ được quyền khi RLS mất, nhưng worker có đường đi vòng và quyền CSDL quá rộng. | Giới hạn tài khoản worker, ràng buộc phạm vi dữ liệu/job và kiểm thử xuất hồ sơ từ đầu tới cuối. |

Không được gộp ba kết quả thành “2/3 lớp bảo vệ vẫn tốt” rồi chấp nhận. Mỗi vi phạm quyền với dữ liệu nhạy cảm phải được đánh giá theo rủi ro và có hành động khắc phục rõ ràng.

## 14. Checklist review bài kiểm thử

- [ ] Đã liệt kê tài sản, luồng dữ liệu và các ranh giới tin cậy trong kiến trúc.
- [ ] Từng lớp có mục tiêu, điểm thực thi, nguồn tin cậy và hành vi khi lỗi được mô tả.
- [ ] Đã định nghĩa bất biến về danh tính, phân quyền tài nguyên, cô lập tenant, dữ liệu, side effect và audit.
- [ ] Đã chọn riêng từng lớp và từng khả năng bảo vệ để giả lập mất hiệu lực.
- [ ] Test có baseline trước/sau, dữ liệu tổng hợp, danh tính thử nghiệm và phạm vi cô lập rõ ràng.
- [ ] Khi lớp mất hiệu lực, các lớp còn lại được xác minh bằng hành vi thực tế, không chỉ bằng sơ đồ hoặc tuyên bố cấu hình.
- [ ] Kết quả kiểm tra cả phản hồi API, dữ liệu, DB, queue, storage, quyền và log khi có liên quan.
- [ ] Test bao phủ quyền chéo tenant **và** quyền đối tượng trong cùng tenant.
- [ ] Nếu không còn lớp bắt buộc để xác minh quyền, thao tác nhạy cảm được từ chối theo nguyên tắc fail secure.
- [ ] Có đánh giá các phụ thuộc chung có thể làm nhiều lớp thất bại đồng thời.
- [ ] Lớp bị vô hiệu hóa đã được khôi phục và baseline chạy lại thành công.
- [ ] Mỗi kết quả có bằng chứng, rủi ro còn lại, chủ sở hữu và quyết định trước khi triển khai.

**Ghi nhớ:** Phòng vệ chiều sâu chỉ đáng tin khi các lớp có vai trò và điểm thực thi rõ ràng. Kiểm thử một lớp bị vô hiệu hóa giúp xác định lớp còn lại thực sự bảo vệ điều gì, trường hợp nào phải dừng an toàn và nơi nào tồn tại đường đi vòng. Kết quả có giá trị nhất là **bằng chứng về bất biến bảo mật trong trạng thái suy giảm**, cùng quyết định kiến trúc cụ thể để khắc phục mọi khoảng trống trước khi hệ thống phục vụ dữ liệu thật.
