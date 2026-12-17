# Thiết lập điều kiện hợp nhất và điều kiện tạo bản phát hành

> **Trọng tâm bài học:** Thiết kế hai cổng độc lập để xét thay đổi nguồn trước hợp nhất và xét đúng tạo tác trước phát hành. **Nguyên tắc cốt lõi:** Chỉ chấp nhận khi đủ bằng chứng máy và phê duyệt con người, còn hiệu lực và khớp toàn bộ định danh ứng viên; thiếu hoặc sai một điều kiện phải từ chối có lý do.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Viết điều kiện hợp nhất và phát hành dưới dạng tiêu chí kiểm chứng được, thay vì câu “CI phải xanh”.
- Phân biệt revision nguồn được duyệt, đối tượng tích hợp được kiểm thử và tạo tác thực sự được chấp nhận phát hành.
- Thiết kế chính sách đóng khi thiếu bằng chứng: thiếu, đang chờ, hết hạn, bị thu hồi hoặc sai đối tượng đều chưa được phép tiếp tục.
- Giải thích vì sao thay đổi mã, phụ thuộc, công thức dựng hoặc tạo tác làm mất hiệu lực các kết quả liên quan.
- Đọc một mô hình Python thuần dữ liệu và dự đoán cả trường hợp được chấp nhận lẫn bị từ chối.

Một ứng dụng Python có thể vượt qua kiểm thử trên nhánh làm việc nhưng vẫn chưa đủ điều kiện hợp nhất. Một thay đổi đã hợp nhất cũng chưa chắc đủ điều kiện phát hành: gói wheel có thể được dựng từ bản mã khác, kiểm thử cài đặt có thể chưa chạy trên chính gói đó, hoặc người chịu trách nhiệm chưa duyệt ứng viên phát hành.

Bài học này xây dựng hai **cổng chấp nhận** độc lập trong quy trình tích hợp liên tục của `PYTHON_APPLICATION_DEVELOPMENT`: cổng hợp nhất bảo vệ nhánh đích; cổng phát hành bảo vệ quyết định đưa một tạo tác cụ thể tới người dùng. Trọng tâm là định nghĩa bằng chứng, ràng buộc bằng chứng với đúng đối tượng, từ chối đúng lý do và hủy hiệu lực khi đối tượng thay đổi.

> Phạm vi thực hành: toàn bộ dự án, danh tính, phiên bản, revision, dấu băm và kết quả bên dưới đều là dữ liệu tổng hợp, chỉ dùng để suy luận ngoại tuyến. Không sửa kho mã thật, không bật CI, không tạo tag hoặc bản phát hành, không tải gói lên kho phân phối, không triển khai dịch vụ và không dùng thông tin xác thực. Các quyết định `ALLOW` trong ví dụ không thực hiện hành động nào.

## 1. Hai quyết định có hai phạm vi

### Cổng hợp nhất

Câu hỏi của cổng này là: **Có được đưa tập thay đổi đã duyệt vào nhánh đích ở trạng thái hiện tại hay không?**

Bằng chứng thường gồm kiểm tra định dạng, phân tích tĩnh, kiểm thử đơn vị, kiểm thử tích hợp và duyệt mã. Với ứng dụng có cơ sở dữ liệu, kiểm thử tích hợp có thể xác nhận truy vấn và migration trên cơ sở dữ liệu dùng riêng cho kiểm thử. Với API, cần kiểm tra hợp đồng HTTP và xử lý lỗi; với tác vụ nền, cần kiểm tra tính lặp an toàn và cách xử lý lỗi. Chính sách chọn bộ kiểm tra theo rủi ro của ứng dụng, không chỉ theo số lượng công cụ đang có.

Một kết quả trên revision cũ không chứng minh revision mới đúng. Một kết quả chỉ trên nhánh đề xuất cũng không tự chứng minh tổ hợp giữa nhánh đó và nhánh đích đang hoạt động đúng.

### Cổng phát hành

Câu hỏi của cổng này là: **Có được chấp nhận đúng tạo tác đã định danh, từ revision nguồn đủ điều kiện, cho phạm vi phát hành đã nêu hay không?**

Bằng chứng thường gồm hồ sơ nguồn đã hợp nhất, hồ sơ dựng, dấu băm tạo tác, kiểm thử trên tạo tác, kiểm tra siêu dữ liệu phiên bản, ghi chú thay đổi và phê duyệt của con người. Nếu thay wheel bằng một image chứa ứng dụng ASGI hoặc WSGI, đối tượng kiểm thử và phê duyệt phải đổi sang đúng image digest. Nếu phát hành cả wheel và sdist, hồ sơ phải liệt kê và ràng buộc cả hai; không lấy việc kiểm thử wheel làm bằng chứng đủ cho sdist.

| Thành phần | Cổng hợp nhất | Cổng phát hành |
|---|---|---|
| Đối tượng chính | Thay đổi nguồn và tổ hợp với nhánh đích | Tạo tác cụ thể và nguồn tạo ra nó |
| Bằng chứng máy | Kiểm tra mã, đơn vị, tích hợp theo ma trận bắt buộc | Nguồn gốc dựng, tính toàn vẹn, cài đặt và smoke test trên tạo tác |
| Bằng chứng người | Duyệt đúng tập thay đổi hiện tại | Duyệt đúng ứng viên, phiên bản, tạo tác và nơi đến |
| Khi được chấp nhận | Đủ điều kiện cho thao tác hợp nhất được kiểm soát | Đủ điều kiện cho bước phát hành được kiểm soát |
| Điều chưa được suy ra | Chưa chấp nhận phát hành | Chưa chứng minh triển khai thực tế thành công |

Quyền hợp nhất, quyền chấp nhận phát hành và quyền triển khai là ba phạm vi riêng. Một phê duyệt cho bản nháp nội bộ không tự mở rộng thành phê duyệt phân phối công khai.

```mermaid
flowchart TD
    A["Ứng viên hợp nhất H1, B1, I1"] --> B["Thu thập kiểm tra và duyệt mã đúng ứng viên"]
    B --> C{"Đủ điều kiện hợp nhất?"}
    C -->|Không| X["Từ chối kèm lý do; bổ sung đúng bằng chứng"]
    C -->|Có| D["Kết luận mô phỏng: đủ điều kiện hợp nhất"]
    D --> E["Hồ sơ giả lập riêng: M1, D1 và nơi đến"]
    E --> F["Đối chiếu nguồn gốc, kiểm thử tạo tác và duyệt phát hành"]
    F --> G{"Đủ điều kiện phát hành?"}
    G -->|Không| X
    G -->|Có| H["Kết luận mô phỏng: đủ điều kiện phát hành"]
```

Mũi tên từ kết luận hợp nhất sang hồ sơ phát hành biểu diễn quan hệ phụ thuộc của hồ sơ, không thực hiện hợp nhất hay dựng gói. `M1` và `D1` vẫn cần bằng chứng riêng; không suy ra chúng chỉ từ kết quả của cổng trước.

## 2. Định danh trước, đánh giá sau

Tên nhánh, tên file và số phiên bản đều giúp con người đọc hồ sơ, nhưng không đủ để xác nhận nội dung không đổi. Ta dùng ký hiệu sau trong bài:

| Ký hiệu | Ý nghĩa trong phòng thí nghiệm |
|---|---|
| `H1` | Revision đầu nhánh đề xuất mà người duyệt đang xem |
| `B1` | Revision nhánh đích tại lúc lập ứng viên hợp nhất |
| `I1` | Revision tích hợp thử, có hồ sơ xác nhận được tạo từ `H1` và `B1` |
| `M1` | Revision đã hợp nhất, được chọn làm nguồn của ứng viên phát hành |
| `R1` | Revision công thức dựng và cấu hình kiểm tra đã được duyệt |
| `L1` | Định danh ảnh chụp phụ thuộc và môi trường dựng |
| `D1` | SHA-256 giả lập của đúng các byte wheel được xét |
| `P1` | Revision chính sách chấp nhận |

Các chuỗi `H1`, `B1`, `I1`, `M1` chỉ là nhãn học tập, không phải Git SHA hợp lệ. Quan hệ `I1 = tích_hợp(B1, H1)` phải có hồ sơ kiểm chứng; không suy ra từ cách đặt tên. Trong hệ thống thật, việc ánh xạ từ kết quả trước hợp nhất tới revision sau hợp nhất phải được xác minh theo chiến lược hợp nhất. Đặc biệt, không mặc định SHA của merge thử, squash hoặc rebase đều giống SHA cuối cùng.

Ta xác định hai bộ định danh:

```text
Ứng viên hợp nhất:
  (admission_id, dự án, nhánh đích, H1, B1, I1, R1, L1, P1)

Ứng viên phát hành:
  (admission_id, dự án, nơi đến + phiên bản, M1, D1, R1, L1, P1)
```

`admission_id` là mã một vòng xét duyệt. Mỗi thay đổi liên quan tạo vòng mới, kể cả trường hợp dữ liệu về sau quay lại giá trị cũ. Nhờ đó, hệ thống không tự phục hồi một phê duyệt đã bị vô hiệu hóa. Dấu băm xác nhận sự đồng nhất của byte; hồ sơ nguồn gốc dựng giải thích byte đó đến từ đâu. Cả hai vẫn chưa trả lời thay con người rằng phần mềm phù hợp để phát hành.

**Nguyên tắc ràng buộc:** kết quả chỉ được dùng cho đối tượng và phạm vi mà nó ghi nhận. Kết quả kiểm thử `H1` không thay thế kiểm thử `I1`; kết quả kiểm thử cây mã `M1` không thay thế smoke test cài đặt wheel `D1`.

## 3. Viết chính sách bằng điều kiện có thể bác bỏ

Dưới đây là chính sách đề xuất của một nhóm giả lập phát triển công cụ Python `taskkit`. Đây là lựa chọn thiết kế của bài học, không phải mặc định của một dịch vụ Git.

### 3.1. Điều kiện hợp nhất đề xuất

Chỉ chấp nhận khi **tất cả** điều kiện sau đúng:

1. Nhánh đích thuộc phạm vi được xét; người yêu cầu có quyền đề nghị thao tác đó.
2. Ứng viên hiện tại được lập từ đúng đầu nhánh đề xuất và nhánh đích hiện tại; không còn xung đột chưa giải quyết.
3. Bộ kiểm tra bắt buộc đủ từng phần tử, đúng đối tượng `I1`, đúng nguồn báo cáo và đều hoàn tất thành công.
4. Người có vai trò duyệt mã đã duyệt `H1` cùng ngữ cảnh tích hợp đang xét, độc lập với tác giả và người cập nhật thay đổi gần nhất, đồng thời không phải chính người yêu cầu; không còn yêu cầu sửa hoặc thảo luận bắt buộc chưa giải quyết.
5. Mã chính sách `P1`, công thức dựng `R1` và ảnh chụp phụ thuộc `L1` còn hiện hành; mọi hồ sơ cần thiết còn trong thời hạn.
6. Trạng thái hiện tại vẫn trùng với ảnh chụp đã đánh giá ở thời điểm thao tác được thực hiện.

Ví dụ bộ kiểm tra của nhóm:

| Khóa bằng chứng | Đối tượng cần chứng minh | Điều kiện đủ |
|---|---|---|
| `merge-context` | Quan hệ `H1`, `B1`, `I1`; xung đột; phạm vi nhánh | Bộ thu thập đáng tin xác nhận hợp lệ |
| `lint-types` | Phân tích mã trên ứng viên `I1` | Các bước bắt buộc đã chạy và thành công |
| `unit-py311`, `unit-py312` | Hai môi trường Python nhóm đã cam kết hỗ trợ | Cả hai kết quả hiện hành đều thành công |
| `integration-db` | Tích hợp với cơ sở dữ liệu kiểm thử cô lập | Kịch bản migration và truy vấn bắt buộc thành công |
| `review-state` | Yêu cầu sửa, thảo luận bắt buộc, phạm vi người duyệt | Không có mục chặn còn hiệu lực |
| `code-review` | Quyết định của người duyệt độc lập | Đúng ứng viên, đủ vai trò, còn hiệu lực |

Nhãn `py311`, `py312` chỉ biểu diễn hai ô ma trận giả lập, không khẳng định đây là các phiên bản Python nên chọn cho mọi dự án. Khi đổi tập phiên bản hỗ trợ, phải đổi chính sách và thu thập lại bằng chứng theo ma trận mới.

### 3.2. Điều kiện phát hành đề xuất

1. Revision `M1` thuộc lịch sử nguồn đã được chấp nhận; hồ sơ sau hợp nhất và kiểm thử hồi quy trên `M1` hợp lệ.
2. Hồ sơ dựng ràng buộc `M1`, `R1`, `L1` với wheel có digest `D1`; nguồn báo cáo nằm trong tập được nhóm tin cậy.
3. Dấu băm của tạo tác đang xét khớp hồ sơ. Tên file, nội dung siêu dữ liệu và phiên bản đề xuất nhất quán. Không có xung đột phiên bản trong phạm vi hồ sơ chấp nhận đang xét.
4. Cài đặt và smoke test chạy trên chính wheel `D1` trong môi trường kiểm thử sạch, không dựa vào thư mục mã nguồn được thêm vào đường dẫn import.
5. Ghi chú thay đổi và hướng dẫn vận hành đã duyệt. Với dịch vụ có migration, đánh giá tính tương thích giữa mã và schema, cùng phương án phục hồi phù hợp; không mặc định mọi migration đều đảo ngược được.
6. Người chịu trách nhiệm phát hành phê duyệt đúng `M1`, `D1`, phiên bản và nơi đến. Người này không phải người khởi xướng vòng xét duyệt.
7. Trạng thái không đổi trước lúc thực hiện bước được cấp quyền.

Trong phòng thí nghiệm, các điều kiện này trở thành các khóa `source-admission`, `build-provenance`, `artifact-integrity`, `package-metadata`, `install-smoke`, `release-notes`, `release-approval`. Mỗi khóa là một **hợp đồng bằng chứng**: ai có quyền kết luận, cần kiểm tra gì, đối tượng nào và kết quả nào được chấp nhận. Không thể làm một bước kiểm tra đầy đủ chỉ bằng cách đặt tên nó là `build-provenance`.

### 3.3. “Không biết” phải chặn

Bảng ánh xạ của chính sách bài học:

| Trạng thái bằng chứng | Quyết định cho cổng bắt buộc |
|---|---|
| `success` và hợp lệ về phạm vi, nguồn, thời hạn | Có thể góp phần chấp nhận |
| `failure`, `cancelled`, `timed_out` | Từ chối, cần xử lý nguyên nhân |
| `pending`, `queued`, chưa có kết quả | Chưa chấp nhận; chờ bằng chứng hoàn tất |
| `skipped`, `neutral`, `not_applicable` | Không đủ cho điều kiện bắt buộc của bài |
| Thiếu, sai revision, sai digest, sai nguồn | Từ chối vì không có bằng chứng phù hợp |
| Hết hạn hoặc phê duyệt bị thu hồi | Từ chối; cần vòng đánh giá hợp lệ mới |

Đây là chính sách chặt hơn việc chỉ nhìn màu xanh trên giao diện. Nếu một kiểm tra thật sự không áp dụng, quyết định đó phải được mô tả trong chính sách đã duyệt, có lý do và người chịu trách nhiệm, thay vì tự suy ra từ việc không thấy kết quả.

## 4. Hợp đồng bằng chứng và ranh giới tin cậy

Một bản ghi tối thiểu cần có:

- Loại và tên điều kiện, chẳng hạn `check / install-smoke` hoặc `approval / release-approval`.
- Danh tính nguồn phát hành bằng chứng, kết quả và thứ tự bản ghi do bộ thu thập kiểm soát.
- Toàn bộ bộ định danh ứng viên, gồm revision chính sách.
- Thời điểm tạo, thời điểm hết hạn, trạng thái thu hồi.
- Tham chiếu báo cáo chi tiết, môi trường và công cụ kiểm thử trong hồ sơ đầy đủ.

Không coi JSON tự khai báo `verified: true` là bằng chứng đã xác thực. Trong một hệ thống thật, bộ thu thập phải kiểm tra nguồn, quyền, liên kết đối tượng và tính toàn vẹn; người đề xuất không tự sửa sổ bằng chứng. Mã trong phần tiếp theo chỉ mô phỏng **sau** bước xác thực đó, trên các bản ghi tổng hợp đã biết nguồn.

Đối với phê duyệt của con người, cần xác minh danh tính, vai trò hiện tại, đối tượng được duyệt và hành động thu hồi. Một bình luận “ổn rồi” không nêu rõ ứng viên không tự biến thành phê duyệt phát hành. Nếu chính sách yêu cầu hai người duyệt, phải có hai danh tính độc lập đáp ứng hai điều kiện riêng; hai bản ghi của cùng một người không đếm thành hai người.

Phân tách trách nhiệm giúp tránh mâu thuẫn lợi ích, nhưng không thay thế kiểm thử. Ngược lại, bộ kiểm thử đủ kết quả cũng không thay thế quyết định chấp nhận rủi ro của người chịu trách nhiệm.

## 5. Sản phẩm mẫu: mô hình ngoại tuyến bằng Python

Ví dụ dưới đây chỉ xử lý đối tượng trong bộ nhớ, không mở mạng, không đọc kho mã, không sửa file và không gọi dịch vụ. Mốc cú pháp của ví dụ là Python 3.11; chỉ nhập `dataclass` và `replace` từ thư viện chuẩn, còn thuật toán xét duyệt do bài học định nghĩa. Không cần cài công cụ CI để đọc hoặc tự đối chiếu ví dụ.

Mục tiêu là minh họa quy tắc “đúng đối tượng, đúng nguồn, đúng kết quả mới nhất”, không cung cấp bộ kiểm soát sản xuất. Mô hình chưa xác thực chữ ký, quyền kho mã, quan hệ Git, byte tạo tác hay việc thực thi kiểm thử. Các điều kiện nghiệp vụ đó được biểu diễn bằng bằng chứng riêng từ bộ thu thập giả lập.

`dataclass` tạo các phương thức so sánh theo trường; `frozen=True` mô phỏng đối tượng chỉ đọc và `replace` tạo đối tượng mới với các trường thay thế. Đây là tiện ích mô hình hóa, không phải cơ chế bảo vệ sổ bằng chứng. [Python 3.11: dataclasses](https://docs.python.org/3.11/library/dataclasses.html). Các chú thích như `tuple[Requirement, ...]` mô tả kiểu; Python không tự xác thực dữ liệu đầu vào nhờ chúng. [Python 3.11: Generic Alias Type](https://docs.python.org/3.11/library/stdtypes.html#generic-alias-type).

Đầu vào ở đây là các đối tượng có cấu trúc hợp lệ từ bộ fixture. Chính sách và danh tính `requester` được giả định đã được xác minh từ bên ngoài; không lấy chúng từ dữ liệu người đề xuất tự khai báo. Trong hợp đồng `review-state`, bộ xác minh phải kiểm tra cả tính độc lập với tác giả/người cập nhật và vai trò hiện tại của người duyệt. Phép so sánh `SELF_APPROVAL` trong hàm chỉ bổ sung kiểm tra với người khởi xướng, không tự xác minh những quan hệ còn lại.

**Kịch bản đầu-cuối:** nhóm giả lập `lab/taskkit` đánh giá vòng `merge-round-01` với bộ `H1/B1/I1`, rồi đánh giá hồ sơ độc lập `release-round-01` cho wheel `D1` từ `M1`, phiên bản `2.4.0`, nơi đến `internal-preview`. Người yêu cầu là `author-minh`; hai người duyệt được chính sách chỉ định là `reviewer-lan` và `release-reviewer-mai`. Các mục 5.1–5.3 ghép theo thứ tự thành một ví dụ Python hoàn chỉnh chỉ xử lý fixture trong bộ nhớ. Đầu ra là các đối tượng `Decision` và các điều kiện `assert` mong đợi, không phải log của CI hay trạng thái kho mã.

### 5.1. Bộ đánh giá không có tác dụng phụ

```python
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Subject:
    admission_id: str
    scope: str
    project: str
    target: str
    source_revision: str
    base_revision: str
    tested_object: str
    recipe_revision: str
    dependency_snapshot: str
    policy_revision: str


@dataclass(frozen=True)
class Requirement:
    kind: str
    name: str
    issuer: str


@dataclass(frozen=True)
class Evidence:
    requirement: Requirement
    subject: Subject
    result: str
    sequence: int
    issued_at: int
    expires_at: int
    revoked: bool = False


@dataclass(frozen=True)
class Policy:
    scope: str
    project: str
    target: str
    revision: str
    required: tuple[Requirement, ...]
    max_age: int


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reasons: tuple[str, ...]


def decide(subject, requester, policy, records, now):
    """Đánh giá dữ liệu tổng hợp; không hợp nhất hoặc phát hành."""
    expected_scope = (
        policy.scope, policy.project, policy.target, policy.revision
    )
    actual_scope = (
        subject.scope, subject.project, subject.target,
        subject.policy_revision,
    )
    if actual_scope != expected_scope:
        return Decision(False, ("POLICY_SCOPE_MISMATCH",))
    if not policy.required or len(set(policy.required)) != len(policy.required):
        return Decision(False, ("INVALID_POLICY_REQUIREMENTS",))
    if policy.max_age <= 0:
        return Decision(False, ("INVALID_POLICY_MAX_AGE",))

    reasons = []
    for required in policy.required:
        key = f"{required.kind}/{required.name}"
        if required.kind not in {"check", "approval"}:
            reasons.append(f"{key}:INVALID_REQUIREMENT_KIND")
            continue
        if required.kind == "approval" and required.issuer == requester:
            reasons.append(f"{key}:SELF_APPROVAL")
            continue

        matching = [
            row for row in records
            if row.requirement == required and row.subject == subject
        ]
        if not matching:
            reasons.append(f"{key}:MISSING_MATCHING_EVIDENCE")
            continue

        # sequence do bộ thu thập đáng tin cấp, không phải thứ tự trong list.
        latest_sequence = max(row.sequence for row in matching)
        latest = [row for row in matching if row.sequence == latest_sequence]
        if len(latest) != 1:
            reasons.append(f"{key}:AMBIGUOUS_LATEST_RECORD")
            continue
        row = latest[0]
        if row.revoked:
            reasons.append(f"{key}:REVOKED")
        elif not (row.issued_at <= now < row.expires_at):
            reasons.append(f"{key}:OUTSIDE_VALIDITY_WINDOW")
        elif now - row.issued_at > policy.max_age:
            reasons.append(f"{key}:TOO_OLD")
        elif row.result != "success":
            reasons.append(f"{key}:RESULT_{row.result.upper()}")

    return Decision(not reasons, tuple(reasons))
```

Trong mô hình, thời gian là số nguyên theo đồng hồ giả lập, cùng một đơn vị cho `now`, `issued_at`, `expires_at`, `max_age`. Biên hết hạn là mở: tại `now == expires_at`, bản ghi đã hết hạn. Tuổi đúng bằng `max_age` vẫn hợp lệ nếu chưa chạm biên hết hạn. Hệ thống thật cần đồng hồ thống nhất và xử lý sai lệch thời gian; không dùng các con số giả lập làm thời hạn vận hành.

Nguồn cấp `sequence` phải quản lý thứ tự theo từng điều kiện và ứng viên. Bộ đánh giá chọn bản ghi **mới nhất** rồi xét kết quả. Nó không tìm bất kỳ kết quả thành công nào trong lịch sử. Nếu lần kiểm tra sau thất bại hoặc một phê duyệt mới nhất bị thu hồi, kết quả thành công cũ không cứu được điều kiện đó.

### 5.2. Hai ứng viên và chính sách giả lập

```python
merge_subject = Subject(
    admission_id="merge-round-01",
    scope="merge",
    project="lab/taskkit",
    target="branch:main",
    source_revision="H1",
    base_revision="B1",
    tested_object="I1",
    recipe_revision="R1",
    dependency_snapshot="L1",
    policy_revision="P1",
)

# Chuỗi 64 ký tự 'a' là digest giả, không băm từ wheel thật.
D1 = "sha256:" + "a" * 64
release_subject = Subject(
    admission_id="release-round-01",
    scope="release",
    project="lab/taskkit",
    target="internal-preview:taskkit:2.4.0",
    source_revision="M1",
    base_revision="not-applicable",
    tested_object=D1,
    recipe_revision="R1",
    dependency_snapshot="L1",
    policy_revision="P1",
)

merge_requirements = tuple(
    Requirement("check", name, "lab-ci")
    for name in (
        "merge-context", "lint-types", "unit-py311", "unit-py312",
        "integration-db", "review-state",
    )
) + (Requirement("approval", "code-review", "reviewer-lan"),)

release_requirements = tuple(
    Requirement("check", name, "lab-release-verifier")
    for name in (
        "source-admission", "build-provenance", "artifact-integrity",
        "package-metadata", "install-smoke", "release-notes",
    )
) + (Requirement("approval", "release-approval", "release-reviewer-mai"),)

merge_policy = Policy(
    "merge", "lab/taskkit", "branch:main", "P1", merge_requirements, 20
)
release_policy = Policy(
    "release", "lab/taskkit", "internal-preview:taskkit:2.4.0",
    "P1", release_requirements, 20,
)


def synthetic_successes(subject, requirements):
    """Chỉ tạo fixture học tập, tuyệt đối không phải thu thập bằng chứng."""
    return tuple(
        Evidence(required, subject, "success", 1, 5, 30)
        for required in requirements
    )

merge_records = synthetic_successes(merge_subject, merge_requirements)
release_records = synthetic_successes(release_subject, release_requirements)

assert decide(merge_subject, "author-minh", merge_policy,
              merge_records, now=10) == Decision(True, ())
assert decide(release_subject, "author-minh", release_policy,
              release_records, now=10) == Decision(True, ())
```

Hàm tạo fixture cố ý viết rõ `synthetic_successes`. Nó giả định bằng chứng thành công để tạo ca chuẩn, không quan sát ứng dụng. Trong quy trình thật, không được thay bộ kiểm thử hoặc bước xác minh nguồn gốc bằng một hàm tạo sẵn kết quả thành công.

`source-admission` trong ví dụ phải mang nghĩa: bộ xác minh đã kiểm tra hồ sơ nguồn được chấp nhận, ánh xạ sang `M1` và kiểm thử sau hợp nhất theo chính sách. Chỉ gán cùng chuỗi `M1` vào một bản ghi không thực hiện được những kiểm tra này.

### 5.3. Các ca từ chối bắt buộc phải hiểu

Đoạn sau nối tiếp các định nghĩa ở trên. Mỗi ca bắt đầu từ fixture chuẩn, không tích lũy thay đổi của ca trước.

```python
# 1. Kiểm thử của ứng viên cũ không chứng minh một head mới.
new_head = replace(
    merge_subject, admission_id="merge-round-02",
    source_revision="H2", tested_object="I2",
)
d = decide(new_head, "author-minh", merge_policy, merge_records, now=10)
assert not d.allowed
assert "check/unit-py311:MISSING_MATCHING_EVIDENCE" in d.reasons

# 2. Lần mới nhất thất bại phải chặn, dù lần trước thành công.
smoke_requirement = next(
    item for item in release_requirements if item.name == "install-smoke"
)
failed_smoke = Evidence(
    smoke_requirement, release_subject, "failure", 2, 8, 30
)
d = decide(release_subject, "author-minh", release_policy,
           release_records + (failed_smoke,), now=10)
assert d == Decision(False, ("check/install-smoke:RESULT_FAILURE",))

# 3. Dựng lại cho byte khác: nguồn không đổi vẫn cần ứng viên mới.
rebuilt = replace(
    release_subject, admission_id="release-round-02",
    tested_object="sha256:" + "b" * 64,
)
d = decide(rebuilt, "author-minh", release_policy, release_records, now=10)
assert not d.allowed
assert "approval/release-approval:MISSING_MATCHING_EVIDENCE" in d.reasons

# 4. Người khởi xướng không được tự thỏa điều kiện phê duyệt.
d = decide(release_subject, "release-reviewer-mai", release_policy,
           release_records, now=10)
assert d == Decision(False, ("approval/release-approval:SELF_APPROVAL",))

# 5. Phê duyệt bị thu hồi: không dùng bản ghi success cũ.
release_approval = release_requirements[-1]
withdrawn = Evidence(
    release_approval, release_subject, "success", 2, 9, 30, revoked=True
)
d = decide(release_subject, "author-minh", release_policy,
           release_records + (withdrawn,), now=10)
assert d == Decision(False, ("approval/release-approval:REVOKED",))

# 6. Mọi bản ghi đều quá tuổi chính sách, dù chưa hết expires_at.
d = decide(release_subject, "author-minh", release_policy,
           release_records, now=26)
assert not d.allowed
assert "check/install-smoke:TOO_OLD" in d.reasons
```

Các `assert` là kết quả mong đợi của bài thực hành, không phải thông báo rằng một pipeline thật đã chạy. Tương tự, `allowed=True` chỉ là đầu ra hàm thuần dữ liệu, không phải giấy phép dùng trên hệ thống khác.

### 5.4. Đọc sản phẩm đầu ra và lựa chọn thiết kế

| Dữ kiện tổng hợp tại `now=10` | Đầu ra mong đợi | Ý nghĩa nghiệm thu |
|---|---|---|
| `merge_subject` và đủ 7 bản ghi `merge_records` | `Decision(True, ())` | Cả 6 kiểm tra và duyệt mã cùng thỏa chính sách hợp nhất |
| `release_subject` và đủ 7 bản ghi `release_records` | `Decision(True, ())` | Cổng phát hành được xét riêng, gồm cả chấp thuận của con người |
| Thêm `failed_smoke` mới hơn vào hồ sơ phát hành | `Decision(False, ("check/install-smoke:RESULT_FAILURE",))` | Kết quả thành công cũ không che được lỗi mới |
| Dựng lại thành `rebuilt` nhưng giữ `release_records` cũ | `allowed=False`, 7 lý do thiếu bằng chứng khớp | Không áp phê duyệt `D1` cho digest khác dù vẫn cùng nguồn `M1` |

Ba lựa chọn thiết kế quyết định tính đúng của ví dụ:

1. **So sánh toàn bộ `Subject` thay vì chỉ tên job.** Cùng tên `install-smoke` nhưng khác digest, vòng xét duyệt hoặc nơi đến không chứng minh đúng ứng viên, nên không khớp hồ sơ.
2. **Chọn bản ghi mới nhất trước khi xét thành công.** Cách này giữ ý nghĩa của thất bại và thu hồi; hai bản cùng thứ tự mới nhất bị coi là mơ hồ, không tùy chọn bản xanh.
3. **Đặt phê duyệt thành điều kiện riêng trong `Policy`.** Kiểm tra tự động không thể bù cho thiếu quyết định con người; kiểm tra người yêu cầu còn ngăn chính người đó thỏa điều kiện duyệt của mình trong mô hình.

Nhánh ngoại lệ đã có trong mục 5.3 gồm đổi head, đổi digest, thất bại mới, tự duyệt, thu hồi và hết tuổi. Khi gặp chúng, sản phẩm đúng là quyết định từ chối có lý do, không phải sửa fixture cho giống một kết quả thành công. Ví dụ không thực hiện bước nối tiếp nào ngay cả với hai ca chuẩn được chấp nhận.

## 6. Thay đổi nào làm mất hiệu lực điều gì?

Chính sách trong bài gắn mọi điều kiện với toàn bộ bộ định danh ứng viên. Đây là cách bảo thủ và dễ kiểm toán: đổi một thành phần liên quan thì đóng vòng cũ, mở vòng mới và thu thập lại đầy đủ bằng chứng của cổng đó.

| Thay đổi | Tác động và cách xử lý đúng |
|---|---|
| `H1` thành `H2` | Xét lại thay đổi, lập đối tượng tích hợp mới, chạy lại kiểm tra và duyệt lại ứng viên |
| `B1` thành `B2` | Kết quả trên `I1` không chứng minh tổ hợp mới; lập vòng hợp nhất mới |
| `R1` thành `R2` | Hướng dẫn dựng hoặc kiểm tra đổi; cần xem xét và thu thập lại bằng chứng tương ứng |
| `L1` thành `L2` | Tập phụ thuộc hoặc môi trường đã đổi; không dùng kết quả cũ làm kết luận cho ảnh chụp mới |
| Wheel `D1` thành `D2`, kể cả cùng `M1` | Định danh ứng viên phát hành mới; xác minh nguồn gốc, kiểm thử tạo tác và phê duyệt lại |
| `2.4.0` thành phiên bản khác hoặc đổi nơi đến | Phạm vi quyết định đổi; duyệt lại siêu dữ liệu, hồ sơ và chấp thuận |
| `P1` thành `P2` | Đánh giá theo chính sách mới; không mặc định quyết định cũ vẫn thỏa yêu cầu mới |
| Người duyệt thu hồi, quyền duyệt mất hiệu lực | Ghi nhận trạng thái mới từ nguồn có thẩm quyền; điều kiện chưa được thỏa |
| Hồ sơ hết tuổi hoặc đến hạn hết hiệu lực | Thu thập lại bằng chứng thích hợp, không chỉ sửa thời gian trong bản ghi |

Trong hệ thống quy mô lớn, có thể tái sử dụng một phần bằng chứng nếu chính sách mô tả rõ điều kiện tương đương và cách xác minh. Bài học không triển khai cơ chế đó. Không tự suy ra “chỉ sửa tài liệu”, “cùng commit” hoặc “cùng tên gói” là lý do đủ để giữ lại phê duyệt.

### Khoảng trống giữa đánh giá và hành động

Có thể xảy ra chuỗi: cổng đánh giá `H1/B1` thành công, nhánh đích đổi thành `B2`, sau đó một thao tác cố dùng quyết định cũ. Để tránh dùng trạng thái cũ tại thời điểm hành động, bộ thực thi phải đối chiếu lại định danh và revision chính sách ngay ở ranh giới thao tác. Nếu không trùng, trả về trạng thái cần đánh giá lại; không tự áp dụng kết quả cho ứng viên mới.

Với tạo tác, nên giữ đúng byte đã được kiểm thử và phê duyệt, định danh bằng digest, cho bước tiếp theo được kiểm soát. Nếu quy trình dựng lại tạo ra byte khác, phải coi đó là một ứng viên khác. Quyết định chấp nhận phải lưu dấu vết: ai, chính sách nào, bộ định danh nào, thời điểm nào, bằng chứng nào và lý do kết luận. Mô hình Python chỉ minh họa phần quyết định, không thực hiện tính nguyên tử hay quản lý quyền ở ranh giới này.

## 7. Đối chiếu với khái niệm trên GitHub, không kích hoạt cấu hình

Phần này giúp đọc đúng thuật ngữ khi thiết kế một quy trình thật về sau. Không có cấu hình workflow, thao tác kho mã hay lệnh phát hành trong bài. Khả năng cụ thể phụ thuộc sản phẩm, gói dịch vụ và phiên bản triển khai; không coi giao diện GitHub.com là đặc tả cố định của mọi bản GitHub Enterprise Server.

- **Duyệt mã:** GitHub có lựa chọn loại bỏ phê duyệt cũ khi diff thay đổi, và lựa chọn yêu cầu người khác duyệt lần đẩy có thể review gần nhất. Hai lựa chọn khác nhau; không được hiểu cả hai luôn tự bật. Đây là các cơ chế gần với yêu cầu duyệt hiện hành trong bài. [GitHub: About protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).
- **Đúng revision và nguồn:** tài liệu GitHub yêu cầu kiểm tra trên SHA mới nhất, phân biệt head với test merge commit, và cho phép yêu cầu kết quả từ một GitHub App cụ thể. Khi điều tra, cần xác định đối tượng kiểm tra thực tế thay vì chỉ đọc tên job. [GitHub: Troubleshooting required status checks](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks).
- **Thành công không đồng nghĩa đã chạy đủ:** GitHub có thể chấp nhận trạng thái `success`, `skipped`, `neutral` cho required checks. Chính sách bài học cố ý chỉ nhận `success` cùng hồ sơ chạy đủ các bước bắt buộc. Do đó cần đặc tả kết quả tổng hợp và kiểm tra dữ liệu thành phần, không chỉ dựa vào màu của check. [GitHub: Troubleshooting required status checks](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks).
- **Duyệt triển khai:** required reviewers của environment áp dụng cho job tham chiếu environment; có tùy chọn ngăn người khởi xướng tự duyệt. Một trong các reviewer được chỉ định chấp thuận là đủ theo cơ chế này. Tài liệu hiện tại giới hạn required reviewers ở repository công khai với các gói Free, Pro và Team. Vì vậy phải kiểm tra khả năng của repository trước khi dùng nó trong đặc tả. Cơ chế này không tự ràng buộc phê duyệt với wheel digest của mô hình bài học, cũng không tự thay thế cổng tạo bản phát hành. [GitHub: Deployments and environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments).
- **Nguồn gốc tạo tác:** artifact attestation cung cấp thông tin nguồn gốc có thể xác minh, liên kết tới nguồn và hướng dẫn dựng. Phải xác minh attestation để sử dụng lợi ích đó; attestation không bảo đảm ứng dụng an toàn hoặc đáp ứng yêu cầu nghiệp vụ. [GitHub: Artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations).

Các quy tắc nền tảng là vật liệu để thực hiện chính sách, không phải bằng chứng chính sách đã được thực thi. Trong một thiết kế thật, mỗi điều kiện phải có cơ chế cưỡng chế tương ứng, chủ sở hữu và ca thử từ chối. Một tài liệu ghi “cần duyệt” không tự chặn thao tác nếu chưa có cơ chế thực thi phù hợp.

## 8. Đọc quyết định từ chối như một kết quả đúng

Cổng tốt phải giải thích vì sao chưa chấp nhận, đối tượng nào đang bị xét và bằng chứng cần bổ sung. Không cần coi mọi quyết định từ chối là lỗi của cổng.

| Biểu hiện | Diễn giải đúng | Bước xử lý hợp lệ |
|---|---|---|
| `MISSING_MATCHING_EVIDENCE` sau đổi head | Hồ sơ cũ thuộc ứng viên khác | Lập vòng mới và thu thập bằng chứng trên đối tượng mới |
| Một ô ma trận thành công, ô còn lại chưa có | Chưa đủ tập bắt buộc | Hoàn tất ô còn thiếu trên cùng ứng viên |
| `RESULT_FAILURE` của smoke test wheel | Chính tạo tác chưa thỏa điều kiện | Chẩn đoán báo cáo, sửa nguồn hoặc quy trình, lập ứng viên mới khi đối tượng đổi |
| `OUTSIDE_VALIDITY_WINDOW` | Chưa tới thời điểm hợp lệ hoặc đã hết hạn | Kiểm tra đồng hồ và thu thập lại hồ sơ; không sửa tay thời gian |
| `AMBIGUOUS_LATEST_RECORD` | Dữ liệu mới nhất không có kết luận duy nhất | Giải quyết tính nhất quán tại bộ thu thập, rồi đánh giá lại |
| `SELF_APPROVAL` | Chưa có phê duyệt độc lập theo chính sách | Người có vai trò phù hợp đánh giá đúng ứng viên |
| `POLICY_SCOPE_MISMATCH` | Dùng nhầm chính sách hoặc phạm vi | Chọn đúng chính sách đã duyệt cho đối tượng đang xét |

Nếu kiểm thử không ổn định, giữ lại lịch sử kết quả và điều tra tính không ổn định. Việc chạy lại chỉ có ý nghĩa khi có quy tắc rõ về thứ tự, đối tượng và cách diễn giải; không chọn riêng một lần xanh rồi bỏ qua một thất bại mới hơn. Mô hình dùng `sequence` để làm rõ nguyên tắc này.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ thấy `unit-py311` thành công rồi kết luận cả ma trận đạt | Bỏ sót `unit-py312`; tập điều kiện bắt buộc chưa đầy đủ | Đối chiếu từng `Requirement` trong chính sách; thiếu một ô phải trả `MISSING_MATCHING_EVIDENCE` cho ô đó |
| Dùng kiểm thử của `I1` sau khi base đã đổi thành `B2` | Đối tượng tích hợp khác; có thể chấp nhận tổ hợp chưa được kiểm thử | Lập vòng với base và đối tượng tích hợp mới, thu thập lại bằng chứng và duyệt đúng ngữ cảnh |
| Lấy `success` bất kỳ trong lịch sử để bỏ qua lần thất bại mới | Nhầm “từng đạt” với “hiện đang đạt”; kết luận không phản ánh trạng thái mới nhất | Chọn `sequence` lớn nhất trước; giữ `RESULT_FAILURE` nếu bản đó thất bại, chặn khi trùng thứ tự gây mơ hồ |
| Dùng duyệt mã hoặc kết quả máy thay cho `release-approval` | Hai cổng khác phạm vi; chưa có người chấp thuận wheel và nơi đến | Kiểm tra khóa `approval/release-approval`, đúng `release-reviewer-mai` và ứng viên; không tự tạo bản ghi để lấp thiếu |
| Giữ phê duyệt sau khi wheel đổi từ `D1` sang digest khác | Tên gói và nguồn giống nhau không bảo đảm byte giống nhau; duyệt nhầm tạo tác | Mở vòng phát hành mới, xác minh tạo tác mới và lấy phê duyệt đúng digest trước khi xét lại |
| Sửa `issued_at` để bản ghi hết hạn trông còn mới | Thay thời gian không tạo bằng chứng mới và phá khả năng kiểm toán | Giữ hồ sơ cũ; thu thập kết quả hoặc phê duyệt mới từ nguồn có thẩm quyền, với thời hạn hợp lệ |

## Bài thực hành

Mọi bài đều dùng dữ liệu tĩnh của mục 5, không gọi dịch vụ hoặc thao tác kho mã. Mỗi bài bắt đầu lại từ fixture chuẩn, không tích lũy thay đổi của bài trước. Chỉ cần lập bảng suy luận; không yêu cầu chạy Python.

1. **Kiểm kê điều kiện còn thiếu.** Với `merge_subject`, `merge_policy`, người yêu cầu `author-minh`, `now=10`, bỏ duy nhất bản ghi `check/unit-py312` khỏi `merge_records`. Lập bảng số điều kiện bắt buộc, số bản ghi còn lại, `allowed` và toàn bộ `reasons`; nêu vì sao 6 bản thành công không đủ.
2. **Xử lý hai biên thời gian.** Giữ nguyên `release_records` có `issued_at=5`, `expires_at=30`, chính sách `max_age=20`. Đánh giá độc lập tại `now=25` và `now=30`, người yêu cầu `author-minh`. Đầu ra là bảng gồm tuổi bằng chứng, số lý do từ chối và kết luận; với ca từ chối, ghi chính xác lý do của `approval/release-approval` và giải thích thứ tự kiểm tra trong hàm.
3. **Phát hiện chính sách không hợp lệ.** Dùng `release_subject`, `release_records`, `now=10` và `author-minh`. Tạo ba biến thể độc lập của `release_policy`: (A) `required=()`; (B) `required` có thêm bản sao của `release_requirements[0]`; (C) `max_age=0`. Giữ nguyên mọi trường khác. Với mỗi biến thể, ghi chính xác `Decision` và đề xuất cách sửa định nghĩa chính sách, không sửa bằng chứng để lách điều kiện.
4. **Thiết kế bảng nghiệm thu hai cổng.** Dùng `now=10` và `author-minh`, lập bốn dòng độc lập: (A) hồ sơ hợp nhất chuẩn; (B) hồ sơ phát hành chuẩn nhưng bỏ `release-approval`; (C) ứng viên phát hành đổi sang `release-round-02` với digest gồm 64 ký tự `b`, giữ nguyên hồ sơ cũ; (D) ứng viên phát hành có `policy_revision="P2"` nhưng vẫn đưa vào `release_policy` cũ. Đầu ra mỗi dòng phải có cổng được xét, kết luận, tập lý do hoặc số lượng kèm quy tắc liệt kê, và bằng chứng/chính sách cần đánh giá lại. Thêm một quy tắc đối chiếu trạng thái ở ranh giới hành động để không dùng quyết định cũ cho đối tượng mới; không viết workflow thực thi.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Có 7 điều kiện bắt buộc và 6 bản ghi còn lại. Kết quả là `Decision(False, ("check/unit-py312:MISSING_MATCHING_EVIDENCE",))`: chỉ điều kiện bị bỏ không khớp bản ghi nào; không lấy ô Python khác thay cho ô bị thiếu.
2. Tại `now=25`, tuổi là 20, chưa chạm hạn 30 và không lớn hơn `max_age`, nên `Decision(True, ())`, không có lý do từ chối. Tại `now=30`, tuổi là 25, cả 7 bản ghi có lý do `OUTSIDE_VALIDITY_WINDOW`; riêng phê duyệt là `approval/release-approval:OUTSIDE_VALIDITY_WINDOW`. Hàm xét `now < expires_at` trước tuổi tối đa, nên không trả `TOO_OLD` cho các bản ghi đã chạm hạn này.
3. A và B đều trả `Decision(False, ("INVALID_POLICY_REQUIREMENTS",))`: chính sách không được rỗng hoặc lặp cùng `Requirement`. C trả `Decision(False, ("INVALID_POLICY_MAX_AGE",))` vì thời hạn tối đa phải dương. Cách sửa là xác định lại tập bắt buộc đầy đủ, duy nhất và thời hạn được người có thẩm quyền chấp nhận trong chính sách; nếu chính sách thay đổi thực sự, quản lý revision và đánh giá lại theo revision đó, không chỉ đổi nhãn hồ sơ cũ.
4. Bảng nghiệm thu mong đợi:

   | Dòng | Cổng và kết luận | Lý do | Việc cần đánh giá lại |
   |---|---|---|---|
   | A | Hợp nhất: `Decision(True, ())` | Không có | Kết luận chỉ bao phủ vòng hợp nhất hiện tại, không bao phủ phát hành |
   | B | Phát hành: từ chối | `approval/release-approval:MISSING_MATCHING_EVIDENCE` | Phê duyệt của `release-reviewer-mai` đúng ứng viên, độc lập với người yêu cầu và còn hiệu lực |
   | C | Phát hành: từ chối | 7 lý do, mỗi khóa trong `release_requirements` có hậu tố `:MISSING_MATCHING_EVIDENCE` | Thu thập lại cả 6 bằng chứng máy và phê duyệt cho vòng mới, digest mới; không tái gán hồ sơ `D1` |
   | D | Phát hành: `Decision(False, ("POLICY_SCOPE_MISMATCH",))` | Revision ứng viên không khớp chính sách | Chọn chính sách `P2` đã được duyệt và thu thập hồ sơ đúng vòng, không sửa chính sách cũ tại chỗ để ép khớp |

   Ngay tại ranh giới hành động được kiểm soát, phải so sánh lại toàn bộ định danh ứng viên và revision chính sách với quyết định đã lưu. Nếu thay đổi, dừng để đánh giá lại; bảng mô phỏng không cấp quyền và không thực hiện hành động đó.

</details>

## Câu hỏi tự kiểm tra

Không cần thao tác kho mã hoặc dịch vụ. Với các câu hỏi sau, dùng chính sách `P1`, các định nghĩa ở phần 5 và `now=10`, trừ khi đề nêu khác.

### Đề bài

1. Giữ nguyên `H1`, đổi `B1` thành `B2`, đối tượng tích hợp thành `I2` và mở vòng hợp nhất mới. Bằng chứng `merge_records` còn dùng để chấp nhận được không? Vì sao duyệt nguồn và kiểm thử tích hợp là hai thông tin khác nhau?
2. Trong `release_records`, thay kết quả duy nhất của `install-smoke` bằng `skipped`, mọi trường khác giữ nguyên. Cổng trả kết luận gì?
3. Thay nguồn phát hành bản ghi `install-smoke` từ `lab-release-verifier` thành `other-lab`, không bổ sung bản ghi nào. Cổng có coi đây là kiểm thử thành công hợp lệ không?
4. Bổ sung hai bản ghi `install-smoke` cùng ứng viên, cùng nguồn, cùng `sequence=2`, một bản thành công và một bản thất bại. Điều gì xảy ra?
5. Người duyệt đã chấp thuận `D1` cho `internal-preview:taskkit:2.4.0`. Nhóm muốn dùng cùng byte đó cho nơi đến `public:taskkit:2.4.0`. Có thể dùng nguyên quyết định không?
6. Toàn bộ kết quả máy đều hợp lệ nhưng thiếu `release-approval`. Kết luận phát hành là gì? Liệt kê chính xác bằng chứng còn thiếu.

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Chưa chấp nhận.** Bộ định danh đã đổi, mọi bản ghi của vòng cũ không khớp. Duyệt `H1` nói về tập thay đổi; kiểm thử `I1` nói về tổ hợp với `B1`. Nó không chứng minh tổ hợp với `B2`. Chính sách bảo thủ của bài yêu cầu vòng mới và phê duyệt lại theo ngữ cảnh mới.
2. **Từ chối:** `check/install-smoke:RESULT_SKIPPED`. Một bước bắt buộc chưa có bằng chứng chạy thành công.
3. **Từ chối:** `check/install-smoke:MISSING_MATCHING_EVIDENCE`. Đúng tên điều kiện nhưng khác nguồn có thẩm quyền thì không phải bản ghi khớp.
4. **Từ chối:** `check/install-smoke:AMBIGUOUS_LATEST_RECORD`. Không chọn tùy ý một bản ghi, cũng không quay về `sequence=1`.
5. **Không.** Nơi đến thuộc phạm vi phê duyệt. Với chính sách cũ sẽ có `POLICY_SCOPE_MISMATCH`; với chính sách cho nơi đến mới, phải mở vòng mới và thu thập bằng chứng đúng phạm vi đó.
6. **Chưa chấp nhận:** thiếu `approval/release-approval` từ `release-reviewer-mai`, ràng buộc đúng bộ định danh ứng viên và còn hiệu lực. Các kết quả máy không tự thay thế phần chấp thuận của con người.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt rõ đối tượng của cổng hợp nhất và cổng phát hành; không dùng kết luận cổng trước thay cho cổng sau.
- [ ] Ghi đầy đủ vòng xét duyệt, nguồn, base, đối tượng kiểm thử, công thức dựng, phụ thuộc và revision chính sách trong định danh ứng viên.
- [ ] Liệt kê từng điều kiện bắt buộc, gồm đủ ô ma trận và phê duyệt con người, không có tập rỗng hoặc điều kiện trùng lặp.
- [ ] Chỉ dùng bằng chứng khớp cả nguồn có thẩm quyền và toàn bộ định danh; ca sai head, base hoặc digest đều bị từ chối.
- [ ] Chọn bản ghi mới nhất theo thứ tự của bộ thu thập; bản mới thất bại, bị thu hồi hoặc trùng thứ tự không bị che bởi bản cũ.
- [ ] Kiểm tra độc lập danh tính, vai trò và phạm vi của người duyệt; người khởi xướng không tự thỏa điều kiện phê duyệt của mình.
- [ ] Đối chiếu biên thời gian `issued_at <= now < expires_at` và tuổi tối đa; không sửa thời gian để phục hồi bằng chứng cũ.
- [ ] Ràng buộc kiểm thử cài đặt với đúng byte tạo tác và hồ sơ nguồn gốc, không chỉ tên file hoặc phiên bản.
- [ ] Ghi quyết định cùng lý do, bằng chứng và revision chính sách; đặc tả việc đối chiếu lại trạng thái tại ranh giới hành động.
- [ ] Giữ bài tập hoàn toàn ngoại tuyến với dữ liệu tổng hợp; không coi fixture hay `allowed=True` là phê duyệt thật hoặc kích hoạt CI, phát hành hay triển khai.

## Kết luận

Điều kiện hợp nhất bảo vệ thay đổi nguồn trong ngữ cảnh nhánh đích; điều kiện phát hành bảo vệ quyết định đối với một tạo tác và phạm vi cụ thể. Một cổng có ích phải biết rõ mình đang xét gì, tin nguồn nào, cần đủ những bằng chứng nào và khi nào kết quả mất hiệu lực.

Hãy kiểm tra cả ca được chấp nhận lẫn ca từ chối: sai revision, đổi base, sai digest, thiếu ô ma trận, lần mới nhất thất bại, người duyệt không độc lập, phê duyệt bị thu hồi và bằng chứng hết hạn. Kết quả an toàn của dữ liệu chưa đủ là chưa cho tiếp tục, kèm lý do cụ thể để bổ sung đúng bằng chứng.

## Tài liệu tham khảo

- [GitHub: About protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches). Tra cứu điều kiện duyệt mã, trạng thái kiểm tra bắt buộc và xử lý phê duyệt khi thay đổi nội dung.
- [GitHub: Troubleshooting required status checks](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks). Đối chiếu đối tượng SHA của kiểm tra, nguồn báo cáo và cách diễn giải các trạng thái khi xây dựng cổng hợp nhất.
- [GitHub: Deployments and environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments). Tra cứu cơ chế required reviewers, phạm vi environment và các giới hạn sản phẩm trước khi chọn cách thực hiện một chính sách phê duyệt.
- [GitHub: Artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations). Tra cứu ý nghĩa và giới hạn của hồ sơ nguồn gốc tạo tác; phân biệt xác minh nguồn gốc với kiểm thử chất lượng ứng dụng.
- [Python 3.11: dataclasses](https://docs.python.org/3.11/library/dataclasses.html). Đối chiếu cách tạo lớp dữ liệu, phép so sánh theo trường, `frozen=True` và `replace` trong mô hình quyết định thuần dữ liệu.
