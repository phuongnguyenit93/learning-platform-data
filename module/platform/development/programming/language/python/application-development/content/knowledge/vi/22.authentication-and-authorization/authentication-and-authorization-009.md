# Kiểm thử các trường hợp không đăng nhập, thiếu quyền và truy cập chéo người dùng

> **Trọng tâm bài học:** Diễn đạt các trường hợp chưa đăng nhập, thiếu quyền và khác chủ sở hữu thành đầu vào tổng hợp cùng quyết định mong đợi của một hàm chính sách thuần. **Nguyên tắc cốt lõi:** Chỉ cho phép khi danh tính, quyền đọc và quan hệ sở hữu đồng thời hợp lệ; kiểm thử phải xác nhận cả quyết định từ chối lẫn quyết định cho phép.

## Mục tiêu học tập

- Phân biệt kết quả xác thực với quyết định phân quyền và điều kiện sở hữu.
- Lập bảng quyết định có kết quả cụ thể cho từng tổ hợp điều kiện được xét.
- Viết kiểm thử bằng `unittest` gọi trực tiếp hàm thuần trên fixture tổng hợp.
- Kiểm chứng thứ tự ưu tiên lý do khi một đầu vào thiếu nhiều điều kiện.
- Thiết kế ca được phép, ma trận sở hữu và chuỗi lời gọi độc lập để đối chiếu hợp đồng.
- Giới hạn kết luận của kiểm thử đơn vị, không suy ra mức bảo đảm của các lớp tích hợp.

Trong một ứng dụng Python, việc biết người thực hiện thao tác là ai chưa đủ để quyết định người đó được đọc dữ liệu nào. Một công cụ dòng lệnh, dịch vụ web hay tác vụ nền đều có thể cần cùng một quy tắc: chỉ người đã được xác thực, có quyền đọc và là chủ sở hữu mới được đọc báo cáo cá nhân.

Bài học này xây dựng kiểm thử cho **hàm chính sách thuần**, với đối tượng giả lập nằm hoàn toàn trong bộ nhớ tiến trình. Mỗi ca nêu rõ đầu vào và quyết định mong đợi. Không có máy chủ, yêu cầu HTTP, tài khoản thật, thông tin đăng nhập, kết nối cơ sở dữ liệu hay dịch vụ bên ngoài. Các trường hợp bị từ chối là hành vi bình thường của chính sách đúng, không phải mô phỏng lỗi bảo mật.

Sau bài học, bạn có thể chuyển một quy tắc phân quyền thành bảng quyết định; viết ca kiểm thử riêng cho người chưa đăng nhập, người thiếu quyền và người không sở hữu dữ liệu; đồng thời kiểm tra các ca được phép để tránh một chính sách từ chối tất cả.

## 1. Chốt hợp đồng trước khi viết kiểm thử

### Phân biệt xác thực và phân quyền

- **Xác thực** xác lập danh tính. Trong bài này, kết quả của bước đó được biểu diễn bằng một `Principal` đã được lớp tin cậy tạo ra, hoặc `None` nếu không có danh tính đã xác thực.
- **Phân quyền** quyết định một danh tính có được thực hiện một hành động trên một đối tượng cụ thể không. Hàm trong bài chỉ xử lý hành động đọc báo cáo.
- **Chủ sở hữu** là thuộc tính của báo cáo trong mô hình miền. Nó độc lập với tập quyền của người dùng.

Không kiểm thử mật khẩu, phiên đăng nhập hay mã truy cập trong ví dụ này. Việc tự tạo `Principal` trong kiểm thử chỉ tạo dữ liệu miền tổng hợp; nó không đại diện cho một quy trình đăng nhập thực tế.

### Quy tắc đọc báo cáo cá nhân

Ký hiệu:

- `P`: có danh tính đã xác thực.
- `R`: danh tính có quyền chính xác `report:view`.
- `O`: danh tính và báo cáo có cùng khóa chủ sở hữu.

Hợp đồng nghiệp vụ:

```text
ALLOW khi và chỉ khi P và R và O đều đúng.
Mọi tổ hợp còn lại đều bị từ chối.
```

Quyền đọc và quyền sở hữu là hai điều kiện riêng. Sở hữu báo cáo không tự cấp quyền đọc; có quyền đọc cũng không tự cho phép đọc báo cáo của người khác. Trong phạm vi này, không có ngoại lệ theo vai trò quản trị, chia sẻ báo cáo, tổ chức hay nhóm.

Ngoài quyết định cho phép hoặc từ chối, hàm trả về mã lý do nội bộ. Thứ tự ưu tiên được chốt trước:

1. Không có danh tính: `DENY_NO_PRINCIPAL`.
2. Có danh tính nhưng thiếu quyền đọc: `DENY_MISSING_PERMISSION`.
3. Có danh tính và quyền đọc nhưng không sở hữu báo cáo: `DENY_OWNER_MISMATCH`.
4. Đủ cả ba điều kiện: `ALLOW`.

Thứ tự này giúp kết quả nhất quán khi một ca vi phạm nhiều điều kiện. Chẳng hạn, người vừa thiếu quyền vừa không sở hữu báo cáo nhận `DENY_MISSING_PERMISSION`. Đây là hợp đồng của hàm trong bài, không phải một thứ tự bắt buộc cho mọi ứng dụng.

### Bảng quyết định tối thiểu

`người_a` và `người_b` dưới đây chỉ là nhãn của đối tượng tổng hợp trong bộ nhớ.

| Ca | Danh tính | Tập quyền | Chủ báo cáo | Kết quả mong đợi |
|---|---|---|---|---|
| Chưa đăng nhập | `None` | Không áp dụng | `người_a` | `DENY_NO_PRINCIPAL` |
| Chủ sở hữu nhưng chưa có quyền | `người_a` | Rỗng | `người_a` | `DENY_MISSING_PERMISSION` |
| Có quyền khác, thiếu quyền đọc | `người_a` | `report:export` | `người_a` | `DENY_MISSING_PERMISSION` |
| Có quyền đọc, không sở hữu | `người_b` | `report:view` | `người_a` | `DENY_OWNER_MISMATCH` |
| Thiếu quyền và không sở hữu | `người_b` | Rỗng | `người_a` | `DENY_MISSING_PERMISSION` |
| Đúng quyền và chủ sở hữu | `người_a` | `report:view` | `người_a` | `ALLOW` |
| Đúng quyền, có thêm quyền khác | `người_a` | `report:view`, `report:export` | `người_a` | `ALLOW` |

Ở dòng đầu, quyền và quan hệ sở hữu của danh tính không xác định vì danh tính không tồn tại. Không cần tạo các giá trị giả cho hai điều kiện ấy để làm đầy bảng.

### Sơ đồ quyết định theo hợp đồng

```mermaid
flowchart TD
    A["Nhận danh tính và báo cáo tổng hợp"] --> B{"Có danh tính đã xác thực?"}
    B -->|Không| C["DENY_NO_PRINCIPAL"]
    B -->|Có| D{"Có đúng quyền report:view?"}
    D -->|Không| E["DENY_MISSING_PERMISSION"]
    D -->|Có| F{"Cùng khóa chủ sở hữu?"}
    F -->|Không| G["DENY_OWNER_MISMATCH"]
    F -->|Có| H["ALLOW"]
    C --> I["Đối chiếu với kỳ vọng đã ghi trước"]
    E --> I
    G --> I
    H --> I
```

Ba nút quyết định tương ứng ba điều kiện của hợp đồng; các nhánh kết thúc khác nhau giữ nguyên lý do ưu tiên. Nút đối chiếu nhấn mạnh rằng kỳ vọng có trước lời gọi, không được suy ra từ kết quả vừa nhận.

## 2. Sản phẩm mẫu: mô hình và hàm chính sách đúng theo hợp đồng

### Kịch bản và sản phẩm đầu-cuối

Một ứng dụng Python cần quyết định đọc báo cáo cá nhân trước khi lớp gọi thực hiện công việc tiếp theo. Kịch bản mẫu chỉ mô hình hóa quyết định ấy: báo cáo có chủ `nguoi_a`; danh tính có thể vắng mặt, là chủ hoặc là `nguoi_b`; tập quyền được cố định trong từng ca.

**Sản phẩm mẫu gồm hai tệp:** `policy.py` ở mục này và `test_policy.py` ở mục 3. Lấy nguyên vẹn hai khối mã để có mô hình, hàm đúng theo hợp đồng và bảy kiểm thử độc lập; các phương thức ở mục 4–5 là phần mở rộng tùy chọn. Đầu ra mong đợi của bản cơ sở là bảy kiểm thử thành công, với các quyết định đúng từng dòng bảng ở mục 1. Đây là kết quả kỳ vọng để người học tự đối chiếu, không phải báo cáo đã thực thi trong một môi trường cụ thể.

**Trường hợp biên cần giữ:** `nguoi_b` có tập quyền rỗng đối với báo cáo của `nguoi_a` thiếu hai điều kiện cùng lúc. Kết quả vẫn xác định duy nhất là `DENY_MISSING_PERMISSION`, theo thứ tự ưu tiên đã chốt, chứ không tùy thuộc cách đặt tên ca.

Ví dụ dùng Python 3.10 trở lên, chỉ cần thư viện chuẩn. Khi thực hành, người học có thể đặt mô hình và hàm dưới đây trong `policy.py`.

```python
from dataclasses import dataclass
from enum import Enum


VIEW_REPORT_PERMISSION = "report:view"


class Decision(Enum):
    ALLOW = "allow"
    DENY_NO_PRINCIPAL = "deny_no_principal"
    DENY_MISSING_PERMISSION = "deny_missing_permission"
    DENY_OWNER_MISMATCH = "deny_owner_mismatch"


@dataclass(frozen=True)
class Principal:
    key: str
    permissions: frozenset[str]


@dataclass(frozen=True)
class Report:
    owner_key: str


def authorize_report_view(
    principal: Principal | None,
    report: Report,
) -> Decision:
    """Quyết định đọc báo cáo theo danh tính, quyền và chủ sở hữu."""
    if principal is None:
        return Decision.DENY_NO_PRINCIPAL

    if VIEW_REPORT_PERMISSION not in principal.permissions:
        return Decision.DENY_MISSING_PERMISSION

    if principal.key != report.owner_key:
        return Decision.DENY_OWNER_MISMATCH

    return Decision.ALLOW
```

Một số lựa chọn giúp chính sách dễ kiểm thử và ít mơ hồ:

- `Principal | None` biểu diễn rõ trạng thái có hoặc không có danh tính. Không dùng chuỗi rỗng làm đại diện cho người chưa đăng nhập.
- `frozenset` biểu diễn tập quyền bất biến. Kiểm tra thành viên xác nhận đúng tên quyền, không phụ thuộc thứ tự.
- `Report` chỉ chứa khóa chủ sở hữu. Không cần nội dung báo cáo, kho dữ liệu hay mã định danh đối tượng để kiểm thử quan hệ sở hữu.
- `Decision` là một kết quả duy nhất. Không tách thành cặp `allowed` và `reason` có thể mâu thuẫn với nhau.
- Chỉ nhánh cuối cùng trả `ALLOW`, sau khi cả ba điều kiện đã đạt.

Hàm không đọc đồng hồ, biến môi trường, biến toàn cục có thể thay đổi, mạng hay cơ sở dữ liệu. Cùng đầu vào luôn cho cùng kết quả, không có tác dụng phụ. Vì vậy, kiểm thử tập trung vào chính sách thay vì công việc dựng hạ tầng.

Các khóa và tập quyền trong ví dụ đã là dữ liệu miền hợp lệ. Type hint và `dataclass` không tự kiểm tra mọi giá trị đầu vào lúc chạy. Kiểm tra định dạng dữ liệu, tạo danh tính tin cậy và nạp chủ sở hữu từ kho dữ liệu thuộc những ranh giới khác, không được kiểm chứng chỉ bằng các ca ở đây.

## 3. Viết bộ kiểm thử đầu vào và đầu ra rõ ràng

Bộ kiểm thử dưới đây dùng `unittest`, không cần framework web hay thư viện giả lập. Có thể đặt trong `test_policy.py`, cùng thư mục với `policy.py`.

Mỗi kiểm thử đi theo ba bước:

1. **Chuẩn bị:** tạo danh tính và báo cáo tổng hợp.
2. **Thực hiện:** gọi trực tiếp hàm chính sách.
3. **Đối chiếu:** so sánh chính xác với kết quả trong hợp đồng.

```python
import unittest

from policy import Decision, Principal, Report, authorize_report_view


class ReportViewPolicyTests(unittest.TestCase):
    def test_absent_principal_is_denied(self):
        report = Report(owner_key="nguoi_a")

        result = authorize_report_view(None, report)

        self.assertEqual(result, Decision.DENY_NO_PRINCIPAL)

    def test_owner_without_permission_is_denied(self):
        principal = Principal(
            key="nguoi_a",
            permissions=frozenset(),
        )
        report = Report(owner_key="nguoi_a")

        result = authorize_report_view(principal, report)

        self.assertEqual(result, Decision.DENY_MISSING_PERMISSION)

    def test_unrelated_permission_does_not_grant_read(self):
        principal = Principal(
            key="nguoi_a",
            permissions=frozenset({"report:export"}),
        )
        report = Report(owner_key="nguoi_a")

        result = authorize_report_view(principal, report)

        self.assertEqual(result, Decision.DENY_MISSING_PERMISSION)

    def test_reader_without_ownership_is_denied(self):
        principal = Principal(
            key="nguoi_b",
            permissions=frozenset({"report:view"}),
        )
        report = Report(owner_key="nguoi_a")

        result = authorize_report_view(principal, report)

        self.assertEqual(result, Decision.DENY_OWNER_MISMATCH)

    def test_missing_permission_has_priority_over_owner_mismatch(self):
        principal = Principal(
            key="nguoi_b",
            permissions=frozenset(),
        )
        report = Report(owner_key="nguoi_a")

        result = authorize_report_view(principal, report)

        self.assertEqual(result, Decision.DENY_MISSING_PERMISSION)

    def test_owner_with_read_permission_is_allowed(self):
        principal = Principal(
            key="nguoi_a",
            permissions=frozenset({"report:view"}),
        )
        report = Report(owner_key="nguoi_a")

        result = authorize_report_view(principal, report)

        self.assertEqual(result, Decision.ALLOW)

    def test_extra_permission_preserves_valid_owner_access(self):
        principal = Principal(
            key="nguoi_a",
            permissions=frozenset({"report:view", "report:export"}),
        )
        report = Report(owner_key="nguoi_a")

        result = authorize_report_view(principal, report)

        self.assertEqual(result, Decision.ALLOW)


if __name__ == "__main__":
    unittest.main()
```

Người học chạy các ca trong môi trường thực hành của mình bằng:

```bash
python -m unittest -v test_policy
```

Với nguyên vẹn hai đoạn mã trên, kỳ vọng là bảy kiểm thử thành công. Lệnh chỉ nạp các module cục bộ và chạy hàm trong tiến trình. Nó không mở cổng mạng, gọi URL hay tạo dữ liệu trên hệ thống bên ngoài.

### Vì sao phải có cả ca được phép?

Ba ca từ chối chính xác nhận ba cổng kiểm soát. Ca được phép xác nhận hợp đồng có thể thỏa mãn: chủ sở hữu có đúng quyền đọc thực sự nhận `ALLOW`. Nếu chỉ có các ca từ chối, một thay đổi vô tình làm mọi trường hợp đều bị từ chối có thể không bị các ca ấy phát hiện.

Ca có thêm quyền khác xác nhận rằng chính sách yêu cầu **có chứa** `report:view`, chứ không yêu cầu tập quyền chỉ được có duy nhất quyền này. Điều đó giúp kiểm thử bám sát ý nghĩa nghiệp vụ thay vì bám vào một hình dạng fixture quá hẹp.

### Vì sao so sánh với mã quyết định cụ thể?

Trong các ca từ chối, chỉ khẳng định “khác `ALLOW`” không xác nhận được lý do từ chối đúng theo hợp đồng. So sánh với `DENY_MISSING_PERMISSION` hoặc `DENY_OWNER_MISMATCH` giúp phân biệt lỗi ở dữ liệu chuẩn bị và sự thay đổi có chủ ý về thứ tự chính sách.

Không dùng tính đúng/sai ngầm định của đối tượng `Enum` để suy ra quyền truy cập. Khi cần biết có được phép hay không, so sánh rõ với `Decision.ALLOW`.

Các mã lý do này phục vụ kiểm thử và xử lý nội bộ. Bài học không quy định thông báo cho người dùng cuối hoặc cách chuyển kết quả sang giao thức bên ngoài.

## 4. Kiểm thử quan hệ sở hữu bằng ma trận tổng hợp

Một ca `người_b` với báo cáo của `người_a` chứng minh một trường hợp không cùng chủ sở hữu. Để hợp đồng rõ theo cả hai chiều, hãy xem một ma trận nhỏ đã biết trước. Cả hai danh tính đều có quyền đọc; như vậy kết quả chỉ còn phụ thuộc điều kiện sở hữu.

| Danh tính tổng hợp | Chủ báo cáo tổng hợp | Quyền đọc | Kết quả |
|---|---|---|---|
| `nguoi_a` | `nguoi_a` | Có | `ALLOW` |
| `nguoi_a` | `nguoi_b` | Có | `DENY_OWNER_MISMATCH` |
| `nguoi_b` | `nguoi_a` | Có | `DENY_OWNER_MISMATCH` |
| `nguoi_b` | `nguoi_b` | Có | `ALLOW` |

Đây là tích của hai tập fixture cố định, không phải danh sách tài khoản hay đối tượng lấy từ ứng dụng thật. Không có thao tác tìm kiếm tài nguyên, thay đổi địa chỉ truy cập hay tương tác với endpoint.

Có thể thêm phương thức sau vào lớp `ReportViewPolicyTests`, phía trên khối `if __name__ == "__main__":` của tệp kiểm thử:

```python
    def test_explicit_ownership_matrix(self):
        cases = (
            ("a_reads_a", "nguoi_a", "nguoi_a", Decision.ALLOW),
            (
                "a_reads_b",
                "nguoi_a",
                "nguoi_b",
                Decision.DENY_OWNER_MISMATCH,
            ),
            (
                "b_reads_a",
                "nguoi_b",
                "nguoi_a",
                Decision.DENY_OWNER_MISMATCH,
            ),
            ("b_reads_b", "nguoi_b", "nguoi_b", Decision.ALLOW),
        )

        for label, principal_key, owner_key, expected in cases:
            with self.subTest(case=label):
                principal = Principal(
                    key=principal_key,
                    permissions=frozenset({"report:view"}),
                )
                report = Report(owner_key=owner_key)

                result = authorize_report_view(principal, report)

                self.assertEqual(result, expected)
```

Điểm quan trọng là cột kết quả được ghi tường minh. Không tính `expected` bằng cách gọi lại hàm chính sách hoặc sao chép toàn bộ các nhánh của hàm vào mã kiểm thử. Bảng kỳ vọng là bản mô tả nghiệp vụ độc lập để đối chiếu với triển khai.

`subTest` gắn tên cho từng dòng, nên một thông báo thất bại có thể chỉ ra chính xác quan hệ fixture cần xem xét. Đây vẫn là một phương thức kiểm thử với bốn ca con, không phải bốn lượt gọi dịch vụ.

## 5. Giữ kiểm thử độc lập với phiên làm việc và thứ tự chạy

Ứng dụng Python thường có nhiều lớp cùng cần quyết định phân quyền: giao diện dòng lệnh, bộ xử lý yêu cầu của dịch vụ web, hoặc worker chạy tác vụ nền. Tách chính sách khỏi các lớp đó giúp hợp đồng được kiểm thử mà không cần khởi động WSGI, ASGI, hàng đợi hay cơ sở dữ liệu.

Trong lớp kiểm thử hiện tại:

- Tạo `Principal` và `Report` mới cho từng ca. Không dùng đối tượng “người dùng hiện tại” có thể bị ca trước thay đổi.
- Dùng khóa và quyền cố định, không sinh dữ liệu ngẫu nhiên khi điều đó không phục vụ hợp đồng đang kiểm tra.
- Không dùng dữ liệu cá nhân hoặc thông tin đăng nhập thật để làm fixture.
- Đối chiếu kết quả trả về, không phụ thuộc thứ tự nhánh nội bộ hay số lần đọc thuộc tính.
- Không thay thế chính hàm cần kiểm thử bằng mock. Mục tiêu là chạy chính sách thật trên dữ liệu tổng hợp.

Nếu cần xác nhận một lời gọi không ảnh hưởng đến lời gọi sau, có thể thêm ca chuỗi sau vào cùng lớp kiểm thử:

```python
    def test_decisions_do_not_carry_between_calls(self):
        owner = Principal(
            key="nguoi_a",
            permissions=frozenset({"report:view"}),
        )
        other_reader = Principal(
            key="nguoi_b",
            permissions=frozenset({"report:view"}),
        )
        report = Report(owner_key="nguoi_a")

        before = authorize_report_view(owner, report)
        denied = authorize_report_view(other_reader, report)
        after = authorize_report_view(owner, report)

        self.assertEqual(before, Decision.ALLOW)
        self.assertEqual(denied, Decision.DENY_OWNER_MISMATCH)
        self.assertEqual(after, Decision.ALLOW)
```

Ca này nêu một chuỗi đầu vào xác định và ba đầu ra mong đợi, không dựa vào test khác chạy trước. Nó hỗ trợ xác nhận tính độc lập giữa các lời gọi; một chuỗi riêng lẻ không phải bằng chứng đầy đủ cho mọi dạng trạng thái có thể có trong cả ứng dụng.

`frozen=True` và `frozenset` cũng làm rõ ý định: hàm quyết định không được sửa danh tính, tập quyền hay chủ sở hữu. Trong mô hình này các trường đều là chuỗi hoặc tập chuỗi bất biến, nên không có danh sách lồng bên trong cần dựng lại giữa các ca.

## 6. Đọc kết quả thất bại theo hợp đồng nghiệp vụ

Khi một ca không cho kết quả mong đợi, trước tiên đọc tên ca, dữ liệu chuẩn bị và cột kỳ vọng. Không sửa kỳ vọng chỉ để bộ kiểm thử chuyển sang trạng thái thành công.

| Ca không đạt | Điều cần đối chiếu trước |
|---|---|
| Không có danh tính không nhận `DENY_NO_PRINCIPAL` | Có truyền đúng `None` không; hợp đồng thiếu danh tính có bị thay đổi không? |
| Chủ sở hữu thiếu quyền không nhận `DENY_MISSING_PERMISSION` | Tập quyền fixture có thực sự không chứa `report:view` không? |
| Người có quyền nhưng khác chủ không nhận `DENY_OWNER_MISMATCH` | Danh tính có đúng quyền đọc không; hai khóa có thực sự khác nhau không? |
| Chủ sở hữu có quyền không nhận `ALLOW` | Có đủ cả ba điều kiện không; có nhập sai tên quyền không? |
| Ca thiếu quyền và khác chủ cho lý do khác | Thứ tự ưu tiên lý do có còn đúng với hợp đồng đã chốt không? |

Một lỗi thiết kế ca kiểm thử thường gặp là vô tình thiếu hai điều kiện trong khi muốn kiểm tra riêng một điều kiện. Để kiểm tra sở hữu, trước hết phải cung cấp danh tính có quyền đọc. Để kiểm tra thiếu quyền, nên bắt đầu bằng chủ sở hữu hợp lệ. Sau đó mới thêm ca vi phạm nhiều điều kiện để kiểm tra thứ tự ưu tiên.

Nếu nghiệp vụ thực sự thay đổi, hãy cập nhật phát biểu quy tắc và bảng quyết định trước, rồi mới sửa hàm và bộ kiểm thử tương ứng. Ví dụ, cho phép chia sẻ báo cáo sẽ là một hợp đồng mới, không phải lý do để âm thầm thay kỳ vọng của ca chủ sở hữu hiện tại.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ có ca bị từ chối | Không chứng minh hợp đồng có thể được thỏa mãn; bỏ sót việc vô tình từ chối mọi đầu vào | Giữ ca chủ `nguoi_a` có `report:view` với kỳ vọng `Decision.ALLOW` |
| Ca muốn xét sở hữu lại có tập quyền rỗng | Hàm kết thúc ở điều kiện quyền; kết quả chưa phản ánh nhánh sở hữu | Cung cấp `report:view` cho danh tính khác chủ, rồi khẳng định `DENY_OWNER_MISMATCH` |
| Đối chiếu bằng tính đúng/sai ngầm định của `Enum` | Thành viên `Enum` không đại diện trực tiếp cho boolean được phép; ca không kiểm tra đúng hợp đồng | So sánh chính xác với `Decision.ALLOW` hoặc một mã từ chối cụ thể |
| Lấy giá trị vừa trả về làm kỳ vọng | Hàm tự trở thành đáp án của chính nó; kiểm thử không còn đối chiếu độc lập | Chốt bảng quyết định trước và ghi hằng `Decision` tương ứng trong từng ca |
| Dùng đối tượng “người dùng hiện tại” thay đổi giữa các ca | Trạng thái dùng chung làm kết quả phụ thuộc thứ tự chạy | Tạo fixture bất biến cục bộ trong từng ca; ca chuỗi phải tự chuẩn bị toàn bộ đầu vào |
| Đổi kỳ vọng khi ca thiếu nhiều điều kiện không đạt | Che khuất thay đổi về hợp đồng ưu tiên lý do | Giữ ca thiếu quyền và khác chủ; đối chiếu ưu tiên ở mục 1 trước khi điều chỉnh đặc tả |
| Kết luận toàn bộ ứng dụng được bảo đảm chỉ vì các ca hàm thuần đạt | Chưa kiểm chứng lớp gọi, nguồn danh tính hay nguồn chủ sở hữu | Ghi rõ phạm vi đơn vị; quản lý yêu cầu kiểm chứng các ranh giới riêng, không gán kết quả của bài này cho chúng |

## Bài thực hành

Giữ nguyên mô hình và hàm `authorize_report_view`. Chỉ thêm kiểm thử với fixture cục bộ, không tạo lớp web hay kết nối hệ thống khác.

### Đề bài

1. Tạo báo cáo có `owner_key="nguoi_c"` và danh tính `nguoi_c` có tập quyền rỗng. Viết một kiểm thử đối chiếu quyết định cụ thể.
2. Tạo riêng báo cáo của `nguoi_c` và danh tính `nguoi_c` chỉ có quyền `report:comment`. Viết một kiểm thử xác định quyền này có đủ cho hành động đọc hay không.
3. Tạo riêng báo cáo của `nguoi_c` và danh tính `nguoi_d` có quyền `report:view`. Viết một kiểm thử đối chiếu kết quả của quan hệ sở hữu.
4. Tạo riêng báo cáo của `nguoi_c` và danh tính `nguoi_c` có cả `report:view` và `report:comment`. Viết một kiểm thử đối chiếu quyết định khi có thêm quyền không liên quan.
5. Tạo riêng báo cáo của `nguoi_c` và truyền danh tính `None`. Viết một kiểm thử đối chiếu mã quyết định cho trạng thái này.
6. Tạo `report = Report(owner_key="nguoi_d")`, chủ `nguoi_d` có `report:view` và người `nguoi_e` có tập quyền rỗng. Thiết kế một phương thức kiểm thử gọi lần lượt với chủ, người `nguoi_e`, `None`, rồi lại chủ trên cùng báo cáo. Đầu ra cần nộp: bảng bốn quyết định theo thứ tự, mã kiểm thử đối chiếu đủ bốn kết quả và một câu giải thích điều kiện nào quyết định kết quả thứ hai. Không phụ thuộc các bài trước hoặc sửa hàm chính sách.

Với bài 1–5, ghi tên ca có ý nghĩa, tạo đủ đầu vào và khẳng định chính xác một giá trị `Decision`; bài 6 đối chiếu cả bộ bốn quyết định. Trước khi viết mã, điền kết quả mong đợi ra giấy hoặc vào bảng mô tả. Không lấy kết quả vừa chạy của hàm làm đáp án mặc định.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

| Bài | Kết quả cần khẳng định | Lý do |
|---|---|---|
| 1 | `DENY_MISSING_PERMISSION` | Sở hữu đúng nhưng không có quyền đọc |
| 2 | `DENY_MISSING_PERMISSION` | Quyền bình luận không cấp quyền đọc |
| 3 | `DENY_OWNER_MISMATCH` | Có quyền đọc nhưng không phải chủ sở hữu |
| 4 | `ALLOW` | Có danh tính, đúng quyền và cùng chủ sở hữu |
| 5 | `DENY_NO_PRINCIPAL` | Chưa có danh tính đã xác thực |
| 6 | `ALLOW`, `DENY_MISSING_PERMISSION`, `DENY_NO_PRINCIPAL`, `ALLOW` | Ca thứ hai thiếu quyền lẫn sở hữu nên ưu tiên thiếu quyền; ca cuối xác nhận một lần từ chối không ảnh hưởng quyết định hợp lệ tiếp theo |

Bài 1–5: mỗi bài là một phương thức với đúng dữ kiện ở đề và một lời gọi `self.assertEqual` đối chiếu với giá trị `Decision` ở dòng tương ứng. Tập quyền phải dùng `frozenset`; mỗi phương thức tự tạo báo cáo, kể cả khi các báo cáo cùng chủ `nguoi_c`.

Mã gợi ý cho bài 6, thêm trong lớp `ReportViewPolicyTests`:

```python
    def test_explicit_decision_sequence(self):
        report = Report(owner_key="nguoi_d")
        owner = Principal("nguoi_d", frozenset({"report:view"}))
        other_without_permission = Principal("nguoi_e", frozenset())

        results = (
            authorize_report_view(owner, report),
            authorize_report_view(other_without_permission, report),
            authorize_report_view(None, report),
            authorize_report_view(owner, report),
        )

        self.assertEqual(
            results,
            (
                Decision.ALLOW,
                Decision.DENY_MISSING_PERMISSION,
                Decision.DENY_NO_PRINCIPAL,
                Decision.ALLOW,
            ),
        )
```

Kỳ vọng được ghi tường minh, nên kiểm thử không tự tính lại chính sách. Cả bốn lời gọi dùng dữ liệu miền tổng hợp và cùng báo cáo bất biến.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có danh tính đã xác thực chưa đủ để được đọc báo cáo?
2. Vì sao sở hữu báo cáo và có quyền `report:view` không thay thế được nhau?
3. Nếu một danh tính vừa thiếu quyền vừa khác chủ, vì sao cần chốt lý do ưu tiên?
4. Kiểm thử chính sách khác gì kiểm thử rằng mọi lớp gọi đều sử dụng chính sách?
5. `frozen=True` và type hint có tự xác thực nguồn danh tính hoặc kiểm tra mọi dữ liệu lúc chạy không?
6. Thêm quyền `report:comment` vào một chủ đã có `report:view` có làm thay đổi quyết định không? Vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Danh tính chỉ trả lời ai đang thực hiện thao tác. Hợp đồng còn yêu cầu đúng quyền đọc và đúng chủ sở hữu, nên một danh tính có thể vẫn nhận quyết định từ chối.
2. Quyền mô tả hành động được xét, còn sở hữu mô tả quan hệ với báo cáo. Hợp đồng dùng phép hội của cả hai; đạt một điều kiện không bù cho điều kiện kia.
3. Một đầu vào có thể không đạt nhiều điều kiện. Quy tắc ưu tiên làm kết quả nội bộ duy nhất và ổn định; trong bài này là `DENY_MISSING_PERMISSION`.
4. Kiểm thử hàm thuần xác nhận các đầu vào đã nêu cho kết quả đúng khi gọi hàm trực tiếp. Nó không kiểm chứng cách lớp khác tạo dữ liệu hoặc có gọi hàm hay không, nên không thay thế kiểm thử ranh giới.
5. Không. `frozen=True` hạn chế việc gán lại trường thông thường; type hint mô tả kiểu mong đợi. Nguồn danh tính tin cậy và tính hợp lệ của dữ liệu cần được bảo đảm ở ranh giới thích hợp.
6. Không thay đổi: vẫn `ALLOW` nếu chủ và danh tính hợp lệ. Hàm kiểm tra sự hiện diện của quyền đọc, không kiểm tra tập quyền phải bằng một tập đơn phần tử.

</details>

## Checklist trước khi xuất bản

- [ ] Hợp đồng ghi rõ `ALLOW` khi và chỉ khi đủ danh tính, quyền đọc và sở hữu.
- [ ] Có ca `None` nhận chính xác `DENY_NO_PRINCIPAL`.
- [ ] Có ca chủ sở hữu với tập quyền rỗng nhận `DENY_MISSING_PERMISSION`.
- [ ] Có ca chỉ mang quyền khác để xác nhận nó không thay thế quyền đọc.
- [ ] Có ca danh tính đủ quyền nhưng khác chủ nhận `DENY_OWNER_MISMATCH`.
- [ ] Có ca chủ đủ quyền nhận `ALLOW`, kể cả khi có thêm quyền khác.
- [ ] Có ca thiếu nhiều điều kiện xác nhận đúng lý do ưu tiên đã chốt.
- [ ] Các kỳ vọng được viết trước và độc lập, không lấy từ kết quả của chính hàm.
- [ ] Mỗi ca tự chuẩn bị fixture tổng hợp, không phụ thuộc test chạy trước hay hạ tầng.
- [ ] Hai tệp cơ sở được đặt cùng thư mục; khi người học chạy lệnh đã nêu, cần đối chiếu đủ bảy kiểm thử cơ sở.
- [ ] Kết luận ghi rõ giới hạn kiểm thử hàm thuần; không suy ra việc mọi lớp gọi đều thực thi chính sách.

## 7. Phạm vi bảo đảm khi đưa vào quy trình phát hành

Bộ kiểm thử này phù hợp để chạy nhanh trong bước kiểm thử của ứng dụng Python trước khi đóng gói hoặc phát hành. Nó bảo đảm các ví dụ đầu vào đã nêu được xử lý đúng bởi hàm chính sách đang được nạp. Khi thêm chính sách mới, bổ sung bảng quyết định và các ca tương ứng thay vì chỉ tăng số lượng fixture tương tự nhau.

Tuy nhiên, kiểm thử hàm thuần không tự chứng minh rằng mọi đường thực thi của ứng dụng đều gọi hàm này, rằng danh tính được xác thực đúng, hoặc rằng chủ sở hữu được lấy từ nguồn tin cậy. Những điều đó cần kiểm thử riêng ở ranh giới tích hợp thích hợp trong phạm vi được cho phép. Bài này không triển khai các ranh giới đó và không suy diễn trạng thái an toàn của một dịch vụ từ kết quả kiểm thử cục bộ.

Trước khi coi phần chính sách này đã có kiểm thử hữu ích, cần trả lời được:

- Không có danh tính có nhận quyết định từ chối cụ thể không?
- Chủ sở hữu thiếu quyền có bị từ chối không?
- Người có quyền nhưng không cùng chủ sở hữu có bị từ chối không?
- Chủ sở hữu có đủ quyền có được phép không?
- Một ca thiếu nhiều điều kiện có kết quả đúng thứ tự ưu tiên không?
- Từng ca có đầu vào tổng hợp và kỳ vọng rõ ràng, không phụ thuộc hạ tầng hoặc thứ tự chạy không?

Cốt lõi của bài là một hợp đồng đơn giản nhưng kiểm chứng được: danh tính, quyền và quan hệ sở hữu phải đồng thời hợp lệ. Kiểm thử có giá trị khi diễn đạt rõ từng điều kiện ấy bằng đầu vào cụ thể và quyết định mong đợi, bao gồm cả các từ chối bình thường lẫn trường hợp được phép.

## Tài liệu tham khảo

- [Python — unittest](https://docs.python.org/3/library/unittest.html)  
  Tra cứu cấu trúc `TestCase`, `assertEqual`, `subTest` và cách chạy kiểm thử từ dòng lệnh.
- [Python — dataclasses](https://docs.python.org/3/library/dataclasses.html)  
  Tra cứu cách định nghĩa mô hình dữ liệu và ý nghĩa, giới hạn của tùy chọn `frozen=True`.
- [Python — enum](https://docs.python.org/3/library/enum.html)  
  Tra cứu thành viên `Enum` và cách biểu diễn tập kết quả có tên cho quyết định chính sách.
