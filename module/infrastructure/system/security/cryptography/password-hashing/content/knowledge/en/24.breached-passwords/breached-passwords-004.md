# Kiểm tra offline mật khẩu bị lộ: tra cứu cục bộ mà không tiết lộ mật khẩu

Khi người dùng đặt mật khẩu mới, một trong những bước kiểm soát quan trọng là kiểm tra xem mật khẩu đó **đã xuất hiện trong tập dữ liệu mật khẩu bị lộ hoặc quá phổ biến** hay chưa. Một mật khẩu bị nhiều đối thủ biết có thể bị thử ngay trong những ứng viên đầu tiên của cuộc tấn công. Ngay cả **Argon2id**, scrypt, bcrypt hay PBKDF2 có salt riêng và work factor cao cũng không thể biến mật khẩu đã lộ thành bí mật mới.

**Kiểm tra offline** trong bài này nghĩa là **ứng dụng kiểm tra mật khẩu trên dữ liệu tham chiếu được lưu và tra cứu trong hạ tầng do mình kiểm soát**, không cần gửi mật khẩu hay giá trị tra cứu của từng yêu cầu ra nhà cung cấp bên ngoài. Đây là một cách triển khai *compromised-password screening*. Nó **không có nghĩa** thử bẻ khóa password hash của người dùng, quét mật khẩu từ CSDL, hay thực hiện tấn công dò đoán ngoại tuyến.

Kiểm tra offline giúp giảm sự phụ thuộc vào mạng bên ngoài, kiểm soát tốt hơn đường đi của dữ liệu và có thể đáp ứng yêu cầu riêng tư nghiêm ngặt. Đổi lại, hệ thống phải chịu trách nhiệm **thu thập nguồn dữ liệu hợp lệ, xác thực bản phát hành, xây dựng chỉ mục, cập nhật snapshot, kiểm soát tài nguyên và xử lý lỗi**. Bài học hướng dẫn cách thiết kế trọn vẹn đường xử lý đó, đồng thời phân biệt **digest dùng để tra cứu danh sách bị lộ** với **password verifier được lưu trong CSDL tài khoản**.

## 1. Mục tiêu và giới hạn của kiểm tra offline

Giả sử một người đang đăng ký tài khoản và nhập mật khẩu `password`. Ứng dụng có thể kiểm tra giá trị này trong một **blocklist cục bộ**; nếu tìm thấy, người dùng phải chọn mật khẩu khác. Nếu không tìm thấy, ứng dụng tiếp tục kiểm tra các điều kiện còn lại, rồi mới tạo password hash bằng thuật toán chuyên dụng.

Điều cần hiểu:

| Câu hỏi | Kiểm tra offline trả lời được gì? | Điều không thể kết luận |
| --- | --- | --- |
| Mật khẩu này có nằm trong snapshot bị lộ không? | **Có/không có kết quả khớp trong phiên bản snapshot hiện tại** | Không có nghĩa mật khẩu chắc chắn chưa từng lộ trên thế giới |
| Ứng dụng có phải gửi mật khẩu tới dịch vụ ngoài lúc đăng ký không? | Có thể **không**, nếu dùng chỉ mục cục bộ thực sự | Không có nghĩa dữ liệu đã hết rủi ro rò rỉ qua log, RAM hoặc bản sao |
| Có thể dùng dữ liệu offline để kiểm tra lại mật khẩu cũ trong CSDL không? | Chỉ khi hệ thống có **mật khẩu ứng viên hợp lệ do người dùng nhập** hoặc một quy trình phù hợp | Không đảo ngược được Argon2id/scrypt/bcrypt/PBKDF2 để lấy mật khẩu gốc |
| Một kết quả khớp có chứng minh chính tài khoản này từng bị xâm nhập không? | Không; chỉ cho thấy mật khẩu nằm trong tập cần từ chối | Không biết vụ rò rỉ, người dùng hay nguồn gốc tài khoản từ kết quả tra cứu chung |
| Một kết quả không khớp có đủ để cấp phiên đăng nhập không? | Không; đây là bước **chọn mật khẩu** | Không thay thế xác minh mật khẩu, MFA, quản lý phiên hoặc rate limiting |

**Chống mật khẩu bị lộ** và **chống mất CSDL hash** là hai lớp bảo vệ bổ sung. Khi hash bị lấy cắp, đối thủ có thể thử đoán ngoại tuyến. Một mật khẩu đã nằm trong danh sách phổ biến sẽ dễ được ưu tiên dù máy chủ dùng KDF có chi phí cao. Kiểm tra cục bộ giúp ngăn những mật khẩu như vậy được thiết lập từ đầu.

## 2. Những điểm nên thực hiện screening

Nên sàng lọc mật khẩu **trước khi chấp nhận một mật khẩu mới**:

1. **Đăng ký tài khoản:** kiểm tra mật khẩu trước khi tạo verifier và hoàn tất đăng ký.
2. **Đổi mật khẩu:** kiểm tra giá trị **mới**; nếu bị từ chối, không ghi đè verifier cũ.
3. **Đặt lại mật khẩu:** kiểm tra giá trị mới sau khi xác nhận quyền khôi phục; token reset không nên bị tiêu thụ chỉ vì mật khẩu mới không đạt chính sách.
4. **Thiết lập mật khẩu sau khi hệ thống phát hiện rủi ro:** dùng cùng tiêu chuẩn, không cho đường khôi phục bỏ qua blocklist.
5. **Đăng nhập hợp lệ của tài khoản cũ, nếu có chính sách riêng:** sau khi password verify thành công, có thể đánh giá mật khẩu người dùng vừa nhập và yêu cầu đổi nếu bị lộ, nhưng phải bảo vệ thông tin này khỏi người chưa xác thực.

Không cần sàng lọc mọi lần **mật khẩu đăng nhập sai** bằng cách tra cứu danh sách bị lộ: đường đăng nhập phải ưu tiên xác minh đúng verifier, hạn chế thử đoán và tránh biến endpoint thành dịch vụ tra cứu mật khẩu công khai. Việc kiểm tra tại đăng nhập cần có mô hình quyền riêng tư, hiệu năng và phản hồi đã được thiết kế.

**Không nên buộc đổi mật khẩu theo lịch vô điều kiện** chỉ để tăng số lần kiểm tra. Cần ưu tiên phát hiện rủi ro thực tế, mật khẩu bị lộ, hành vi đáng ngờ và các sự kiện khôi phục tài khoản.

## 3. Kiến trúc offline điển hình

Một triển khai tốt tách **quá trình cập nhật dữ liệu nền** khỏi **đường yêu cầu đăng ký/đổi mật khẩu**:

```mermaid
flowchart TD
    A[Nguồn dữ liệu được cấp phép và tin cậy] --> B[Job tải snapshot trong hạ tầng kiểm soát]
    B --> C[Kiểm tra nguồn, toàn vẹn, định dạng, kích thước]
    C --> D[Chuẩn hóa digest và xây chỉ mục candidate]
    D --> E[Kiểm thử candidate và ghi phiên bản]
    E --> F[Chuyển active index nguyên tử]
    F --> G[(Snapshot offline đang dùng)]
    H[Người dùng đặt mật khẩu mới] --> I[Chính sách Unicode và đầu vào]
    I --> J[Tính digest tra cứu trong bộ nhớ]
    G --> K[Lookup cục bộ]
    J --> K
    K --> L{Kết quả}
    L -->|Có trong blocklist| M[Từ chối mật khẩu]
    L -->|Không tìm thấy| N[Áp dụng các chính sách khác]
    L -->|Index lỗi / không sẵn sàng| O[Điều kiện lỗi có kiểm soát]
    N --> P[Tạo password verifier Argon2id với salt mới]
    P --> Q[(Lưu verifier trong CSDL tài khoản)]
```

Hai đường có trách nhiệm khác nhau:

- **Đường cập nhật snapshot** có thể kết nối tới nguồn dữ liệu, tải file lớn, xác thực bản phát hành và xây index. Nó không nên chạy trong request đăng ký.
- **Đường kiểm tra mật khẩu** chỉ dùng snapshot đã được duyệt và đang sẵn sàng trong hạ tầng nội bộ; không phát sinh yêu cầu mạng ra nguồn ngoài cho mỗi mật khẩu.

Nếu chỉ dùng một **blocklist rất nhỏ** được đóng gói cùng ứng dụng, có thể bỏ hẳn phần tải snapshot động. Tuy nhiên, phải có kế hoạch cập nhật phiên bản và triển khai lại khi dữ liệu thay đổi.

## 4. Chọn nguồn dữ liệu và cách biểu diễn an toàn

Nguồn dữ liệu có thể cung cấp mật khẩu bị lộ ở dạng **chuỗi gốc** hoặc **digest**. Trong hệ thống production, nên **hạn chế tối đa việc tiếp nhận và lưu trữ mật khẩu bản rõ từ các vụ rò rỉ**. Một bộ dữ liệu digest có thể giúp tra cứu mà không tạo ra một kho chứa hàng triệu mật khẩu ở dạng dễ đọc.

Các tiêu chí trước khi nhập dữ liệu:

| Hạng mục | Câu hỏi cần trả lời |
| --- | --- |
| **Nguồn gốc và quyền sử dụng** | Dữ liệu có được cấp phép/phát hành hợp lệ? Điều khoản cho phép lưu nội bộ và cập nhật không? |
| **Độ tin cậy** | Có hướng dẫn định dạng, phiên bản phát hành, checksum hoặc chữ ký từ kênh đáng tin cậy không? |
| **Phạm vi** | Tập dữ liệu bao phủ loại mật khẩu nào, ngôn ngữ nào và giai đoạn nào? |
| **Cập nhật** | Có phiên bản mới, thông báo thay đổi và chu kỳ refresh phù hợp không? |
| **Độ nhạy cảm** | Dữ liệu có chứa plaintext, email, định danh hoặc thông tin cá nhân không cần thiết không? |
| **Định dạng digest** | SHA-1 hex, SHA-256, hay một scheme khác? Có tần suất xuất hiện hoặc metadata không? |
| **Vận hành** | Kích thước file, RAM/disk index, thời gian tải, cơ chế rollback và cleanup? |

**Không thu thập dữ liệu bị đánh cắp từ nguồn bất hợp pháp hoặc tự xây kho mật khẩu bản rõ của nạn nhân.** Sử dụng dữ liệu công khai/được cấp phép cho mục tiêu phòng vệ và tuân thủ chính sách quyền riêng tư, lưu giữ dữ liệu của tổ chức.

### Digest nhanh trong blocklist vẫn là dữ liệu cần bảo vệ

Một corpus chứa **SHA-1 không salt của các mật khẩu yếu** không phải mật khẩu bản rõ, nhưng đối thủ có thể tính lại digest của nhiều ứng viên phổ biến rất nhanh. Vì thế, **không xem corpus này là “đã mã hóa an toàn”**. Cần giới hạn quyền đọc, bảo vệ bản lưu, kiểm soát xuất dữ liệu và không công khai chỉ mục qua API không cần thiết.

Không trộn dữ liệu tài khoản, email hoặc mật khẩu của người dùng hiện tại vào corpus tra cứu để “làm giàu dữ liệu” nếu chưa có căn cứ và cơ chế bảo vệ riêng.

## 5. Vì sao offline lookup có thể dùng SHA-1 nhưng password storage không được?

Một số tập dữ liệu mật khẩu bị lộ hỗ trợ tra cứu bằng **40 ký tự hex của SHA-1(password bytes)**. Khi đó ứng dụng cần tính SHA-1 của mật khẩu ứng viên để tạo khóa tra cứu cùng định dạng với corpus.

Ví dụ luồng:

```text
Mật khẩu đang đặt
    |
    +--> chuẩn hóa đầu vào theo chính sách của ứng dụng
    |
    +--> encode thành UTF-8 bytes
    |
    +--> SHA-1(bytes) -> 40 ký tự hex -> tra index offline
    |
    +--> MATCH? Từ chối.  NOT_FOUND? Tiếp tục kiểm tra chính sách.
    |
    +--> nếu được chấp nhận:
           Argon2id.hash(password) -> salt mới + work factor + verifier
           lưu verifier vào CSDL, KHÔNG lưu SHA-1 lookup
```

Điểm phân biệt cốt lõi:

| Công việc | Mục đích | Thuật toán hoặc dữ liệu phù hợp |
| --- | --- | --- |
| **Tra cứu trong corpus SHA-1** | Kiểm tra ứng viên có cùng digest với một mục trong danh sách không | SHA-1 **chỉ vì định dạng corpus yêu cầu**, không dùng cho đăng nhập |
| **Lưu mật khẩu đăng nhập** | Chống thử đoán ngoại tuyến nếu database hash bị lộ | Argon2id/scrypt/bcrypt/PBKDF2 với salt riêng và work factor |
| **Xác minh mật khẩu đã lưu** | So sánh mật khẩu ứng viên với verifier của chính tài khoản | Hàm `verify` theo thuật toán, tham số và salt trong bản ghi |
| **Lưu/reset token có entropy cao** | Tra cứu token ngẫu nhiên do máy chủ sinh | Có thể dùng digest nhanh phù hợp khi token thật sự đủ entropy; không đánh đồng với mật khẩu |

SHA-1 có những giới hạn mật mã nổi tiếng, đặc biệt về khả năng chống va chạm; ở đây nó là **chỉ mục tương thích với một tập dữ liệu cụ thể**, không được dùng như tiêu chuẩn an toàn mới cho lưu mật khẩu. Với corpus khác, phải dùng **đúng thuật toán và quy tắc byte của corpus**; không tự chuyển tất cả danh sách sang SHA-1 nếu không có yêu cầu định dạng.

**Không lưu `sha1(password)` trong bảng người dùng**, không gửi digest đó qua network không cần thiết và không ghi nó vào log. Một digest không salt của mật khẩu do con người chọn có thể bị thử đoán rất nhanh.

## 6. Chuẩn hóa Unicode: tra cứu đúng mật khẩu sẽ được lưu

Trong hệ thống hỗ trợ passphrase có dấu tiếng Việt và ký tự Unicode, **cùng một chuỗi nhìn thấy** có thể được biểu diễn bằng những dãy codepoint khác nhau. Kiểm tra offline chỉ hữu ích nếu nó tra cứu **chính giá trị mật khẩu mà hệ thống sẽ dùng để tạo/xác minh password hash**.

Chọn một chính sách đầu vào và dùng nhất quán:

- **UTF-8 nguyên bản:** bảo toàn chuỗi người dùng nhập và encode UTF-8; không tự trim hay chuẩn hóa.
- **NFC rồi UTF-8:** nếu ứng dụng quyết định chuẩn hóa NFC, cả sàng lọc, tạo verifier và verify đăng nhập phải dùng cùng quy tắc theo phiên bản.
- **Giới hạn byte rõ ràng:** kiểm tra kích thước UTF-8, không cắt ngầm để tránh hai mật khẩu khác nhau trở thành một.
- **Không tự ý casefold, lower-case, xóa dấu hoặc sửa khoảng trắng** chỉ để tăng tỷ lệ khớp; đó là thay đổi bí mật và có thể giảm tập giá trị phân biệt.

Với tài khoản legacy, chính sách nhập liệu lúc đăng ký có thể khác chính sách mới. Đừng làm mất khả năng xác minh hash cũ bằng việc áp dụng một phép chuẩn hóa mới cho mọi bản ghi mà không phiên bản hóa.

### Digest không phải lời bảo đảm mật khẩu “đúng”

Một lookup âm tính có thể đến từ corpus **chưa bao phủ** mật khẩu ấy, từ cách chuẩn hóa khác hoặc từ việc snapshot quá cũ. Nó không chứng minh mật khẩu chưa bị lộ. Mặt khác, nếu corpus chỉ có digest, ứng dụng không thể từ kết quả khớp biết tài khoản nào của người dùng bị lộ.

Đừng đặt thông báo “Mật khẩu hoàn toàn an toàn” sau kết quả âm tính; nên xem đây là **một điều kiện chặn** trong nhiều lớp kiểm soát.

## 7. Dữ liệu offline dạng nào thì tìm kiếm hiệu quả?

Với vài chục giá trị trong blocklist, một tập `set` trong bộ nhớ là đủ. Với hàng triệu hoặc hàng trăm triệu digest, thiết kế phải xét RAM, disk, thời gian xây dựng và khả năng cập nhật.

| Cấu trúc chỉ mục | Tra cứu | Bộ nhớ và cập nhật | Khi phù hợp |
| --- | --- | --- | --- |
| **`set` digest trong RAM** | Trung bình gần O(1) | Overhead mỗi phần tử có thể lớn trong Python hoặc runtime tương tự; khi reload có thể cần bộ nhớ gấp đôi tạm thời | Corpus nhỏ/vừa, RAM dư |
| **Danh sách digest đã sắp xếp** | Tìm nhị phân O(log n) | Có thể lưu thành file đọc bằng memory mapping; cần cập nhật theo batch | Corpus lớn, ưu tiên disk và tải read-only |
| **Key-value store cục bộ** | Tra cứu khóa theo index được thiết kế | Quản lý file, compaction, snapshot và backup | Corpus lớn, nhiều replica hoặc cần query theo phiên bản |
| **Bloom filter** | Kiểm tra khả năng tồn tại nhanh và gọn | Có **false positive**, không được mặc định coi là match chính xác | Bộ lọc sơ bộ trước exact lookup |
| **Sharding theo prefix của digest** | Thu hẹp phân vùng cần đọc | Thêm logic mapping và quản lý nhiều shard | Corpus rất lớn hoặc cần nạp theo nhu cầu |

### Ước lượng kích thước, không nhầm với RAM thực

Một digest SHA-1 được biểu diễn bằng **40 ký tự hex**. Nếu lưu dạng text một digest mỗi dòng có ký tự newline 1 byte, thì **một triệu dòng** cần khoảng **41 triệu byte ≈ 39,1 MiB** cho dữ liệu thô, chưa tính tần suất, index, metadata, cấp phát và bộ nhớ runtime.

Một **Python `set` chứa một triệu chuỗi** có thể tốn nhiều RAM hơn đáng kể so với file 39,1 MiB do overhead của object và bảng băm. Đừng lấy kích thước file chia cho RAM container để suy ra có thể nạp toàn bộ.

Nếu dữ liệu dạng `SHA1_HEX:COUNT`, mỗi dòng còn dài hơn. Đối với corpus lớn, nên có benchmark xây index và peak RSS, kiểm tra cả thời điểm chuyển phiên bản khi **old snapshot và new snapshot có thể cùng tồn tại**.

### Bloom filter: nhanh nhưng không phải quyết định cuối cùng

Bloom filter được thiết kế để trả lời **“chắc chắn không có”** hoặc **“có thể có”**. Khi được xây đúng từ tập dữ liệu hoàn chỉnh:

- Nếu trả **không có**, mục đó không thuộc tập đã nạp.
- Nếu trả **có thể có**, kết quả **có thể là false positive**.
- Ứng dụng có thể kiểm tra lại bằng chỉ mục exact trong hạ tầng nội bộ để xác nhận.

Không nên từ chối một mật khẩu chỉ vì Bloom filter trả “có thể có” mà không đánh giá trải nghiệm false positive theo chính sách. Một lỗi xây chỉ mục, cập nhật snapshot thiếu dữ liệu hoặc hỏng file cũng có thể tạo **false negative vận hành**; thuộc tính lý thuyết của Bloom filter không bảo vệ trước pipeline lỗi.

## 8. Python: tạo index kiểm thử từ digest hợp lệ

Ví dụ dưới đây minh họa **chỉ mục trong bộ nhớ dành cho unit test và prototype nhỏ**. Nó chỉ nhận dòng `SHA1_HEX:COUNT`, giới hạn số dòng để tránh dùng quá nhiều RAM, xác minh định dạng và **không giữ mật khẩu bản rõ trong index**.

Các mật khẩu mẫu chỉ dùng để tạo **fixture tổng hợp**; đây không phải một bộ dữ liệu rò rỉ thực sự. Trong production, nạp snapshot hợp pháp thông qua pipeline cập nhật và storage được tối ưu, không dùng một chuỗi Python khổng lồ làm nguồn dữ liệu.

```python
import hashlib
import re
import unicodedata
from dataclasses import dataclass
from enum import Enum
from typing import Iterable


class SnapshotError(Exception):
    """Nguồn dữ liệu offline hỏng hoặc chưa sẵn sàng."""


class ScreeningStatus(str, Enum):
    BREACHED = "breached"
    NOT_FOUND = "not_found"
    UNAVAILABLE = "unavailable"


HEX_LINE = re.compile(r"([0-9A-Fa-f]{40}):([0-9]{1,12})\Z")
MAX_EXAMPLE_ROWS = 10_000
MAX_PASSWORD_BYTES = 1024


@dataclass(frozen=True)
class OfflineSnapshot:
    version: str
    sha1_hexes: frozenset[str]


def parse_snapshot(
    rows: Iterable[str], version: str
) -> OfflineSnapshot:
    if not version or len(version) > 100:
        raise SnapshotError("Invalid snapshot version")

    digests: set[str] = set()
    total_rows = 0
    for raw_line in rows:
        total_rows += 1
        if total_rows > MAX_EXAMPLE_ROWS:
            raise SnapshotError("Example row limit exceeded")

        # Chỉ xử lý chuỗi từ file nhập liệu; KHÔNG sửa password.
        line = raw_line.rstrip("\r\n")
        match = HEX_LINE.fullmatch(line)
        if match is None:
            raise SnapshotError("Malformed snapshot entry")

        digest_hex, count_text = match.groups()
        count = int(count_text)
        if count > 0:
            digests.add(digest_hex.upper())

    if total_rows == 0 or not digests:
        raise SnapshotError("Empty or unusable snapshot")

    return OfflineSnapshot(version, frozenset(digests))


def prepare_password(raw_password: str) -> str:
    if not isinstance(raw_password, str):
        raise TypeError("Expected Unicode password")

    # Ví dụ chọn NFC; phải áp dụng cùng policy khi hash/verify.
    prepared = unicodedata.normalize("NFC", raw_password)
    if len(prepared.encode("utf-8")) > MAX_PASSWORD_BYTES:
        raise ValueError("Password exceeds byte limit")
    return prepared


def sha1_lookup_hex(prepared_password: str) -> str:
    # CHỈ dùng để kiểm tra corpus tương thích, KHÔNG lưu
    # digest này làm password verifier.
    return hashlib.sha1(
        prepared_password.encode("utf-8")
    ).hexdigest().upper()


def check_offline(
    prepared_password: str,
    snapshot: OfflineSnapshot | None,
) -> ScreeningStatus:
    if snapshot is None:
        return ScreeningStatus.UNAVAILABLE
    digest_hex = sha1_lookup_hex(prepared_password)
    if digest_hex in snapshot.sha1_hexes:
        return ScreeningStatus.BREACHED
    return ScreeningStatus.NOT_FOUND


def fixture_line(password: str, occurrence_count: int = 1) -> str:
    # Chỉ dùng trong TEST để tạo digest của dữ liệu giả.
    digest = sha1_lookup_hex(prepare_password(password))
    return f"{digest}:{occurrence_count}"


test_snapshot = parse_snapshot(
    [
        fixture_line("password"),
        fixture_line("qwerty123", 12),
        fixture_line("unused-example", 0),
    ],
    version="synthetic-fixture-v1",
)
assert check_offline(
    prepare_password("password"), test_snapshot
) == ScreeningStatus.BREACHED
assert check_offline(
    prepare_password("Một passphrase thử nghiệm"), test_snapshot
) == ScreeningStatus.NOT_FOUND
assert check_offline(
    prepare_password("Một passphrase thử nghiệm"), None
) == ScreeningStatus.UNAVAILABLE
```

### Điều gì trong ví dụ là quyết định bảo mật?

- **`parse_snapshot()` từ chối dòng hỏng** và snapshot rỗng; không âm thầm coi một file trống là “không có mật khẩu bị lộ”.
- **`COUNT > 0`** nghĩa là digest được đưa vào blocklist. Giá trị count có thể dùng để phân tích bộ dữ liệu, nhưng không cần lưu vào index chỉ để tra cứu membership.
- **`prepare_password()`** và hàm password hashing thật phải dùng cùng quy tắc NFC/UTF-8; không tự lower-case hoặc trim chuỗi mật khẩu.
- **`check_offline()` trả ba trạng thái**. `UNAVAILABLE` không được xử lý như `NOT_FOUND`.
- **`MAX_EXAMPLE_ROWS`** là giới hạn an toàn cho **ví dụ nhỏ**, không phải kích thước tối đa mà một corpus production nên có.
- Khi chạy kiểm thử, không in password, digest, salt hoặc verifier vào log và không dùng dữ liệu khách hàng thật.

Trong production, một parser có thể cần phát hiện dòng trùng, số lượng bất thường, checksum sai, version mismatch, encoding không hợp lệ và giới hạn dung lượng trước khi xây chỉ mục. Tập index được duyệt cần được xuất bản theo snapshot **bất biến** thay vì để request đăng ký đọc một file đang bị ghi dở.

## 9. Python: nối offline screening với Argon2id password hashing

Giả sử dịch vụ đã có một `OfflineSnapshot` hợp lệ, có thể viết luồng xử lý như sau. Đây là **mã minh họa logic chính sách**, chưa bao gồm CSDL, xác minh danh tính, API HTTP hay rate limiting.

```python
from dataclasses import dataclass

from argon2 import PasswordHasher, Type


class PasswordRejected(Exception):
    """Mật khẩu bị từ chối theo chính sách."""


class ScreeningUnavailable(Exception):
    """Không thể xác nhận tình trạng mật khẩu."""


@dataclass(frozen=True)
class NewPasswordVerifier:
    encoded_hash: str
    input_policy: str
    screening_version: str


hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB, chỉ minh họa; phải benchmark
    time_cost=3,
    parallelism=1,
)


def create_verifier(
    raw_password: str,
    snapshot: OfflineSnapshot | None,
) -> NewPasswordVerifier:
    prepared = prepare_password(raw_password)
    result = check_offline(prepared, snapshot)

    if result is ScreeningStatus.UNAVAILABLE:
        # Fail-closed cho chính sách bắt buộc screening.
        raise ScreeningUnavailable("Password screening unavailable")
    if result is ScreeningStatus.BREACHED:
        raise PasswordRejected("Choose a different password")

    # Các quy tắc khác như độ dài tối thiểu và mật khẩu phổ biến
    # vẫn cần chạy theo policy sản phẩm.
    assert snapshot is not None
    encoded = hasher.hash(prepared)

    return NewPasswordVerifier(
        encoded_hash=encoded,
        input_policy="nfc-utf8-v1",
        screening_version=snapshot.version,
    )


record = create_verifier(
    "Ví dụ passphrase do người dùng chọn",
    test_snapshot,
)
assert hasher.verify(
    record.encoded_hash,
    prepare_password("Ví dụ passphrase do người dùng chọn"),
)
assert record.screening_version == "synthetic-fixture-v1"
```

**Phân biệt rõ:** SHA-1 chỉ tạo khóa tra cứu `digest_hex` trong snapshot offline; **cột mật khẩu trong CSDL phải lưu `encoded_hash` Argon2id** chứa salt ngẫu nhiên và tham số chi phí. Không ghi `digest_hex` vào user record để “sau này tiện tra lại” vì nó là digest nhanh, dễ dùng để thử đoán mật khẩu yếu khi CSDL lộ.

Thông tin `screening_version` có thể hữu ích cho audit khi được thiết kế phù hợp, nhưng không phải bằng chứng rằng mật khẩu **chắc chắn an toàn** và không đủ để tái sàng lọc sau này nếu không có mật khẩu gốc. Tránh đưa version và trạng thái screening thành dữ liệu công khai về mật khẩu của tài khoản.

### Lưu ý khi thực thi thực tế

- Kiểm tra **blocklist ngắn** (các mật khẩu quá phổ biến và giá trị theo bối cảnh) có thể chạy trước lookup corpus lớn.
- Nếu một bước kiểm tra thất bại, không ghi verifier mới rồi coi như đã hoàn tất quy trình bắt buộc.
- Với **đổi mật khẩu**, giữ nguyên verifier cũ nếu screening bị từ chối hoặc không sẵn sàng.
- Với **reset**, phải kiểm tra token khôi phục còn hợp lệ và chỉ tiêu thụ token khi thao tác đổi mật khẩu đã commit thành công; đừng coi thành công screening là bằng chứng được quyền reset.
- Với **đăng ký**, CSDL và luồng kích hoạt tài khoản phải đảm bảo không có tài khoản sử dụng mật khẩu chưa được kiểm tra trong lúc các thao tác khác thất bại.
- Trong Python, mật khẩu có thể tồn tại tạm thời trong bộ nhớ runtime; tránh nhân bản, ghi log hoặc lưu vào queue bền lâu. Không tuyên bố một chương trình Python có thể chắc chắn xóa toàn bộ bản sao mật khẩu khỏi RAM.

## 10. Snapshot lifecycle: tải, xác thực, xuất bản và rollback

Một index offline chỉ có ích khi **đầy đủ theo kỳ vọng, đúng định dạng và đủ mới**. Đường cập nhật là một phần của bảo mật, không chỉ tác vụ dữ liệu.

### Quy trình cập nhật đề xuất

1. **Lựa chọn nguồn đã được phê duyệt:** xem xét phạm vi sử dụng, giấy phép, provenance và cơ chế công bố phiên bản mới.
2. **Tải ở job tách biệt:** dùng nguồn mạng được giới hạn, TLS và chính sách outbound. Không tải lại toàn bộ snapshot trong request đăng ký.
3. **Xác thực artifact:** kiểm tra checksum/chữ ký từ nguồn đáng tin theo quy trình nguồn phát hành, kích thước kỳ vọng, encoding, số dòng, cấu trúc digest và metadata phiên bản.
4. **Xây candidate index:** tạo file/chỉ mục mới trong vùng staging, không sửa index hiện đang phục vụ request.
5. **Kiểm thử candidate:** tra một bộ digest fixture tổng hợp, kiểm tra kết quả có/không khớp, dữ liệu không rỗng và giới hạn tài nguyên.
6. **Xuất bản nguyên tử:** chuyển một con trỏ/manifest/symlink hoặc key phiên bản sang index mới **sau khi** đã hoàn tất; request đang chạy có thể dùng snapshot cũ đã nạp.
7. **Theo dõi:** ghi version, thời điểm công bố, lỗi parse, tuổi snapshot, số bản ghi và hiệu năng lookup; không ghi digest hoặc mật khẩu của request.
8. **Rollback có kiểm soát:** nếu index mới hỏng hoặc gây quá tải, quay về **snapshot hợp lệ gần nhất** theo chính sách.
9. **Dọn dữ liệu cũ:** giới hạn thời gian lưu bản phát hành, loại bỏ file tạm/bản raw không còn cần và bảo vệ backup.

### Các bất biến cần giữ

```text
ACTIVE_INDEX phải luôn trỏ tới một snapshot đã được kiểm tra.

Không bao giờ đọc một file đang được import một nửa.

Không bao giờ gọi "không tìm thấy" khi index chưa nạp được.

Chuyển version là nguyên tử hoặc có protocol nhất quán giữa replica.

Không ghi password/digest của người dùng vào index cập nhật.
```

Nếu dịch vụ chạy nhiều pod, phải quyết định **mỗi pod giữ index nào**, cách phân phối artifact, khi nào được chuyển version và cách phát hiện pod còn dùng dữ liệu cũ. Một pod đọc v1 và pod khác đọc v2 có thể chặn cùng mật khẩu khác nhau; trong giai đoạn rollout ngắn phải có cơ chế quan sát, nhưng với chính sách nghiêm ngặt nên quản lý version tập trung và kiểm soát tính nhất quán.

## 11. Benchmark và năng lực vận hành

Kiểm tra offline giảm số network request ra ngoài nhưng không miễn phí. Tải corpus, giữ index trong RAM, đọc disk và tính digest đều có chi phí.

Những số liệu cần đo:

| Chỉ số | Giúp trả lời |
| --- | --- |
| **Lookup p50/p95/p99** | Người dùng phải chờ bao lâu ở bước screening? |
| **Peak RSS và thời gian load index** | Một pod/container có đủ RAM, đặc biệt khi chuyển snapshot không? |
| **Disk footprint và I/O** | Corpus và chỉ mục có phù hợp tầng lưu trữ, khởi động hoặc autoscale không? |
| **Snapshot age/version** | Dữ liệu đang phục vụ có quá cũ so với chính sách không? |
| **Hit rate tổng hợp** | Bao nhiêu mật khẩu mới bị từ chối vì match? |
| **Unavailable/parse error rate** | Có đang bỏ qua kiểm soát vì dữ liệu hỏng hoặc thiếu không? |
| **Throughput dưới tải đăng ký/đổi/reset** | Lookup và Argon2id hash có cạnh tranh CPU/RAM vượt ngân sách không? |

Không log **password, digest SHA-1 đầy đủ, salt, verifier Argon2id hoặc token reset** vào metric để tính hit rate. Chỉ cần đếm kết quả tổng hợp theo khoảng thời gian và version với quyền truy cập phù hợp.

### Tách chi phí screening khỏi chi phí password hashing

Ví dụ giả định một lượt đăng ký:

| Bước | Thời gian minh họa |
| --- | ---: |
| Kiểm tra đầu vào, chuẩn hóa UTF-8 | 1 ms |
| Lookup index offline đã nạp | 2 ms |
| Kiểm tra chính sách bổ sung | 3 ms |
| Argon2id tạo verifier | 145 ms |
| Ghi CSDL và kết thúc | 20 ms |
| **Tổng minh họa** | **171 ms** |

**Các số trên chỉ là giả định**, không phải kết quả đo hay mục tiêu SLO. Trong thực tế, thời gian load snapshot lúc khởi động, cache miss, I/O hoặc lỗi disk có thể làm lookup chậm bất thường. Dùng trace và benchmark hạ tầng thật để xác định phần nào là nút nghẽn.

Không kết luận mọi lỗi chậm của đăng ký do screening: Argon2id có chi phí tính toán có chủ đích. Nếu hệ thống chỉ cho phép một số phép KDF đồng thời để giữ RAM an toàn, queue wait cũng có thể làm p99 tăng; cần đo riêng thời gian lookup, thời gian KDF và chờ slot.

## 12. Chính sách khi dữ liệu offline không sẵn sàng

Ngay cả một index cục bộ cũng có thể thất bại: file bị hỏng, pod chưa tải xong, disk không đọc được, snapshot quá cũ theo chính sách hoặc quá trình triển khai bị lỗi.

Phải phân biệt **ba kết quả**:

| Trạng thái | Ý nghĩa | Hướng xử lý thông thường |
| --- | --- | --- |
| `BREACHED` | Digest khớp bản ghi trong snapshot được chấp nhận | Từ chối mật khẩu, yêu cầu chọn giá trị khác |
| `NOT_FOUND` | Snapshot hợp lệ không có digest đó | Tiếp tục các kiểm soát còn lại; không tuyên bố mật khẩu chắc chắn an toàn |
| `UNAVAILABLE` | Không có kết luận đáng tin vì snapshot/lookup lỗi | Chọn một phương án dự phòng **đã được phê duyệt**; không ngầm đổi thành `NOT_FOUND` |

Với chính sách **bắt buộc sàng lọc**, cách đơn giản và dễ kiểm toán là **không hoàn tất đặt mật khẩu khi dữ liệu không sẵn sàng**, thông báo dịch vụ tạm thời có vấn đề và cho người dùng thử lại.

Nếu doanh nghiệp thiết kế fallback, có thể dùng **snapshot cũ còn trong giới hạn tuổi** hoặc một **blocklist cục bộ tối thiểu** khi được chính sách cho phép. Phải ghi nhận rõ đang dùng dữ liệu nào, độ phủ giảm ra sao và cơ chế kiểm tra bù. Không âm thầm coi kết quả từ snapshot cũ là tương đương nguồn mới.

Thông báo phù hợp:

> Hiện chưa thể kiểm tra mật khẩu. Vui lòng thử lại sau.

Tránh nói “Mật khẩu này không bị lộ” khi index lỗi, hoặc hiển thị digest, đường dẫn file, thư viện và stack trace cho người dùng cuối.

## 13. Quyền riêng tư và bảo vệ dữ liệu trong hạ tầng nội bộ

**Offline** không tự động có nghĩa **không thể rò rỉ**. Dữ liệu vẫn có thể đi qua request body, web server logs, APM, crash dumps, memory snapshots, disk cache hoặc pipeline ETL.

Những quy tắc nên áp dụng:

- **Không ghi mật khẩu mới, mật khẩu đã chuẩn hóa hoặc digest lookup** vào log, analytics, tracing và hàng đợi sự kiện.
- Không tạo một endpoint công khai cho phép thử các mật khẩu ứng viên không giới hạn để kiểm tra index; cần rate limiting và chống abuse.
- Không gửi mật khẩu tới công cụ metrics, dịch vụ bên thứ ba hoặc client-side session replay.
- **Giới hạn quyền đọc corpus** theo nhu cầu thực tế; service xác thực chỉ cần quyền tra cứu index read-only, không cần quyền sửa dữ liệu.
- Chỉ job cập nhật mới có quyền publish snapshot; không để request đăng ký tự ghi vào index.
- Bảo vệ file corpus và bản backup bằng phân quyền, mã hóa lưu trữ khi phù hợp, kiểm soát vòng đời và audit.
- Không lưu **plaintext corpus** nếu một định dạng digest đã được phê duyệt đáp ứng nhu cầu.
- Tránh đưa email, tên người dùng hoặc thông tin nhận dạng vào bảng tra cứu digest không cần thiết.

Một corpus băm bằng SHA-1 có thể chứa các mật khẩu dễ đoán. Nó không được xem là bí mật cấp cao như pepper, nhưng vẫn là **dữ liệu phòng vệ nhạy cảm** cần quản trị để tránh phát tán, lạm dụng hoặc rò rỉ thông tin nguồn.

### Server-side offline lookup hay client-side offline lookup?

Kiểm tra trong trình duyệt hoặc ứng dụng di động mà không gọi mạng có thể giúp giảm độ trễ hoặc hỗ trợ offline UX, nhưng **không thể là lớp thực thi chính sách đáng tin duy nhất**: client có thể bị sửa, bỏ qua kiểm tra hoặc sử dụng snapshot cũ.

Nếu server cần chắc chắn mật khẩu mới đạt điều kiện, server phải thực hiện **kiểm tra có thẩm quyền** trước khi lưu verifier. Client-side có thể đưa cảnh báo sớm, nhưng không thay thế validation của backend.

## 14. Kiểm tra mật khẩu của tài khoản cũ mà không biết bản rõ

Hệ thống đang lưu password verifier Argon2id có salt và work factor. Người quản trị muốn quét toàn bộ CSDL xem ai dùng mật khẩu đã lộ trong snapshot mới.

**Không thể trực tiếp dùng SHA-1 corpus lookup để làm điều đó.** Argon2id verifier không phải SHA-1 của mật khẩu gốc và không giải mã ra mật khẩu. Salt và tham số riêng càng khiến việc so sánh trực tiếp với corpus không hợp lệ.

Những phương án hợp lý:

1. Khi người dùng **đổi hoặc reset** mật khẩu, kiểm tra giá trị mới trước khi lưu.
2. Khi người dùng **đăng nhập thành công**, nếu chính sách cho phép, kiểm tra mật khẩu họ vừa nhập rồi yêu cầu thay mật khẩu nếu bị lộ, nhưng chỉ sau khi đã xác minh đúng và theo luồng chống enumeration.
3. Khi có bằng chứng sự cố cụ thể ảnh hưởng nhóm tài khoản, thực hiện **quy trình ứng phó và đặt lại mật khẩu** phù hợp.
4. Kết hợp MFA, kiểm soát đăng nhập bất thường và bảo vệ CSDL/backup; không coi snapshot là cách duy nhất quản lý rủi ro.

**Rehash mật khẩu đã lộ không biến nó thành mật khẩu mới.** Nếu bí mật đã được nhiều bên biết, tăng work factor có thể tăng chi phí thử đoán nhưng người dùng vẫn nên chọn mật khẩu **khác và riêng cho dịch vụ**.

Không đề nghị lưu tạm mật khẩu bản rõ hoặc tạo kho `sha1(password)` cạnh verifier chỉ để tiện chạy quét nền về sau: điều đó mở thêm bề mặt rò rỉ khiến một phần lợi ích của password hashing bị suy giảm.

## 15. Sai lầm triển khai thường gặp

| Sai lầm | Tác động | Cách làm phù hợp |
| --- | --- | --- |
| “Offline” được hiểu là dùng danh sách đoán password để bẻ hash người dùng | Sai phạm vi bảo vệ và tăng nguy cơ xử lý dữ liệu nhạy cảm | Chỉ sàng lọc mật khẩu ứng viên đang được người dùng thiết lập |
| Tải nguyên corpus từ mạng cho mỗi request | Độ trễ lớn, phụ thuộc bên ngoài và dễ quá tải | Cập nhật snapshot qua job tách biệt, lookup tại chỗ |
| Lưu danh sách mật khẩu lộ ở dạng plaintext không cần thiết | Tạo kho dữ liệu nhạy cảm mới | Dùng corpus digest hợp lệ, giới hạn quyền và vòng đời |
| Dùng `SHA1(password)` làm password verifier sau khi tra lookup | Khi CSDL lộ, đối thủ kiểm tra ứng viên cực nhanh | Chỉ dùng digest để tra cứu, lưu Argon2id/scrypt/bcrypt/PBKDF2 |
| Chỉ lưu `SHA1(password)` để “quét lại sau” | Tạo chỉ mục đoán mật khẩu nhanh gắn với từng tài khoản | Không lưu digest tra cứu cạnh account |
| Corpus bị lỗi nhưng hàm trả `NOT_FOUND` | Bỏ qua chính sách và cho qua mật khẩu có thể đã lộ | Dùng trạng thái `UNAVAILABLE` độc lập |
| Coi không tìm thấy là “chắc chắn an toàn” | Dữ liệu có giới hạn, có thể thiếu hoặc cũ | Nêu rõ phạm vi kết quả và kết hợp chính sách khác |
| Làm `lowercase`/`trim` mật khẩu chỉ để tra cứu | Sai lệch với mật khẩu được hash và xác minh | Dùng chính sách byte và Unicode nhất quán |
| Nạp toàn bộ dữ liệu lớn vào Python `set` mà không đo RAM | OOM khi khởi động hoặc reload | Benchmark RSS, dùng index đĩa/snapshot phù hợp |
| Dùng Bloom filter positive làm match chắc chắn | Từ chối nhầm mật khẩu vì false positive | Xác nhận lại bằng exact lookup hoặc thiết kế chính sách minh bạch |
| Đọc file snapshot khi job ETL đang ghi | Kết quả thiếu, false negative và parser lỗi | Publish index bất biến/atomic theo version |
| Tập dữ liệu không có chữ ký/checksum/validation | Có thể bị sửa, lỗi import hoặc thiếu bản ghi | Xác minh nguồn và artifact theo quy trình phê duyệt |
| Log password/digest vào telemetry | Rò rỉ thêm bí mật vốn đang được kiểm tra | Chỉ log kết quả tổng hợp và snapshot version |
| Dựa hoàn toàn vào kiểm tra client-side | Client có thể bỏ qua hoặc sửa kết quả | Backend thực thi kiểm tra trước khi lưu verifier |
| Chặn password nhưng cho đường reset bỏ qua | Tạo đường đặt mật khẩu yếu hơn | Thống nhất chính sách ở đăng ký/đổi/reset |

## 16. Kiểm thử end-to-end

### Ma trận tình huống

| Ca kiểm thử | Kỳ vọng |
| --- | --- |
| Mật khẩu có digest nằm trong snapshot | `BREACHED`, không tạo verifier mới |
| Mật khẩu không có digest trong snapshot | `NOT_FOUND`, tiếp tục chính sách và KDF |
| Không có snapshot active | `UNAVAILABLE`, không coi là mật khẩu đã đạt |
| Snapshot rỗng, sai cú pháp, sai checksum hoặc thiếu dòng | Không publish, giữ snapshot hợp lệ theo chính sách |
| Snapshot có `COUNT=0` ở một mục padding/giả | Không coi là mục bị lộ nếu schema nguồn có nghĩa đó |
| Unicode dạng dựng sẵn/kết hợp theo policy NFC | Screening và Argon2id dùng cùng byte đã chuẩn hóa |
| Mật khẩu có dấu cách đầu hoặc cuối | Không bị trim nếu policy không quy định |
| Mật khẩu quá lớn | Bị từ chối trước khi cấp phát hoặc hash nặng |
| Đổi mật khẩu mới bị chặn | Verifier cũ không bị ghi đè |
| Reset token hợp lệ nhưng screening unavailable | Không commit đổi mật khẩu theo chính sách bắt buộc |
| Hai tài khoản dùng cùng mật khẩu không bị chặn trong test | Hash Argon2id khác nhau nhờ salt riêng |
| Cập nhật snapshot trong lúc có request | Mỗi request dùng một version hợp lệ, không đọc chỉ mục nửa chừng |
| Index mới có lỗi, rollback | Không để tình trạng index trống nhận mọi mật khẩu |
| Dùng Bloom filter | Positive giả được exact lookup xử lý đúng |
| Tải lớn cùng nhiều lượt tạo hash | p95/p99, RAM/CPU và queue vẫn được giám sát |
| Kiểm tra dữ liệu log/metrics | Không có password, digest SHA-1 hay verifier gắn người dùng |
| Tài khoản legacy có verifier PBKDF2/bcrypt | Không cố suy mật khẩu gốc từ hash để tra offline |

### Kiểm thử hiệu năng có kiểm soát

Benchmark thời gian nạp index, RAM đỉnh, thời gian lookup sau warm-up và throughput khi tải tăng. Sau đó kiểm thử **luồng tạo password verifier Argon2id** để biết chi phí thực tế toàn API. Thử một vài mật khẩu tổng hợp đã có trong fixture và không có trong fixture; không sử dụng plaintext từ dump thật hoặc mật khẩu của khách hàng.

Đối với hệ thống có nhiều replica, diễn tập rollout snapshot phiên bản mới, mất một file shard, rollback, pod khởi động lại và thiếu RAM trong lúc nạp index. Đó là những trường hợp có thể khiến dữ liệu offline **không khả dụng** ngay cả khi đường truyền mạng vẫn bình thường.

## 17. Bài tập tự đánh giá

### Tình huống A — Hiểu sai “offline”

Một nhóm định tải CSDL Argon2id của người dùng, thử hàng triệu ứng viên để tìm những mật khẩu có trong danh sách bị lộ, rồi gọi đó là “offline password screening”.

**Câu hỏi:** Hướng này có phù hợp với chức năng đăng ký mật khẩu không?

**Gợi ý trả lời:** Không. Trong bài này, offline là **tra cứu ứng viên mật khẩu người dùng đang nhập bằng dữ liệu cục bộ**, không phải dò đoán password hash của tài khoản. Hash được thiết kế để không thể đảo ngược; nếu muốn thay mật khẩu có rủi ro, dùng luồng xác thực hợp lệ hoặc đặt lại mật khẩu.

### Tình huống B — Kết quả âm tính được hiểu là an toàn tuyệt đối

Một người chọn mật khẩu yếu nhưng không có trong snapshot v1. Giao diện hiển thị “Mật khẩu chắc chắn chưa từng bị lộ”.

**Câu hỏi:** Thông báo này có chính xác không?

**Gợi ý trả lời:** Không. Kết quả chỉ cho thấy **không tìm thấy trong snapshot v1**. Có thể có nguồn rò rỉ khác hoặc mật khẩu dễ đoán chưa được ghi nhận. Cần kiểm tra chính sách bổ sung và tránh hứa chắc chắn.

### Tình huống C — Index lớn làm hết RAM

Một service đọc 10 triệu dòng digest vào Python `set`; khi cập nhật snapshot, nó nạp bản mới song song với bản cũ và container bị OOM-kill.

**Câu hỏi:** Cần thay đổi điều gì?

**Gợi ý trả lời:** Đo peak RSS ở lúc reload, tính cả overhead và hai bản copy. Cân nhắc index đọc từ disk, memory mapping, key-value store hoặc rollout theo node; xây snapshot ngoài đường request và chuyển version nguyên tử.

### Tình huống D — Dùng SHA-1 nhầm mục đích

Ứng dụng dùng SHA-1 để tra corpus rồi lưu chính digest SHA-1 vào `users.password_hash` vì “đã là hash rồi”.

**Câu hỏi:** Vì sao đây là lỗ hổng?

**Gợi ý trả lời:** SHA-1 là hàm hash nhanh và không có salt/work factor chuyên dụng để bảo vệ mật khẩu yếu khỏi dò đoán ngoại tuyến. Digest tra corpus không được lưu làm verifier; phải tạo Argon2id hoặc password KDF phù hợp với salt mới.

### Tình huống E — Snapshot bị lỗi mà vẫn cho qua

Job cập nhật bị gián đoạn, tập digest mới chỉ có nửa số dòng nhưng ứng dụng vẫn nhận `NOT_FOUND` cho những mật khẩu không nằm trong phần đã tải.

**Câu hỏi:** Làm sao ngăn false negative do vận hành?

**Gợi ý trả lời:** Xây candidate, kiểm tra integrity/format/số bản ghi, chạy fixture test và chỉ publish snapshot hoàn chỉnh. Nếu dữ liệu đang phục vụ không tin cậy, trả `UNAVAILABLE` hoặc dùng bản hợp lệ trước theo policy; không tự nhận nó đã đạt.

### Tình huống F — Bloom filter chặn nhầm

Một mật khẩu mới không nằm trong corpus nhưng Bloom filter trả “có thể tồn tại”. Dịch vụ từ chối ngay mà không có xác nhận.

**Câu hỏi:** Rủi ro là gì?

**Gợi ý trả lời:** Bloom filter có false positive; người dùng có thể bị từ chối không chính xác. Dùng exact lookup để xác nhận hoặc cân nhắc chính sách UX/phòng vệ với sai số được công bố và kiểm thử.

### Tình huống G — Chính sách Unicode không đồng bộ

Frontend dùng NFC để kiểm tra offline nhưng backend lại hash đúng chuỗi Unicode nguyên bản không chuẩn hóa.

**Câu hỏi:** Điều gì có thể xảy ra?

**Gợi ý trả lời:** Kiểm tra và lưu hai dãy byte khác nhau; người dùng có thể không đăng nhập được từ thiết bị khác hoặc bỏ sót biến thể trong corpus. Quy định một input policy, thực thi ở backend và áp dụng nhất quán khi screening/hash/verify.

## 18. Checklist triển khai kiểm tra offline

1. **Định nghĩa phạm vi:** kiểm tra mật khẩu ứng viên trên snapshot cục bộ, không thử bẻ hash của tài khoản.
2. **Nguồn dữ liệu hợp lệ:** nguồn đã phê duyệt, điều khoản sử dụng rõ, có quy trình xác minh integrity và cập nhật.
3. **Tránh giữ plaintext corpus:** ưu tiên digest/index phù hợp, hạn chế quyền đọc và thời hạn lưu.
4. **Định dạng tra cứu nhất quán:** SHA-1 hay thuật toán khác chỉ theo corpus, Unicode/UTF-8 và quy tắc phiên bản.
5. **Bảo vệ secret:** không gửi password/digest lookup ra network không cần thiết, không log vào request tracing hoặc analytics.
6. **Chỉ mục hiệu quả:** chọn cấu trúc theo kích thước và RAM/disk; đo peak RSS, đặc biệt lúc reload.
7. **Snapshot bất biến:** candidate được kiểm tra, active version chuyển nguyên tử, có rollback và lifecycle cho replica.
8. **Ba trạng thái rõ ràng:** `BREACHED`, `NOT_FOUND` và `UNAVAILABLE`; không đánh đồng lỗi nguồn với kết quả sạch.
9. **Bảo vệ đường đặt mật khẩu:** áp dụng screening trong đăng ký/đổi/reset và kiểm tra blocklist phổ biến khác.
10. **Lưu verifier chuẩn:** Argon2id/scrypt/bcrypt/PBKDF2 có salt riêng, cost benchmark và metadata xác minh/rehash; không lưu SHA-1 tra cứu.
11. **Không hứa quá mức:** không tìm thấy trong snapshot chỉ là một bằng chứng giới hạn, không bảo đảm mật khẩu chưa từng bị lộ.
12. **Kiểm soát concurrency:** đo throughput, KDF cost, độ trễ p95/p99, RAM và tránh service bị DoS.
13. **Vận hành và audit:** theo dõi version/age, lỗi import, unavailable, tỷ lệ bị chặn tổng hợp; không ghi mật khẩu cụ thể.
14. **Kiểm thử hỏng dữ liệu:** snapshot rỗng/thiếu, parser lỗi, cache cũ, rollback, nhiều replica, Unicode và Bloom false positive.
15. **Ứng phó với tài khoản cũ:** không đảo ngược hash; screening khi người dùng nhập bí mật hợp lệ hoặc thực hiện reset khi có rủi ro.

**Kiểm tra offline giúp kiểm soát nơi dữ liệu mật khẩu đi qua và làm giảm khả năng người dùng chọn lại một bí mật đã biết là rủi ro cao.** Nhưng nó chỉ đáng tin khi corpus có nguồn hợp lệ, index được kiểm tra và cập nhật nguyên tử, kết quả lỗi không bị coi là âm tính và mật khẩu không bị ghi lại ngoài ý muốn. Quan trọng nhất, **digest tra cứu cục bộ không phải password verifier**: sau khi mật khẩu đạt chính sách, ứng dụng vẫn phải tạo Argon2id hoặc password hash chuyên dụng khác với salt ngẫu nhiên riêng, tham số chi phí phù hợp và các lớp bảo vệ đăng nhập độc lập.
