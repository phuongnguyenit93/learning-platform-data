# Tách bước build artifact với bước triển khai để giữ cùng một bản đã kiểm tra

> **Trọng tâm bài học:** Nhận diện chính xác artifact đã kiểm tra và tách việc tạo ứng viên khỏi quyết định phê duyệt chuyển tiếp. **Nguyên tắc cốt lõi:** Giữ nguyên đầu ra đã chốt, ràng buộc bằng chứng và phê duyệt vào đúng đối tượng, rồi từ chối khi chuỗi tham chiếu không khớp hoặc còn thiếu.

Một ứng dụng Python có thể đã vượt qua kiểm thử trên mã nguồn nhưng vẫn gặp lỗi khi phát hành: gói cài đặt thiếu tệp dữ liệu, phiên bản phụ thuộc thay đổi, hoặc tiến trình web sử dụng một gói khác với gói đã được kiểm tra. Nếu mỗi môi trường lại tạo gói từ cùng một commit, nhóm phát triển đang kiểm tra nhiều đầu ra khác nhau mà gọi chung là “một phiên bản”.

Nguyên tắc của bài học là **tạo một lần cho một ứng viên và một đích tương thích, kiểm tra đầu ra đó, rồi chỉ chuyển tiếp chính đầu ra đã được nhận diện**. Việc xét duyệt phát hành nằm sau bước tạo và kiểm tra artifact; xét duyệt không làm phát sinh một lần build mới.

Bài này dùng các bản ghi và chuỗi byte tổng hợp do người học sở hữu, hoàn toàn ngoại tuyến. Không có lệnh build, cấu hình chạy CI, kết nối máy chủ, thông tin đăng nhập, thao tác triển khai hay xuất bản gói. Từ “production-sim” trong ví dụ chỉ là một nhãn dữ liệu, không phải môi trường thật.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt mã nguồn, artifact, bằng chứng kiểm thử, yêu cầu chuyển tiếp và quyết định phê duyệt.
- Giải thích vì sao cùng commit hoặc cùng tên phiên bản chưa đủ để chứng minh cùng một bản đã kiểm tra.
- Thiết kế chuỗi tham chiếu bằng digest để gắn kết quả kiểm tra và phê duyệt với đúng ứng viên.
- Từ chối khi byte nhận được, bằng chứng, cấu hình yêu cầu hoặc phạm vi phê duyệt không khớp.
- Nêu giới hạn của nguyên tắc build-once đối với phụ thuộc, môi trường chạy, cơ sở dữ liệu và khả năng quay lui.

Kiến thức nền cần có: biết gói Python là gì, hiểu kiểm thử tự động và đọc được mã Python sử dụng `dataclass`, từ điển và hàm. Ví dụ chọn Python 3.12 và chỉ dùng thư viện chuẩn.

## 1. “Cùng một bản” phải có nghĩa cụ thể

### Mã nguồn không phải sản phẩm đã đóng gói

Commit xác định một trạng thái mã nguồn trong hệ quản lý phiên bản. Artifact là kết quả cụ thể dùng để chuyển giao, chẳng hạn wheel của ứng dụng hoặc một tập gói đã được mô tả đầy đủ. Từ cùng mã nguồn, hai lần tạo gói có thể nhận đầu vào khác nhau: công cụ đóng gói, phụ thuộc được phân giải, tệp sinh tự động hoặc môi trường nền.

Vì vậy, quan hệ cần lưu là:

```text
Một trạng thái nguồn
    └── một lần tạo ứng viên cho một đích tương thích
          └── artifact có định danh và digest cụ thể
                └── bằng chứng kiểm tra chính artifact đó
                      └── yêu cầu chuyển tiếp cụ thể
                            └── quyết định phê duyệt yêu cầu đó
```

Một commit có thể có nhiều ứng viên hợp lệ. Mỗi ứng viên cần định danh riêng; kết quả đạt của ứng viên trước không tự động trở thành kết quả đạt của ứng viên sau.

Sơ đồ sau mô tả quan hệ logic của các bản ghi trong mô hình ngoại tuyến, không phải cấu hình CI hay quy trình triển khai có thể thực thi:

```mermaid
flowchart TD
    S["Nguồn tổng hợp và hồ sơ đích"] --> C["Ứng viên: ID và digest đã chốt"]
    C --> T["Bằng chứng kiểm tra đúng artifact"]
    T --> R["Yêu cầu: ứng viên, bằng chứng, đích, cấu hình"]
    R --> P["Phê duyệt riêng cho digest yêu cầu"]
    P --> V{"Byte và chuỗi bản ghi đều khớp?"}
    C -.-> V
    T -.-> V
    V -->|Có| E["ELIGIBLE_OFFLINE: chỉ kết luận"]
    V -->|Không hoặc thiếu| X["Từ chối và giữ nguyên bản ghi"]
```

### Ba loại định danh thường bị nhầm

| Dữ liệu | Trả lời được câu hỏi nào? | Không chứng minh được điều gì? |
|---|---|---|
| Phiên bản dễ đọc, như `2.4.0` | Nhóm đang nói về dòng phát hành nào? | Hai tệp có cùng byte hay không |
| ID đối tượng lưu trữ | Đang tham chiếu đối tượng nào trong một phạm vi lưu trữ xác định? | Nội dung nhận được có đúng nội dung mong đợi hay không |
| Digest nội dung, như SHA-256 | Byte nhận được có khớp digest mong đợi hay không? | Ai tạo nó, ai có quyền duyệt, hoặc nó có đúng nghiệp vụ hay không |

Tên tệp dùng để đọc và tra cứu; ID dùng để chọn đối tượng; digest dùng để đối chiếu nội dung. Nên giữ cả ba thay vì bắt một trường làm mọi việc. Không chọn lại ứng viên bằng nhãn thay đổi được như “bản mới nhất” sau khi đã phê duyệt một ứng viên cụ thể.

Trong bài này, digest có dạng `sha256:` cộng chuỗi thập lục phân của kết quả băm. `hashlib.sha256()` nhận dữ liệu byte và `hexdigest()` trả kết quả dạng chuỗi hex theo [tài liệu Python 3.12 về hashlib](https://docs.python.org/3.12/library/hashlib.html). Digest chỉ hữu ích khi giá trị mong đợi đến từ bản ghi đã được tin cậy, không phải khi tự lấy digest của bất kỳ tệp nào vừa nhận rồi coi đó là bằng chứng phê duyệt.

### Build-once khác reproducible build

- **Build-once:** giữ và dùng lại cùng đầu ra đã kiểm tra cho các lần chuyển tiếp của ứng viên đó.
- **Reproducible build:** có thể tạo lại đầu ra khớp byte từ tập đầu vào và điều kiện đã xác định.

Hai mục tiêu hỗ trợ nhau nhưng không thay thế nhau. Có khả năng tái tạo không phải lý do để build lại ở bước chuyển tiếp. Ngược lại, giữ nguyên một artifact không tự chứng minh quy trình tạo nó có thể tái lập.

“Build một lần” cũng không có nghĩa một tệp dùng được cho mọi hệ điều hành hay kiến trúc. Với các đích không tương thích, cần một artifact hoặc tập artifact đã xác định cho mỗi đích, cùng bằng chứng phù hợp.

## 2. Xác định ranh giới artifact của ứng dụng Python

Wheel là định dạng phân phối Python có phần mở rộng `.whl`; đặc tả mô tả nó là một kho lưu trữ ZIP với cấu trúc dành cho cài đặt. Wheel không mặc nhiên là ảnh chụp toàn bộ môi trường thực thi. Xem [đặc tả wheel của Python Packaging](https://packaging.python.org/en/latest/specifications/binary-distribution-format/).

Với ứng dụng Python, câu hỏi quan trọng là: **artifact được kiểm tra đã bao gồm những gì và còn phụ thuộc vào những gì bên ngoài?**

| Thành phần | Cách đưa vào hợp đồng ứng viên |
|---|---|
| Mã ứng dụng, template, tệp dữ liệu cần thiết | Nằm trong artifact hoặc tập artifact có danh mục rõ ràng |
| Phụ thuộc Python | Có danh sách chính xác và nhận diện nội dung của những gói cần dùng, không chỉ khoảng phiên bản |
| Python và nền tảng thực thi | Có hồ sơ tương thích được ghi nhận và kiểm tra |
| Lệnh vào CLI, WSGI/ASGI hoặc tác vụ nền | Có mô tả tiến trình tương ứng với cùng phiên bản ứng dụng |
| Cấu hình theo môi trường | Có revision/tham chiếu riêng trong yêu cầu phát hành, không bí mật nào nằm trong ví dụ hay manifest công khai |
| Lược đồ cơ sở dữ liệu và hợp đồng API liên quan | Có điều kiện tương thích và đánh giá riêng, không suy ra chỉ từ digest mã ứng dụng |

Ví dụ, cùng wheel ứng dụng có thể cung cấp công cụ dòng lệnh và mã cho dịch vụ web. Nhưng máy chủ WSGI/ASGI, thư viện kết nối cơ sở dữ liệu và tiến trình tác vụ nền vẫn thuộc phần môi trường/phụ thuộc cần quản lý. Giữ wheel ứng dụng mà để những thành phần đó thay đổi tự do chưa tạo thành một bản phát hành được nhận diện đầy đủ.

Đối với wheel, các thẻ tương thích có cấu trúc `{python tag}-{abi tag}-{platform tag}`. Không suy ra một wheel chứa phần mở rộng nhị phân có thể dùng cho nền tảng khác chỉ vì tên ứng dụng và số phiên bản giống nhau. Đây là ý nghĩa của [đặc tả platform compatibility tags](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/), không phải bảo đảm rằng mọi phụ thuộc ngoài Python đều đã được bao phủ.

Có hai mức bảo đảm cần phân biệt:

1. **Giữ nguyên gói ứng dụng:** cùng byte của wheel, nhưng môi trường cài đặt được quản lý riêng.
2. **Giữ nguyên toàn bộ tập đầu vào thực thi đã đóng băng:** gói ứng dụng, phụ thuộc và nền tảng đều có nhận diện, với cấu hình môi trường được ghép vào bằng tham chiếu riêng.

Mức thứ nhất vẫn hữu ích, nhưng không được mô tả như mức thứ hai. Nếu một thành phần còn được phân giải lại từ một nguồn thay đổi được, cần ghi nhận lỗ hổng về khả năng tái lập thay vì khẳng định đã giữ nguyên toàn bộ ứng dụng.

## 3. Tách tạo ứng viên, kiểm tra, phê duyệt và chuyển tiếp

Theo [Twelve-Factor App về build, release và run](https://12factor.net/build-release-run), build biến mã nguồn thành đầu ra; release kết hợp đầu ra với cấu hình; run thực thi release đó. Bài này dùng sự phân tách ấy để thiết kế các bản ghi độc lập. Một release thay đổi cấu hình phải có nhận diện riêng dù vẫn dùng cùng artifact.

### Hợp đồng giữa các bước

| Bước logic | Đầu vào | Bản ghi đầu ra cần giữ | Không được suy diễn |
|---|---|---|---|
| Tạo ứng viên | Nguồn và các đầu vào đã xác định | ID ứng viên, ID artifact, digest, hồ sơ đích, nguồn gốc | Tạo xong đồng nghĩa được phép phát hành |
| Kiểm tra artifact | Đúng artifact đã nhận diện | Kết quả và phạm vi kiểm tra, liên kết đến digest ứng viên/artifact | Kiểm tra cây mã nguồn là đủ cho gói cuối cùng |
| Lập yêu cầu | Ứng viên và bằng chứng đã chọn | Digest ứng viên, digest bằng chứng, môi trường đích, revision cấu hình | Bản mới hơn tự thay thế bản đang xin duyệt |
| Phê duyệt | Yêu cầu bất biến đã được xem xét | Quyết định gắn với digest yêu cầu và chủ thể duyệt | Một chữ “đồng ý” áp dụng cho mọi ứng viên |
| Xét điều kiện chuyển tiếp | Byte và toàn bộ chuỗi bản ghi | Kết luận khớp hoặc lý do từ chối | Đủ điều kiện đồng nghĩa hệ thống thật đã chạy thành công |

Phê duyệt phải diễn ra sau khi ứng viên và bằng chứng đã được chốt. Người duyệt cần biết chính xác ứng viên nào, tới môi trường nào, với revision cấu hình nào. Nếu một trong các trường ấy đổi, lập yêu cầu mới và xét duyệt lại; không áp dụng ngầm quyết định cũ.

Trong thiết kế thật, quyền tạo artifact và quyền phê duyệt nên được phân định bằng cơ chế của hệ thống, không chỉ bằng tên hai công việc. Một trường văn bản chứa tên người duyệt không xác thực danh tính của người đó. Ví dụ ngoại tuyến bên dưới chỉ minh họa quan hệ dữ liệu, không cung cấp cơ chế cấp quyền.

### Kiểm tra nào cần gắn với artifact?

Kiểm thử đơn vị trên mã nguồn cho phản hồi sớm. Trước khi coi một ứng viên là đủ điều kiện chuyển tiếp, cần thêm bằng chứng cho sản phẩm được đóng gói: các thành phần bắt buộc có mặt, lệnh vào được khai báo đúng, và các đường sử dụng cần thiết hoạt động trong môi trường kiểm tra đã xác định. Với ứng dụng web hoặc worker, cần nêu rõ kiểm tra đang bao phủ loại tiến trình nào.

Bằng chứng nên ghi ít nhất: đối tượng được kiểm tra, bộ kiểm tra/hồ sơ kiểm tra, kết quả và ngữ cảnh thực thi. Một báo cáo “đạt” nhưng không có đối tượng kiểm tra không chứng minh được gói đang xin chuyển tiếp chính là gói đã đạt.

Khi chuyển sang môi trường khác, có thể cần kiểm tra cấu hình và tương thích bổ sung. **Kiểm tra lại cùng artifact** khác với **tạo lại artifact rồi kiểm tra một thứ khác**.

## 4. Sản phẩm mẫu: mô hình ngoại tuyến với chuỗi tham chiếu không đổi

Ta dùng ứng dụng giả định `receipt-demo`. Hai đối tượng A và B là các đoạn văn bản vô hại do ví dụ tự định nghĩa trong bộ nhớ. Chúng không phải wheel, chương trình hay sản phẩm đã build. Kết quả kiểm tra trong dữ liệu cũng chỉ là fixture tổng hợp, không phải báo cáo từ một lần kiểm thử ứng dụng thật.

Kịch bản đầu-cuối chọn `candidate-A`, đối tượng `lab-object-A`, hồ sơ `cpython-3.12-lab`, bằng chứng `packaged-app-lab-v1` và yêu cầu tới nhãn `production-sim` với cấu hình `cfg-008`. Đầu ra là một kết luận đối chiếu, không phải bản phát hành: ca A có chuỗi khớp; các ca B–E lần lượt minh họa chọn nhầm byte, chọn nhầm bằng chứng, đổi phạm vi yêu cầu và thiếu phê duyệt. Hai phần mã dưới đây cùng khối kết quả ở phần 5 tạo thành sản phẩm mẫu hoàn chỉnh; chỉ đọc và phân tích dữ liệu tổng hợp, không thực thi.

Mô hình gồm bốn loại manifest, biểu diễn bằng `dataclass` và tuần tự hóa JSON trong bộ nhớ:

```text
Candidate ───────> artifact_sha256 ───────> byte của đối tượng
    ↑ digest
Evidence ────────> candidate_sha256 + artifact_sha256
    ↑ digest
PromotionRequest > candidate_sha256 + evidence_sha256
                   + target + config_revision + runtime_profile
    ↑ digest
Approval ────────> request_sha256 + decision + reviewer
```

Việc ràng buộc bằng chứng vào digest của toàn bộ ứng viên giúp tránh lấy kết quả của một hồ sơ ứng viên khác chỉ vì chúng có cùng tên ứng dụng. Việc ràng buộc phê duyệt vào digest yêu cầu giúp bao phủ cả môi trường đích và revision cấu hình.

### Khai báo dữ liệu tổng hợp

Toàn bộ đoạn mã trong phần 4 và phần 5 nối tiếp nhau thành một ví dụ. Không cần tạo tệp manifest. Hàm `digest_record()` định nghĩa cách mã hóa JSON riêng cho fixture này: khóa được sắp thứ tự, không chèn khoảng trắng và dùng UTF-8. Các tùy chọn mã hóa được mô tả trong [tài liệu json của Python 3.12](https://docs.python.org/3.12/library/json.html). Đây **không phải** tuyên bố về một chuẩn canonical JSON dùng chung giữa các ngôn ngữ.

```python
from dataclasses import asdict, dataclass
import hashlib
import json


def digest_bytes(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def digest_record(record) -> str:
    encoded = json.dumps(
        asdict(record),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")
    return digest_bytes(encoded)


@dataclass(frozen=True)
class Candidate:
    schema_version: int
    candidate_id: str
    source_revision: str
    artifact_id: str
    artifact_sha256: str
    runtime_profile: str
    produced_by: str


@dataclass(frozen=True)
class Evidence:
    candidate_sha256: str
    artifact_sha256: str
    validation_profile: str
    result: str


@dataclass(frozen=True)
class PromotionRequest:
    candidate_sha256: str
    evidence_sha256: str
    target: str
    config_revision: str
    runtime_profile: str


@dataclass(frozen=True)
class Approval:
    request_sha256: str
    decision: str
    reviewer: str


# Hai đối tượng văn bản riêng biệt, chỉ tồn tại trong RAM.
OBJECTS = {
    "lab-object-A": b"owned synthetic receipt fixture A\n",
    "lab-object-B": b"owned synthetic receipt fixture B\n",
}


def make_fixture(label: str):
    object_id = f"lab-object-{label}"
    candidate = Candidate(
        schema_version=1,
        candidate_id=f"candidate-{label}",
        source_revision=f"synthetic-source-{label}",
        artifact_id=object_id,
        artifact_sha256=digest_bytes(OBJECTS[object_id]),
        runtime_profile="cpython-3.12-lab",
        produced_by="builder-lab",
    )
    evidence = Evidence(
        candidate_sha256=digest_record(candidate),
        artifact_sha256=candidate.artifact_sha256,
        validation_profile="packaged-app-lab-v1",
        result="passed",
    )
    request = PromotionRequest(
        candidate_sha256=digest_record(candidate),
        evidence_sha256=digest_record(evidence),
        target="production-sim",
        config_revision="cfg-008",
        runtime_profile=candidate.runtime_profile,
    )
    approval = Approval(
        request_sha256=digest_record(request),
        decision="approved",
        reviewer="reviewer-lab",
    )
    return candidate, evidence, request, approval


candidate_a, evidence_a, request_a, approval_a = make_fixture("A")
candidate_b, evidence_b, request_b, approval_b = make_fixture("B")
```

`source_revision` ở đây là nhãn nguồn giả định, không giả mạo một Git commit. `make_fixture()` chỉ tạo bản ghi học tập; nó không build và không thực hiện xét duyệt thực tế. Việc tạo cả fixture phê duyệt trong cùng ví dụ là để có dữ liệu đối chiếu, không phải thiết kế quyền hạn cho hệ thống thật.

`frozen=True` giúp tránh việc gán lại các trường khi dùng đối tượng theo cách thông thường, theo [tài liệu dataclasses của Python 3.12](https://docs.python.org/3.12/library/dataclasses.html). Nó không tạo kho lưu trữ bất biến, không xác thực bản ghi và không phải một ranh giới bảo mật. Type hint cũng không tự kiểm tra dữ liệu đầu vào khi chạy. Ví dụ giới hạn đầu vào ở những đối tượng có cấu trúc cố định do chính nó tạo ra.

## 5. Bộ đối chiếu chỉ ra quyết định, không thực hiện chuyển tiếp

Bộ đối chiếu sau trả về mã kết luận. Nó không đọc/ghi hệ thống tệp, không tải đối tượng, không gửi yêu cầu mạng và không gọi công cụ phát hành.

Các chính sách cố định của phòng học là: chỉ hồ sơ kiểm tra `packaged-app-lab-v1` được chấp nhận, đích phải là `production-sim`, cấu hình phải có revision, và chủ thể duyệt giả định là `reviewer-lab`, khác chủ thể tạo. Kiểm tra chuỗi tên này chỉ minh họa chính sách, không chứng minh danh tính.

```python
def evaluate(
    candidate: Candidate,
    artifact_bytes: bytes,
    evidence: Evidence,
    request: PromotionRequest,
    approval: Approval | None,
) -> str:
    if candidate.schema_version != 1:
        return "UNSUPPORTED_SCHEMA"

    # Kiểm tra nội dung được cung cấp trước khi dùng các báo cáo đi kèm.
    if digest_bytes(artifact_bytes) != candidate.artifact_sha256:
        return "ARTIFACT_DIGEST_MISMATCH"

    candidate_digest = digest_record(candidate)
    if (
        evidence.candidate_sha256 != candidate_digest
        or evidence.artifact_sha256 != candidate.artifact_sha256
    ):
        return "EVIDENCE_SUBJECT_MISMATCH"
    if (
        evidence.validation_profile != "packaged-app-lab-v1"
        or evidence.result != "passed"
    ):
        return "EVIDENCE_NOT_ACCEPTED"

    if (
        request.candidate_sha256 != candidate_digest
        or request.evidence_sha256 != digest_record(evidence)
    ):
        return "REQUEST_SUBJECT_MISMATCH"
    if request.target != "production-sim" or not request.config_revision:
        return "REQUEST_SCOPE_NOT_ACCEPTED"
    if request.runtime_profile != candidate.runtime_profile:
        return "RUNTIME_PROFILE_MISMATCH"

    if approval is None:
        return "APPROVAL_MISSING"
    if approval.request_sha256 != digest_record(request):
        return "APPROVAL_SCOPE_MISMATCH"
    if approval.decision != "approved":
        return "NOT_APPROVED"
    if (
        approval.reviewer != "reviewer-lab"
        or approval.reviewer == candidate.produced_by
    ):
        return "REVIEWER_NOT_ACCEPTED"

    return "ELIGIBLE_OFFLINE"


# Một yêu cầu mới, dùng lại ứng viên A nhưng chọn revision cấu hình khác.
request_cfg9 = PromotionRequest(
    candidate_sha256=digest_record(candidate_a),
    evidence_sha256=digest_record(evidence_a),
    target="production-sim",
    config_revision="cfg-009",
    runtime_profile=candidate_a.runtime_profile,
)

cases = [
    (
        "A: chuoi khop",
        OBJECTS[candidate_a.artifact_id], evidence_a, request_a, approval_a,
    ),
    (
        "B: chon nham byte cua doi tuong B",
        OBJECTS[candidate_b.artifact_id], evidence_a, request_a, approval_a,
    ),
    (
        "C: chon nham bang chung B",
        OBJECTS[candidate_a.artifact_id], evidence_b, request_a, approval_a,
    ),
    (
        "D: yeu cau cau hinh moi, phe duyet cu",
        OBJECTS[candidate_a.artifact_id], evidence_a, request_cfg9, approval_a,
    ),
    (
        "E: chua co phe duyet",
        OBJECTS[candidate_a.artifact_id], evidence_a, request_a, None,
    ),
]

for label, data, evidence, request, approval in cases:
    decision = evaluate(candidate_a, data, evidence, request, approval)
    print(f"{label}: {decision}")
```

Kết quả để tự đối chiếu:

```text
A: chuoi khop: ELIGIBLE_OFFLINE
B: chon nham byte cua doi tuong B: ARTIFACT_DIGEST_MISMATCH
C: chon nham bang chung B: EVIDENCE_SUBJECT_MISMATCH
D: yeu cau cau hinh moi, phe duyet cu: APPROVAL_SCOPE_MISMATCH
E: chua co phe duyet: APPROVAL_MISSING
```

### Vì sao từng quyết định hợp lý?

- **A:** cùng nội dung, cùng ứng viên, cùng bằng chứng và đúng yêu cầu đã được fixture phê duyệt. Kết quả chỉ là đủ điều kiện trong mô hình.
- **B:** byte B là một đối tượng học tập hợp lệ khác nhưng không phải byte A. Cùng thư mục học tập hay cùng tên ứng dụng không làm nó trở thành artifact A. Bộ đối chiếu phải dừng trước khi sử dụng bằng chứng đạt của A.
- **C:** nội dung A đúng nhưng bằng chứng thuộc ứng viên B. Một báo cáo đạt không được dùng thay cho báo cáo đúng đối tượng.
- **D:** artifact không đổi nhưng phạm vi yêu cầu đã đổi từ `cfg-008` sang `cfg-009`. Phê duyệt cho yêu cầu cũ không bao phủ yêu cầu mới.
- **E:** kiểm tra đạt và yêu cầu hợp lệ không thay thế phê duyệt còn thiếu.

Các trường hợp trên là lỗi chọn nhầm dữ liệu tổng hợp, không sửa nội dung đối tượng, không thay thế tệp trong kho lưu trữ và không tác động hệ thống nào. Khi bị từ chối, hành động đúng là xác định lại bộ bản ghi hợp lệ hoặc lập yêu cầu mới đúng phạm vi. Không “sửa cho khớp” digest mong đợi và không bỏ qua điều kiện.

### Phân tích thiết kế của sản phẩm mẫu

- **Ràng buộc cả nội dung lẫn hồ sơ ứng viên:** `Evidence` tham chiếu digest ứng viên và artifact, nên một báo cáo đạt không bị coi là dùng chung chỉ vì trùng tên ứng dụng. Ca C minh họa lý do phải đối chiếu chủ thể bằng chứng.
- **Tách kết quả kiểm tra khỏi sự chấp thuận:** `Approval` chỉ tham chiếu yêu cầu cụ thể; không có phê duyệt thì ca E vẫn bị từ chối dù artifact và bằng chứng khớp. Hai vai trò trong fixture chỉ minh họa sự tách biệt, không xác thực người thật.
- **Tách cấu hình khỏi byte artifact:** `config_revision` nằm trong yêu cầu, nên có thể nhận diện cấu hình mà không đóng gói lại ứng viên A. Ca D đổi cấu hình làm phạm vi phê duyệt cũ không còn khớp, vì vậy phải giữ trạng thái từ chối thay vì dùng lại quyết định cũ.

### Giới hạn quan trọng của ví dụ

Bộ đối chiếu không chứng minh ứng dụng thật đã được kiểm thử. Nó chỉ kiểm tra tính nhất quán của fixture. Nó cũng không xác minh chữ ký, nguồn phát hành bằng chứng, thời hạn phê duyệt, trạng thái thu hồi, toàn bộ tập phụ thuộc hay sự tương thích thực tế của runtime. Chuỗi `runtime_profile` bằng nhau chỉ là cùng nhãn, không phải phép đo môi trường.

Một hệ thống thật còn cần cơ chế đáng tin cậy để xác thực nguồn bản ghi và người duyệt, kiểm tra lược đồ đầu vào, quản lý phạm vi ID, và bảo đảm byte cuối cùng được sử dụng vẫn là byte đã đối chiếu. Không dùng nguyên ví dụ này làm bộ cấp quyền cho phát hành thật.

## Lỗi thường gặp và cách sửa

### Tạo lại artifact sau khi phê duyệt

Nếu một bước sau phê duyệt lại tạo gói từ cùng nguồn, đầu ra mới là một ứng viên mới về mặt nhận diện. Nó cần bằng chứng của chính mình. “Nguồn không đổi” không phải chứng minh byte không đổi.

Thiết kế đúng ở mức hợp đồng là chuyển tiếp ID và digest đã chốt. Nếu đối tượng cũ đã hết hạn hoặc không còn truy xuất được, trạng thái là bị chặn do thiếu artifact. Không âm thầm tạo một bản thay thế rồi gán kết quả kiểm tra cũ.

### Kiểm tra một lớp nhưng chuyển tiếp lớp khác

Một kho lưu trữ bên ngoài có thể chứa nhiều tệp, trong đó có wheel. Digest của kho lưu trữ và digest của wheel là hai giá trị cho hai chuỗi byte khác nhau. Khi viết manifest, cần nêu chính xác đang nhận diện lớp nào.

Một ví dụ về tính đặc thù phiên bản: [README chính thức của actions/upload-artifact v4](https://github.com/actions/upload-artifact/blob/v4/README.md) mô tả nội dung được lưu thành archive bất biến; khi xóa và tạo lại thì có ID mới. Tài liệu cũng phân biệt các output `artifact-id` và `artifact-digest`. Đó là tính chất của đối tượng Artifact trên nền tảng ấy, không phải lý do để coi digest của bất kỳ tệp con nào là digest của cả archive. Bài học chỉ dùng thông tin này để phân biệt khái niệm, không cung cấp workflow chạy trên nền tảng.

Dù dùng dịch vụ nào, hãy ghi rõ thuật toán, phạm vi byte được băm và ID đối tượng. Cảnh báo đối chiếu không khớp phải dẫn đến từ chối ở hợp đồng chuyển tiếp, không chỉ trở thành một dòng log dễ bỏ qua.

### Dùng lại kết quả theo tên thay vì theo đối tượng

Báo cáo mang tên `test-results` có thể xuất hiện ở nhiều lần xử lý. Tên giúp phân loại, không đủ chọn bằng chứng. Cần liên kết đến đúng digest ứng viên và nội dung artifact đã được kiểm tra; nếu có nhiều bộ kiểm tra, yêu cầu phải xác định đúng tập bằng chứng bắt buộc.

Dùng tên làm liên kết có thể gắn kết quả đạt của lần này cho đầu ra của lần khác, khiến ứng viên chưa có bằng chứng phù hợp bị coi là đã đạt.

### Đóng gói lại để nhúng cấu hình môi trường

Nếu chỉnh mã hoặc đóng gói lại để chuyển từ môi trường kiểm tra sang môi trường đích, byte đã đổi. Hãy tách cấu hình khỏi artifact theo hợp đồng ứng dụng, dùng revision cấu hình trong yêu cầu phát hành và đánh giá tương thích riêng.

Không đưa bí mật vào manifest học tập, artifact ứng dụng hay báo cáo. Revision cấu hình là định danh của cấu hình, không phải nội dung bí mật. Có trường hợp không nên đưa cả digest của dữ liệu bí mật có không gian giá trị nhỏ vào bản ghi chia sẻ; một tham chiếu phiên bản được quản lý thường phù hợp hơn.

### Dùng cache như kho artifact phát hành

Cache tăng tốc một công đoạn, không tự tạo ra cam kết lưu giữ hay nguồn gốc cho một ứng viên. Một cache miss có thể dẫn đến một đầu ra khác nếu hệ thống tạo lại. Muốn giữ bản đã kiểm tra, cần đối tượng ứng viên được quản lý riêng, có chính sách giữ lại và khả năng truy vết.

### Chỉ kiểm tra ngay lúc phê duyệt

Có khoảng thời gian giữa phê duyệt và lúc sử dụng. Điều kiện cần được đối chiếu lại ở ranh giới sử dụng, với đúng đối tượng đã chọn. Nếu một thành phần sau đó tự chọn lại “bản mới nhất”, chuỗi bảo đảm bị đứt dù lần đối chiếu trước đã đúng.

Cách sửa là giữ nguyên tham chiếu ID/digest đã được duyệt cho bước xét điều kiện cuối; nếu đối chiếu không đạt hoặc thiếu dữ liệu thì trả kết luận từ chối, không chọn một ứng viên khác thay thế.

## 6. Cùng artifact chưa bảo đảm cùng hành vi

Đối với dịch vụ Python kết nối cơ sở dữ liệu, API và tác vụ nền, cùng byte ứng dụng vẫn có thể gặp những điều kiện khác nhau:

- Lược đồ hoặc dữ liệu đã thay đổi và không còn tương thích với phiên bản ứng dụng.
- Cấu hình làm thay đổi nhánh xử lý, tham số worker hoặc cách khởi động WSGI/ASGI.
- Hệ điều hành, Python, thư viện hệ thống hay phụ thuộc khác với hồ sơ đã kiểm tra.
- Dịch vụ phụ thuộc có hợp đồng hoặc khả năng đáp ứng khác.

Do đó, hồ sơ phát hành cần phân biệt **tính đồng nhất artifact**, **phạm vi kiểm tra đã hoàn tất**, **sự chấp thuận cho một yêu cầu**, và **kết quả vận hành**. Bốn việc này không phải cùng một trạng thái.

Trong bài học, `ELIGIBLE_OFFLINE` chỉ nói bộ bản ghi đã khớp chính sách mô phỏng. Không được đổi cách diễn đạt thành “đã triển khai” hay “đã chạy ổn định”. Nếu một hệ thống thật có kiểm tra sau phát hành, kết quả đó là bằng chứng mới gắn với release thực tế, không sửa đè bằng chứng trước đó.

### Quay lui cũng cần cùng nguyên tắc nhận diện

Giữ artifact cũ giúp có lựa chọn quay lui mà không tạo lại gói. Tuy nhiên, quay lui mã không tự đảo ngược dữ liệu, tác dụng đã gửi ra ngoài hay thay đổi lược đồ cơ sở dữ liệu. Cần đánh giá khả năng tương thích trước khi coi ứng viên cũ còn sử dụng được.

Về bản ghi, một yêu cầu quay lui phải chỉ rõ artifact cũ, cấu hình dự định và môi trường đích. Đó là một quyết định mới trong điều kiện hiện tại, không phải thao tác xóa lịch sử phát hành. Bài này không thực hiện thao tác quay lui nào.

## Bài thực hành

Không cần dịch vụ, tài khoản hoặc tệp ứng dụng thật. Các nhãn và đối tượng trong đề đều là dữ liệu tổng hợp của bài học.

Các bài đi từ lần theo định danh, xử lý sai khác hoặc thiếu dữ liệu, đến đánh giá phạm vi và thiết kế manifest. Chỉ viết câu trả lời trên giấy hoặc trong ghi chú riêng; không chạy mã hay tác động hệ thống.

### Đề bài

1. Với ca A, liệt kê chuỗi digest mà người kiểm tra cần theo từ phê duyệt về đến byte đối tượng. Trường nào ràng buộc revision cấu hình?
2. Một ứng viên C có cùng nhãn nguồn với A nhưng artifact có digest khác. Có được gắn bằng chứng A vào C không? Nêu lý do không dựa trên tên phiên bản.
3. Nêu trạng thái đúng khi byte artifact mong đợi không còn được giữ lại. Tại sao tạo lại từ cùng nguồn không tự cho phép dùng kết quả đạt trước đó?
4. Một yêu cầu mới dùng cùng ứng viên A nhưng đích là `staging-sim`. Phê duyệt hiện tại có áp dụng không? Chính sách mẫu có chấp nhận đích mới không? Phân biệt hai câu hỏi này.
5. Gói ứng dụng A không đổi nhưng tập phụ thuộc được chọn lại. Viết một câu mô tả mức bảo đảm còn đúng và một câu mà nhóm không nên khẳng định.
6. Hai báo cáo đều có kết quả `passed`, nhưng một báo cáo chỉ kiểm tra cây mã nguồn, báo cáo còn lại kiểm tra gói cuối cùng. Manifest tối thiểu cần trường gì để người duyệt biết khác biệt?

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. `Approval.request_sha256` trỏ tới yêu cầu; yêu cầu trỏ tới ứng viên và bằng chứng; bằng chứng trỏ tới ứng viên/artifact; ứng viên chứa digest byte. `config_revision` nằm trong yêu cầu nên được bao phủ bởi digest yêu cầu.
2. Không. Ứng viên C có nội dung nhận diện khác; bằng chứng A vẫn nói về A. Cần bằng chứng đúng cho C.
3. Bị chặn vì thiếu đúng artifact. Nếu buộc phải tạo ứng viên mới, ứng viên mới đi qua quy trình kiểm tra và xét duyệt của chính nó; không kế thừa tự động kết quả cũ.
4. Yêu cầu khác có digest khác, do đó cần phê duyệt riêng. Ngoài ra chính sách ví dụ chỉ chấp nhận `production-sim`, nên yêu cầu ấy bị từ chối ngay cả khi có fixture phê duyệt mới. Phê duyệt đúng phạm vi và chính sách cho phép là hai điều kiện độc lập.
5. Còn đúng: “Gói ứng dụng có cùng byte.” Không đủ căn cứ: “Toàn bộ môi trường ứng dụng giống bản đã kiểm tra.” Vì tập phụ thuộc có thể thay đổi độc lập, digest của riêng gói ứng dụng không bao phủ sự thay đổi đó.
6. Đối tượng kiểm tra bằng ID/digest, loại hoặc hồ sơ kiểm tra, phiên bản bộ kiểm tra và ngữ cảnh thực thi. Chỉ trường kết quả không cho biết phạm vi bao phủ.

</details>

## Câu hỏi tự kiểm tra

1. Build-once và reproducible build khác nhau ở điều kiện bảo đảm nào?
2. ID đối tượng và digest nội dung có thay thế cho nhau không? Digest có chứng minh ai là người tạo không?
3. Vì sao `frozen=True` không đủ biến manifest thành một bản ghi đáng tin cậy?
4. Nếu hai bản ghi có cùng `runtime_profile`, đã có thể kết luận môi trường chạy thực tế tương thích chưa?
5. `ELIGIBLE_OFFLINE` khác gì với một kết luận ứng dụng đã vận hành thành công?
6. Vì sao digest của một archive chứa wheel không được coi là digest của wheel nằm bên trong?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Build-once giữ và dùng lại đầu ra đã chốt; reproducible build nói về khả năng tái tạo đầu ra khớp byte từ các điều kiện xác định. Khả năng tái tạo không cho phép tự động thay ứng viên đã duyệt bằng một lần tạo mới.
2. Không. ID chọn đối tượng trong phạm vi lưu trữ, còn digest đối chiếu byte với giá trị mong đợi đáng tin cậy. Digest tự nó không xác thực người tạo, vì không có thông tin chứng minh danh tính hay quyền hạn trong phép so sánh byte.
3. Nó chỉ hạn chế việc gán lại trường theo cách dùng thông thường, không xác thực nguồn bản ghi, quyền người duyệt hay nơi lưu trữ. Do đó một đối tượng không dễ gán lại vẫn có thể chứa dữ liệu không đáng tin.
4. Chưa. Đây chỉ là hai nhãn bằng nhau; cần bằng chứng tương thích cho Python, nền tảng và phụ thuộc liên quan mới đánh giá được môi trường thực tế.
5. Nó chỉ xác nhận các byte và bản ghi tổng hợp đáp ứng chính sách đối chiếu của mô hình. Không có tiến trình ứng dụng thật được khởi động hay kết quả vận hành được đo, nên không được suy ra đã triển khai thành công.
6. Hai digest mô tả hai chuỗi byte ở hai lớp khác nhau. Manifest phải nêu rõ đối tượng và phạm vi byte được băm để không gán bằng chứng của lớp này sang lớp khác.

</details>

## Checklist nghiệm thu

- [ ] Chỉ rõ artifact được nhận diện là wheel ứng dụng hay toàn bộ tập đầu vào thực thi, không đánh đồng hai mức bảo đảm.
- [ ] Ghi ID đối tượng, thuật toán digest và phạm vi byte được băm; không chỉ dùng tên phiên bản hoặc nhãn mới nhất.
- [ ] Bằng chứng chỉ rõ đúng digest ứng viên/artifact, hồ sơ kiểm tra và kết quả bắt buộc.
- [ ] Yêu cầu tham chiếu đúng digest ứng viên và bằng chứng, kèm nhãn đích, revision cấu hình và hồ sơ runtime.
- [ ] Phê duyệt gắn với đúng digest yêu cầu sau khi ứng viên và bằng chứng đã chốt; không dùng quyết định cũ cho yêu cầu đổi phạm vi.
- [ ] Không có bước tạo lại hoặc đóng gói lại artifact để thay cho đầu ra đã kiểm tra trong hợp đồng chuyển tiếp.
- [ ] Các ca chọn nhầm byte, chọn nhầm bằng chứng, đổi cấu hình và thiếu phê duyệt đều có kết luận từ chối cụ thể.
- [ ] Trường hợp thiếu đúng artifact được ghi là bị chặn, không khắc phục bằng cách sửa digest mong đợi hay bỏ qua điều kiện.
- [ ] Phân biệt kiểm tra nhãn runtime với bằng chứng tương thích thực tế; không gọi `ELIGIBLE_OFFLINE` là kết quả vận hành.
- [ ] Toàn bộ dữ liệu thực hành là fixture do người học sở hữu; không có bí mật, endpoint thật, thao tác CI, build, triển khai, xuất bản hoặc thực thi mã.

## Kết luận

Tách build khỏi phát hành chỉ có ý nghĩa khi dữ liệu đi qua ranh giới vẫn nhận diện được. Hợp đồng cốt lõi là: byte đúng với manifest, bằng chứng đúng với ứng viên, yêu cầu đúng với bằng chứng và môi trường đích, phê duyệt đúng với yêu cầu. Mỗi sai khác cần một kết luận từ chối rõ ràng hoặc một yêu cầu mới, không phải một lần build lại ngầm sau phê duyệt.

Đối với ứng dụng Python, hãy nói rõ bảo đảm đang áp dụng cho wheel ứng dụng hay toàn bộ tập đầu vào thực thi. Giữ được đúng bản đã kiểm tra là nền tảng để giải thích, kiểm toán và xử lý sự cố, nhưng không thay thế việc kiểm tra cấu hình, tương thích dữ liệu và kết quả vận hành.

## Tài liệu tham khảo

- [The Twelve-Factor App: Build, release, run](https://12factor.net/build-release-run): Tra cứu ranh giới giữa tạo đầu ra, kết hợp cấu hình thành release và vận hành; dùng để phân biệt artifact với release.
- [Python Packaging: Binary distribution format](https://packaging.python.org/en/latest/specifications/binary-distribution-format/): Tra cấu trúc và ý nghĩa của wheel để xác định chính xác lớp artifact ứng dụng đang được giữ nguyên.
- [Python Packaging: Platform compatibility tags](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/): Tra bộ thẻ Python, ABI và nền tảng khi phân biệt các đích tương thích của ứng viên.
- [Python 3.12: hashlib](https://docs.python.org/3.12/library/hashlib.html): Tra cách băm byte bằng SHA-256 và biểu diễn digest trong mô hình nhận diện nội dung.
- [Python 3.12: json](https://docs.python.org/3.12/library/json.html): Tra các tùy chọn tuần tự hóa bản ghi dùng trong fixture; không suy rộng thành chuẩn canonical JSON liên ngôn ngữ.
- [actions/upload-artifact v4: README chính thức](https://github.com/actions/upload-artifact/blob/v4/README.md): Tra ý nghĩa ID, digest và đối tượng archive bất biến của phiên bản được dẫn, không coi đây là digest mặc định của từng tệp con hay hướng dẫn chạy CI.
