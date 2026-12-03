# Mặc định mã hóa và bảo vệ dữ liệu

## 1. Vì sao phải bảo vệ dữ liệu ngay từ cấu hình ban đầu?

Trong một hệ thống được thiết kế theo **Security by design**, dữ liệu cần được bảo vệ từ lúc được thu thập, truyền qua các thành phần, xử lý, lưu trữ, sao lưu, chia sẻ cho đến khi xóa. Nếu một API mới khởi tạo cho phép kết nối không mã hóa, một kho lưu trữ mới mặc định công khai hoặc một dịch vụ tự động ghi toàn bộ thông tin khách hàng vào log, việc sửa sau khi triển khai có thể không thu hồi được dữ liệu đã lộ.

**Mặc định mã hóa và bảo vệ dữ liệu** nghĩa là cấu hình ban đầu của hệ thống phải duy trì các điều kiện an toàn phù hợp với độ nhạy và mục đích sử dụng của dữ liệu. Một cấu hình điển hình sẽ:

- **Mã hóa dữ liệu khi truyền** qua các ranh giới tin cậy, xác thực đúng đầu bên kia của kết nối và từ chối các kết nối không đáp ứng chính sách.
- **Mã hóa dữ liệu khi lưu trữ** ở những nơi phù hợp, bao gồm database, object storage, snapshot và bản sao lưu; bảo vệ khóa mã hóa độc lập với nơi lưu dữ liệu.
- **Giới hạn quyền truy cập theo mặc định**: chỉ danh tính được cấp quyền mới đọc, sửa, xuất hoặc xóa được dữ liệu cần thiết.
- **Thu thập và lưu giữ tối thiểu**, không ghi dữ liệu nhạy cảm vào log, URL, thông báo lỗi hoặc tệp tạm khi không cần.
- **Xử lý lỗi theo hướng an toàn**: lỗi lấy khóa, xác minh danh tính hoặc kiểm tra tính toàn vẹn không dẫn đến trả dữ liệu thô hay bỏ qua bước bảo vệ.
- **Kiểm chứng được** bằng cấu hình, thử nghiệm luồng hợp lệ, thử nghiệm truy cập trái quyền, thử nghiệm lỗi và quan sát vận hành.

Mã hóa chỉ là **một lớp phòng vệ**. Dữ liệu được mã hóa trên đĩa nhưng API vẫn cho phép đọc sai tenant thì vẫn bị lộ. TLS bảo vệ kết nối nhưng không ngăn được một ứng dụng bị chiếm quyền trả về nội dung không được phép. Vì vậy, mục tiêu bảo vệ dữ liệu phải kết hợp **confidentiality** (bí mật), **integrity** (toàn vẹn), **availability** (sẵn sàng), truy vết và nguyên tắc đặc quyền tối thiểu.

### 1.1. Phân biệt mục tiêu, cơ chế và bằng chứng

| Mức | Ví dụ cho dữ liệu hồ sơ học viên |
| --- | --- |
| **Mục tiêu bảo mật** | Người không thuộc học viên hoặc nhân sự được ủy quyền không đọc được hồ sơ; thay đổi hồ sơ trái phép phải bị ngăn và có thể truy vết. |
| **Cơ chế bảo vệ** | TLS trên kết nối, phân quyền đối tượng ở API, mã hóa lưu trữ, khóa trong hệ thống quản lý khóa, log truy cập. |
| **Bằng chứng** | Test truy cập chéo tài khoản bị chặn; kiểm tra cấu hình mã hóa; test chứng chỉ sai bị từ chối; thử truy cập bằng service account không có quyền giải mã. |

Không thể kết luận “dữ liệu an toàn” chỉ vì đã bật một công tắc `encryption: true`. Cần kiểm tra dữ liệu cụ thể, vị trí xuất hiện, người có quyền giải mã và các đường truy cập thực tế.

## 2. Đặt ranh giới tin cậy và phân loại dữ liệu trước khi chọn cấu hình

Một chính sách mặc định phù hợp cần bắt đầu bằng **bản đồ luồng dữ liệu**. Ví dụ một nền tảng học tập gồm trình duyệt, API, dịch vụ điểm số, database, object storage lưu bài làm, hệ thống log và nhà cung cấp thông báo:

```mermaid
flowchart LR
    U["Trình duyệt học viên"]
    G["API Gateway"]
    S["Score Service"]
    D[("Score Database")]
    O[("Object Storage")]
    L[("Audit / Monitoring")]
    N["Notification Provider"]
    K["Key Management"]

    U -->|"HTTPS"| G
    G -->|"TLS + xác thực dịch vụ"| S
    S -->|"Kết nối bảo vệ"| D
    S -->|"Truy cập có quyền"| O
    S -->|"Log đã lọc"| L
    S -->|"Dữ liệu tối thiểu"| N
    S -.->|"Quyền sử dụng khóa"| K
```

Các mũi tên mô tả **luồng thông tin và điểm cần xác minh**, không khẳng định thành phần mặc nhiên có quyền truy cập. Mỗi lần đi từ Internet vào dịch vụ, từ dịch vụ tới kho lưu trữ, từ mạng nội bộ ra đối tác hoặc từ production sang hệ thống phân tích là một điểm cần đánh giá ranh giới tin cậy.

Hãy phân loại ít nhất theo **độ nhạy, nhu cầu xử lý và tác động nếu lộ hoặc bị sửa**. Một cách phân loại minh họa:

| Loại dữ liệu | Ví dụ | Mục tiêu mặc định |
| --- | --- | --- |
| **Công khai có chủ đích** | Mô tả khóa học đã được phê duyệt đăng công khai | Đảm bảo tính toàn vẹn và nguồn xuất bản; không làm lộ dữ liệu chưa công bố. |
| **Nội bộ** | Cấu hình nghiệp vụ, tài liệu vận hành không chứa bí mật | Chỉ nhóm/dịch vụ được ủy quyền đọc; mã hóa kết nối và kho lưu theo chính sách. |
| **Cá nhân / nhạy cảm** | Hồ sơ, số điện thoại, điểm, thông tin thanh toán tham chiếu | Giới hạn mục đích và phạm vi truy cập; mã hóa, kiểm soát xuất dữ liệu, giảm lưu giữ. |
| **Bí mật xác thực / khóa** | API key, mật khẩu, khóa ký, token truy cập | Cơ chế quản lý bí mật/khóa riêng, quyền tối thiểu, không ghi log và không đưa vào mã nguồn. |
| **Dữ liệu phục hồi** | Backup, snapshot, bản xuất dữ liệu | Được bảo vệ tương xứng với nguồn; khóa, quyền đọc, thời gian giữ và khả năng khôi phục được kiểm tra. |

Phân loại không chỉ dựa trên tên trường: một tập dữ liệu tổng hợp có thể tiết lộ thông tin cá nhân nếu đủ chi tiết; metadata như email, ID, URL hay thời điểm truy cập cũng có thể nhạy cảm trong một số ngữ cảnh. Tài liệu thiết kế nên ghi rõ **data owner**, môi trường, người nhận, thời gian lưu, đối tượng được chia sẻ và căn cứ cho nhu cầu xử lý.

### 2.1. Theo dõi vòng đời dữ liệu

```mermaid
flowchart LR
    C["Thu thập"] --> T["Truyền"]
    T --> P["Xử lý"]
    P --> S["Lưu trữ"]
    S --> B["Sao lưu / Chia sẻ"]
    B --> E["Hết hạn / Xóa"]
    P --> E
```

Ở từng giai đoạn, đặt câu hỏi: *ai truy cập, dữ liệu ở dạng nào, biện pháp bảo vệ được thực thi ở đâu, điều gì xảy ra khi lỗi?* Ví dụ dữ liệu đã được mã hóa trong database vẫn có thể xuất hiện ở dạng rõ trong bộ nhớ ứng dụng, log truy vấn, bản xuất CSV, crash dump hoặc email.

## 3. Mặc định mã hóa khi truyền dữ liệu

### 3.1. HTTPS/TLS là cấu hình nền tảng, không phải tùy chọn tiện lợi

Các đường có dữ liệu cần bảo vệ nên sử dụng TLS để cung cấp **bí mật và tính toàn vẹn của kênh truyền**, đồng thời xác thực đúng phía máy chủ qua chứng chỉ phù hợp. Mặc định thực tế thường gồm:

1. Dùng **HTTPS** cho trình duyệt đến ứng dụng và các API công khai. Tránh phục vụ dữ liệu nhạy cảm qua HTTP thường; cấu hình chuyển hướng an toàn khi cần.
2. Ưu tiên **TLS 1.3**; nếu còn cần TLS 1.2 cho tương thích thì giới hạn cấu hình vào các thuật toán và bộ mật mã mạnh theo chính sách đã được thẩm định. Không tự phát triển giao thức mã hóa.
3. **Xác thực chứng chỉ, hostname, thời hạn và chuỗi tin cậy**. Không tắt certificate verification chỉ để “kết nối được” trong môi trường vận hành.
4. Cân nhắc **mTLS** giữa các dịch vụ hoặc với đối tác khi cần xác thực cả hai đầu kết nối; đây là lớp bổ sung và không thay thế phân quyền tài nguyên.
5. Tránh truyền access token, khóa bí mật hoặc dữ liệu nhạy cảm trong query string vì URL có thể xuất hiện trong lịch sử, log và công cụ phân tích.
6. Áp chính sách phù hợp cho redirect, cookie và nội dung nhúng; sử dụng **Secure**, **HttpOnly** và chính sách **SameSite** thích hợp cho cookie phiên.

**HSTS** có thể giúp trình duyệt duy trì HTTPS cho tên miền đủ điều kiện sau khi nhận chính sách; phải triển khai cẩn thận vì cấu hình sai ảnh hưởng khả năng truy cập. Với ứng dụng mobile và các client dịch vụ, cần kiểm tra trực tiếp việc xác minh máy chủ thay vì chỉ dựa vào URL có tiền tố `https://`.

### 3.2. Không bỏ qua các kết nối nội bộ

Trong một cụm container, lưu lượng giữa API, worker, hàng đợi, database và hệ thống giám sát vẫn có thể đi qua ranh giới tin cậy. “Cùng VPC” hay “cùng namespace” không có nghĩa kết nối mặc nhiên an toàn.

Các câu hỏi cần trả lời:

- Gateway có chấm dứt TLS ở biên không? Đường tiếp theo từ Gateway đến API được bảo vệ ra sao?
- Dịch vụ có xác thực đúng database/queue/đối tác không, hay bỏ qua kiểm tra certificate?
- Dữ liệu đang chạy qua proxy, service mesh hoặc load balancer nào? Đoạn đường nào được mã hóa, đoạn nào xuất hiện plaintext?
- Nếu chứng chỉ hết hạn, handshake lỗi hoặc peer không hợp lệ, dịch vụ có **từ chối kết nối** và cảnh báo đúng cách không?

**Kiểm thử âm tính quan trọng:** client phải từ chối chứng chỉ giả, sai hostname, hết hạn hoặc không nằm trong chuỗi tin cậy hợp lệ. Lệnh `curl -k` hay tùy chọn `verify=false` chỉ là cơ chế bỏ xác minh để chẩn đoán cục bộ; không được biến thành mặc định sản phẩm.

## 4. Mặc định mã hóa khi lưu trữ

Mã hóa lưu trữ bảo vệ dữ liệu khi ổ đĩa, snapshot, tệp hoặc bản sao bị tiếp cận trái phép trong những tình huống phù hợp với mô hình đe dọa. Mục tiêu cần bao trùm cả **dữ liệu gốc và mọi bản sao**.

| Nơi dữ liệu tồn tại | Mặc định cần xem xét | Giới hạn cần hiểu |
| --- | --- | --- |
| **Ổ đĩa/volume** | Mã hóa volume và snapshot, phân quyền thao tác volume | Ứng dụng hoặc tài khoản có quyền đọc filesystem sau khi mount vẫn có thể đọc dữ liệu rõ. |
| **Cơ sở dữ liệu** | Mã hóa lưu trữ, kết nối TLS, quyền DB tối thiểu, quản lý khóa | Mã hóa ở tầng lưu trữ không chặn SQL injection hoặc API truy vấn trái quyền. |
| **Object storage** | Mã hóa object, private access, chặn public access khi không cần, quyền chi tiết | Object đã giải mã qua API có thể bị chia sẻ hoặc xuất trái phép. |
| **Cache** | Xác thực, giới hạn mạng/quyền, mã hóa kết nối và lưu trữ nếu có dữ liệu nhạy cảm | Dữ liệu rõ có thể nằm trong memory dump, telemetry hoặc bản sao cache. |
| **Bản xuất/CSV/tệp tạm** | Giới hạn nơi ghi, thời hạn, quyền đọc; mã hóa phù hợp | Bản xuất ngoài hệ thống thường mất các điều kiện kiểm soát ở database gốc. |
| **Backup/snapshot** | Mã hóa, giới hạn quyền khôi phục/xóa, quản lý khóa, kiểm thử restore | Có backup được mã hóa nhưng mất khóa thì không thể phục hồi. |
| **Log và tracing** | Giảm dữ liệu nhạy cảm, giới hạn quyền, mã hóa truyền/lưu | Mã hóa không làm cho việc ghi mật khẩu/token vào log trở nên chấp nhận được. |

Các dịch vụ managed có thể hỗ trợ “encryption at rest” theo mặc định, nhưng vẫn phải xác minh chính xác **tài nguyên nào được mã hóa, loại khóa nào đang dùng, bản sao và quá trình khôi phục có được bao phủ không**. Không mặc định suy luận rằng mọi backup, replica hoặc bản xuất đều kế thừa cấu hình nguồn.

### 4.1. Mã hóa cấp lưu trữ khác với mã hóa cấp trường

Giả sử database chứa thông tin liên hệ và mã định danh học viên. **Mã hóa volume** giúp giảm rủi ro lộ dữ liệu khi lấy được snapshot hoặc media ở trạng thái phù hợp; nhưng tài khoản DB có quyền SELECT vẫn truy cập được giá trị sau khi hệ thống giải mã.

Với dữ liệu đặc biệt nhạy cảm, có thể cần **mã hóa cấp ứng dụng/cấp trường** trước khi lưu, sao cho một thành phần lưu trữ không tự có khả năng đọc plaintext. Tuy nhiên cần xác định ai nắm khóa, ứng dụng nào được giải mã, cách tìm kiếm/lọc dữ liệu, xoay vòng khóa và khả năng phục hồi. Mã hóa cấp trường không loại bỏ yêu cầu kiểm tra quyền của API.

Không nên tự viết thuật toán mã hóa hoặc dùng các chế độ không có xác thực tính toàn vẹn. Với dữ liệu phù hợp, các primitive **AEAD** như AES-GCM hoặc ChaCha20-Poly1305 cung cấp mã hóa cùng kiểm tra xác thực; triển khai phải bảo đảm các yêu cầu về nonce, key và dữ liệu gắn kèm theo hướng dẫn thư viện.

## 5. Mặc định quản lý khóa an toàn

**Khóa mã hóa là ranh giới bảo vệ thực tế.** Nếu dữ liệu được mã hóa bằng một khóa đặt ngay trong source code, config công khai hoặc chung quyền đọc với toàn bộ dữ liệu, lớp mã hóa có thể không giúp giảm hậu quả trước các kiểu tấn công mục tiêu.

### 5.1. Nguyên tắc quản lý vòng đời khóa

- **Sinh khóa bằng nguồn ngẫu nhiên mật mã** và kích thước/thuật toán được thư viện hoặc hệ thống quản lý khóa hỗ trợ.
- **Lưu và sử dụng khóa trong KMS/HSM/secret manager phù hợp**, với quyền tối thiểu. Không hardcode khóa vào code, container image, commit, log hoặc tài liệu.
- **Tách quyền quản lý khóa và quyền dữ liệu** khi khả thi: người có quyền đọc bản sao dữ liệu không tự nhiên có quyền giải mã.
- **Giới hạn môi trường và mục đích sử dụng:** khóa production khác khóa development; khóa mã hóa dữ liệu khác khóa ký token khi chính sách thiết kế yêu cầu.
- **Theo dõi việc sử dụng khóa**: danh tính gọi, hành động, phạm vi và lỗi cần được ghi nhận an toàn; log không chứa vật liệu khóa.
- **Thiết kế rotation/revocation và recovery** trước khi đưa dữ liệu thật vào: ghi nhận phiên bản khóa, thời hạn lưu giữ khóa cũ, di trú dữ liệu và phương án khi khóa bị lộ.
- **Bảo vệ backup khóa và thử phục hồi** theo chính sách; khả năng xóa khóa vĩnh viễn có thể khiến dữ liệu không khôi phục được.

Trong mô hình **envelope encryption**, dữ liệu được mã hóa bằng một *data encryption key* (DEK), còn DEK được bọc bởi *key encryption key* (KEK) nằm trong KMS hoặc lớp bảo vệ tương đương. Hệ thống có thể lưu ciphertext, thông tin phiên bản khóa và DEK đã bọc, trong khi quyền mở khóa nằm trong chính sách KMS.

```mermaid
flowchart LR
    P["Dữ liệu rõ trong ứng dụng"] --> E["Mã hóa bằng DEK"]
    E --> C["Ciphertext + metadata"]
    K["KMS / KEK"] --> W["Bọc / mở DEK"]
    W --> E
    W --> R["DEK đã bọc"]
    R --> C
```

Sơ đồ cho thấy **các chức năng**, không phải yêu cầu xuất plaintext của KEK ra khỏi KMS. Ở hệ thống thực tế, cách tạo/sử dụng DEK phụ thuộc API và mô hình tin cậy của dịch vụ quản lý khóa.

### 5.2. Rotation, thu hồi và mất khóa

Có ít nhất ba tình huống khác nhau:

1. **Xoay vòng KEK:** có thể chỉ cần bọc lại DEK trong mô hình phù hợp; không đồng nghĩa ciphertext của toàn bộ dữ liệu đã được mã hóa lại.
2. **Xoay vòng DEK:** phải mã hóa lại các bản ghi liên quan hoặc có lộ trình hỗ trợ đọc phiên bản cũ; cần kiểm thử rollback và khôi phục.
3. **Khóa nghi bị lộ:** cần đánh giá dữ liệu nào đã bị ảnh hưởng, thời gian lộ, các bản sao cũ, quyền truy cập và việc vô hiệu hóa khóa; không chỉ cập nhật một biến cấu hình.

Khi thay khóa, hệ thống nên lưu metadata để xác định đúng khóa giải mã, ví dụ `key_id` hoặc `key_version`, nhưng **không lưu khóa bí mật trong metadata**. Việc xóa phiên bản khóa cũ phải dựa vào bằng chứng rằng không còn dữ liệu hay backup cần dùng khóa đó.

## 6. Mã hóa dữ liệu ở cấp ứng dụng: ví dụ an toàn có giới hạn

Giả sử dịch vụ cần mã hóa một trường riêng trước khi đưa vào database. Pseudocode sau mô tả cách sử dụng **AEAD** và dữ liệu bổ sung để gắn ciphertext với ngữ cảnh. Đây là ví dụ thiết kế, không phải mã triển khai hoàn chỉnh:

```python
# Minh họa bằng Python cryptography; key phải được cấp an toàn,
# có chính sách truy cập và vòng đời rõ ràng.
import os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

def encrypt_field(key: bytes, plaintext: bytes, tenant_id: str) -> dict:
    # Nonce 96 bit phải không bị tái sử dụng với cùng key.
    nonce = os.urandom(12)
    aad = tenant_id.encode("utf-8")
    ciphertext = AESGCM(key).encrypt(nonce, plaintext, aad)

    return {
        "algorithm": "AES-GCM",
        "key_id": "managed-key-version",
        "nonce": nonce,
        "ciphertext": ciphertext,
    }

def decrypt_field(key: bytes, record: dict, tenant_id: str) -> bytes:
    # Sai key, nonce, ciphertext hoặc tenant_id sẽ làm verify thất bại.
    aad = tenant_id.encode("utf-8")
    return AESGCM(key).decrypt(
        record["nonce"],
        record["ciphertext"],
        aad,
    )
```

**Giới hạn và yêu cầu bổ sung:** ví dụ không thể hiện cách cấp khóa từ KMS, cấp phép gọi giải mã, lưu/đọc bytes, phát hành `key_id` thật, xử lý lỗi, bảo vệ memory hay quản lý việc thay đổi tenant. AES-GCM yêu cầu nonce **không trùng trong cùng một khóa**; phương án nonce ngẫu nhiên 96 bit phải được đánh giá theo lưu lượng và giới hạn sử dụng khóa, đặc biệt với số lượng bản ghi lớn. Dữ liệu gắn kèm (AAD) chỉ có ích khi ngữ cảnh giải mã được lấy từ nguồn **đã xác minh**, không lấy nguyên xi từ yêu cầu không đáng tin.

Nếu tính toàn vẹn xác thực thất bại, hệ thống phải báo lỗi có kiểm soát, không cố “sửa ciphertext”, không trả plaintext một phần và không tự chuyển sang chế độ mã hóa yếu hơn. Không dùng `ECB`, không tái sử dụng nonce của `GCM`, không tự thiết kế thuật toán hoặc ghép các primitive mật mã tùy ý.

### 6.1. Khi nào không nên tự triển khai mã hóa cấp trường?

Mã hóa cấp trường có chi phí kỹ thuật: tìm kiếm/lọc/sắp xếp, rotation, migration schema, khả năng debug, latency và việc phục hồi dữ liệu. Nếu mục tiêu chỉ là chống đọc trái phép ở database, trước tiên cần đánh giá **phân quyền và kiểm soát truy cập**. Nếu cần chống cả quản trị viên hoặc tài khoản DB, giải pháp phải đặt khóa ngoài miền tin cậy của DB và phân quyền giải mã độc lập. Quyết định nên dựa trên threat model và mức nhạy cảm, không chỉ mong muốn “mã hóa càng nhiều càng tốt”.

## 7. Những dữ liệu cần biện pháp khác mã hóa thông thường

### 7.1. Mật khẩu không nên được mã hóa để giải mã lại

Khi chỉ cần kiểm tra mật khẩu người dùng, hệ thống không cần lấy lại bản rõ. Thay vì mã hóa có thể đảo ngược, phải dùng **hàm dẫn xuất/hash chuyên dụng cho mật khẩu** được thiết kế chống đoán brute force, ví dụ Argon2id với tham số phù hợp năng lực hệ thống và khuyến nghị hiện hành của thư viện đáng tin cậy.

- Mỗi mật khẩu cần salt ngẫu nhiên riêng; thư viện mật khẩu thường quản lý và lưu salt trong định dạng hash.
- Không dùng một vòng `SHA-256(password)` đơn lẻ để lưu mật khẩu; hash quá nhanh giúp kẻ tấn công thử đoán hàng loạt.
- Không ghi mật khẩu, mã OTP hoặc token khôi phục vào log.
- Xác thực, giới hạn thử đăng nhập và xử lý tài khoản bị chiếm đoạt vẫn cần thiết; password hashing không thay thế các lớp này.

**Token truy cập** là dữ liệu có thể dùng để hành động dưới danh tính khác. Dù được ký số hoặc mang claim, token vẫn phải được truyền, lưu và xử lý an toàn; chữ ký số không tự khiến nội dung token trở nên bí mật. Hạn chế scope, thời hạn, nơi lưu và khả năng dùng lại; không đưa token vào URL hoặc log.

### 7.2. Ẩn danh, che dữ liệu và tokenization

- **Masking** chỉ ẩn một phần khi hiển thị; dữ liệu gốc vẫn cần kiểm soát.
- **Pseudonymization/tokenization** thay định danh bằng giá trị khác, nhưng có thể đảo ngược bằng bảng ánh xạ hoặc kết hợp thông tin phụ; thường vẫn là dữ liệu cần bảo vệ.
- **Anonymization** đòi hỏi đánh giá thực chất khả năng tái định danh trong ngữ cảnh; chỉ xóa tên và email thường không đủ.
- **Data minimization** có thể giảm rủi ro hiệu quả hơn việc lưu mọi dữ liệu rồi cố mã hóa: không thu thập hoặc xóa thông tin không còn cần là cách giảm bề mặt tấn công trực tiếp.

Một hệ thống phân tích nên ưu tiên dữ liệu tổng hợp có độ chi tiết phù hợp thay vì xuất thẳng thông tin nhận dạng cá nhân khi bài toán không đòi hỏi.

## 8. Mặc định bảo vệ log, cache, backup, dữ liệu xuất và đối tác

Dữ liệu thường bị lộ qua **đường phụ trợ** chứ không phải bảng chính. Khi thiết kế mặc định, không được bỏ qua:

### Log, trace, metric và thông báo lỗi

- Log sự kiện phục vụ kiểm toán: ai truy cập, hành động, đối tượng, kết quả và mã tương quan phù hợp.
- Mặc định **không ghi** password, access token, API key, khóa bí mật, dữ liệu thanh toán đầy đủ hoặc payload cá nhân không cần thiết.
- Dùng allowlist trường log, redaction ở ranh giới nhận dữ liệu và kiểm tra cả exception/crash report.
- Giới hạn quyền xem và thời hạn lưu log; lưu ý người có quyền truy cập hệ thống quan sát thường có thể đọc khối lượng dữ liệu lớn.
- Lỗi giải mã hoặc lỗi truy cập dữ liệu cần được ghi nhận đủ để điều tra mà không tiết lộ plaintext hoặc vật liệu khóa.

### Cache và dữ liệu tạm

- Quy định dữ liệu nhạy cảm nào được cache, khóa cache có gắn tenant/user khi cần và thời hạn sống.
- Không cho cache dùng chung trả nhầm dữ liệu giữa người dùng; cân nhắc header cache-control cho nội dung riêng tư.
- Tệp tạm và hàng đợi cũng cần giới hạn danh tính đọc, thời hạn, chỗ lưu và cơ chế dọn dẹp khi sự cố.

### Backup, bản sao và khôi phục

- Mã hóa backup/snapshot và bảo vệ kho chứa; kiểm soát riêng quyền **đọc**, **khôi phục** và **xóa**.
- Xác định rõ lịch giữ và xóa dữ liệu; khi dữ liệu gốc hết hạn, tìm các bản sao phát sinh và quy tắc xử lý theo yêu cầu của hệ thống.
- Kiểm tra **restore thực tế** và khả năng truy cập khóa tại thời điểm phục hồi; không xem backup là an toàn chỉ vì ghi nhận job thành công.
- Đánh giá rủi ro ransomware/sai sót quản trị để lựa chọn cơ chế chống sửa/xóa, bản sao tách biệt và quyền tối thiểu.

### Xuất dữ liệu và chia sẻ cho bên thứ ba

- Bản xuất CSV, file báo cáo, email đính kèm, pre-signed URL phải có quyền, phạm vi, mục đích và thời hạn phù hợp.
- Không tạo URL chia sẻ công khai vô thời hạn làm mặc định. Với URL ký, giới hạn tài nguyên, thao tác và thời gian; nhớ rằng ai có URL hợp lệ có thể sử dụng nó trong phạm vi được cấp.
- Gửi cho đối tác **ít dữ liệu nhất cần thiết**; ghi nhận dữ liệu đi qua ranh giới kiểm soát và trách nhiệm lưu/xóa của bên nhận.
- Theo dõi nơi lưu trữ/pháp lý và chính sách quyền riêng tư nếu dữ liệu cá nhân được xử lý ở nhiều khu vực; các yêu cầu cụ thể phải đối chiếu quy định áp dụng cho tổ chức.

## 9. Thiết kế mặc định cho một dịch vụ: mẫu cấu hình tham chiếu

Giả sử `Assessment Service` xử lý bài làm và điểm số. Dịch vụ nhận yêu cầu từ Internet qua Gateway, ghi database, lưu tệp bài làm và tạo audit log. Dưới đây là **mẫu mô tả ý định bảo mật**, không phải cấu hình có thể chạy trực tiếp trên cloud hay framework cụ thể:

```yaml
service: assessment-service
data_classification: sensitive

transport:
  public_api: https_only
  tls_policy: modern_supported_versions
  verify_peer_identity: true
  internal_dependencies: encrypted_and_authenticated

storage:
  database_encryption_at_rest: enabled
  object_storage_encryption_at_rest: enabled
  object_storage_public_access: denied
  backups_encrypted: true
  backup_restore_access: restricted

keys:
  provider: managed_kms
  access_scope: assessment-service-only
  permissions: [encrypt, decrypt_required_fields]
  embedded_in_source_or_image: false
  rotation_and_recovery_plan: required

access:
  default_decision: deny
  authorize_per_resource_and_tenant: true
  production_export: restricted_and_audited

observability:
  log_sensitive_payloads: false
  log_secret_material: false
  audit_sensitive_actions: true
  retention_policy: defined

data_lifecycle:
  collection: minimum_required
  retention: approved_per_data_class
  secure_deletion_process: defined
```

Điểm quan trọng không nằm ở cú pháp mà ở **những điều kiện hệ thống thực sự bảo đảm khi chưa có người can thiệp**. Ví dụ `backups_encrypted: true` phải được thể hiện bằng chính sách của nơi tạo backup, không thể chỉ là một biến trong ứng dụng; `verify_peer_identity: true` cần được kiểm tra ở client gọi thực tế.

### 9.1. Ánh xạ mục tiêu theo thành phần

| Thành phần | Security objective | Control mặc định | Cách kiểm chứng |
| --- | --- | --- | --- |
| **Browser/Gateway** | Thông tin bài làm không bị lộ trên đường truyền; phiên người dùng không bị dùng nhầm. | HTTPS/TLS, cookie an toàn, xác thực và phân quyền theo endpoint. | Kiểm tra HTTP và chứng chỉ không hợp lệ bị từ chối; người sai quyền không xem được bài làm. |
| **Assessment API** | Không trả hoặc sửa bài làm ngoài quyền của user/tenant. | Default deny, kiểm tra quyền trên đối tượng, chỉ trả trường cần thiết. | Negative test truy cập chéo user/tenant, xuất dữ liệu trái quyền và thay đổi điểm. |
| **Database** | Tệp dữ liệu/snapshot không lộ plaintext khi bị truy cập ngoài đường được phép. | Mã hóa lưu trữ, quyền DB hạn chế, TLS kết nối. | Đánh giá cấu hình, thử tài khoản thiếu quyền, kiểm tra snapshot/restore. |
| **Object Storage** | Tệp bài làm không bị công khai vô tình, người không có quyền không đọc được. | Private access, chặn public, mã hóa và kiểm soát URL cấp quyền. | Kiểm tra anonymous GET và URL hết hạn bị từ chối. |
| **KMS/Secrets** | Chỉ service được ủy quyền giải mã trường dữ liệu cần thiết. | IAM/scope tối thiểu, audit, kế hoạch key rotation. | Thử service account khác yêu cầu giải mã; rà soát log và chính sách. |
| **Audit/Logging** | Truy vết thao tác nhạy cảm mà không lộ thông tin xác thực hoặc dữ liệu bài làm. | Chỉ log trường đã được duyệt, access control và retention. | Gửi input chứa token giả; xác nhận token không xuất hiện trong log. |
| **Backup** | Có thể khôi phục dữ liệu hợp lệ mà bản sao không bị đọc/xóa trái phép. | Mã hóa, quyền tách biệt, chống xóa và diễn tập khôi phục. | Restore trên môi trường cô lập, kiểm tra khóa và quyền. |

### 9.2. Quyết định kiến trúc: mã hóa ở đâu?

Có thể dùng bảng câu hỏi sau khi review:

| Câu hỏi | Nếu trả lời “có” | Quyết định cần xem xét |
| --- | --- | --- |
| Có lưu dữ liệu ngoài thời gian xử lý yêu cầu? | Có nguy cơ lộ qua disk, snapshot, backup. | Mã hóa lưu trữ và quản lý khóa/phân quyền. |
| Dữ liệu đi qua mạng hoặc dịch vụ khác? | Có trust boundary và nguy cơ nghe lén/giả mạo peer. | TLS, xác minh peer, phân quyền phía nhận. |
| Người có quyền vào database có cần bị ngăn đọc một trường? | Mã hóa lưu trữ có thể chưa đủ. | Mã hóa cấp ứng dụng/trường và tách quyền khóa. |
| Có cần truy vấn tìm kiếm trên trường đã mã hóa? | Mã hóa ứng dụng có thể ảnh hưởng chức năng. | Thiết kế chỉ mục, trường dẫn xuất và mô hình rò rỉ; review riêng. |
| Có dữ liệu được đẩy tới log, analytics hoặc đối tác? | Bản sao mới có thể thiếu kiểm soát nguồn. | Thu nhỏ dữ liệu, che/xóa trường nhạy cảm, quyền và retention riêng. |
| Mất khóa hoặc KMS không khả dụng sẽ ảnh hưởng điều gì? | Có rủi ro không khôi phục được hoặc dừng chức năng. | Recovery, HA, key lifecycle và lỗi theo hướng an toàn. |

Một quyết định mã hóa tốt phải trả lời *rủi ro nào giảm được*, *ai vẫn có thể đọc plaintext* và *chi phí vận hành/khôi phục*. Không cần áp một giải pháp mã hóa cấp trường cho tất cả dữ liệu công khai nếu nó không cải thiện mô hình đe dọa.

## 10. Fail securely: điều gì xảy ra khi lớp bảo vệ thất bại?

Lỗi cần được xem như một phần của thiết kế bình thường:

1. **Không bắt được kết nối TLS hợp lệ:** từ chối hoặc dừng thao tác nhạy cảm; không tự chuyển sang HTTP/plaintext để “chạy tiếp”.
2. **Không kiểm chứng được danh tính/quyền:** từ chối truy cập hoặc trả lỗi có kiểm soát; không coi timeout là `allow`.
3. **Không lấy được khóa giải mã:** không trả ciphertext như thể là dữ liệu hợp lệ, không log plaintext/khóa và không dùng một khóa mặc định hardcode. Cần thông báo lỗi và phương án phục hồi.
4. **Ciphertext bị thay đổi hoặc xác thực AEAD thất bại:** không bỏ qua kiểm tra toàn vẹn; ghi nhận sự kiện an toàn và điều tra theo mức độ.
5. **Không ghi được bản sao lưu:** phát cảnh báo, đánh giá RPO/RTO và khả năng phục hồi; không coi job hoàn thành khi mới chỉ ghi một phần chưa xác minh.
6. **Dữ liệu hết hạn hoặc bị yêu cầu xóa:** quy trình phải xét bản sao, cache, retention và ràng buộc nghiệp vụ/pháp lý; không kết luận đã xóa hoàn toàn chỉ từ một câu lệnh SQL.

**Không phải mọi lỗi đều phải làm dừng toàn bộ hệ thống.** Có thể giữ các chức năng công khai không nhạy cảm hoạt động, đưa tính năng cần giải mã về chế độ không khả dụng và thực hiện retry với giới hạn. Điểm bắt buộc là **không chuyển từ bảo vệ sang cho phép hoặc plaintext một cách thầm lặng**.

## 11. Kiểm thử và giám sát các mặc định bảo vệ dữ liệu

Hãy kiểm tra từ lúc tạo hạ tầng, trong pipeline, khi chạy ứng dụng và sau khi có thay đổi. Kết hợp test cấu hình với test hành vi; một thuộc tính YAML “enabled” chưa chứng minh được chính sách hiệu lực ở dịch vụ thực.

| Mục tiêu | Trường hợp kiểm thử | Kết quả đạt |
| --- | --- | --- |
| TLS bắt buộc | Gọi endpoint nhạy cảm bằng kết nối không mã hóa | Không truyền/nhận dữ liệu nhạy cảm qua kênh đó. |
| Xác thực peer | Kết nối tới dịch vụ dùng chứng chỉ sai hostname hoặc không tin cậy | Bắt tay bị từ chối; không tắt xác minh tự động. |
| Private storage | Dùng danh tính ẩn danh hoặc danh tính khác tenant đọc object | Bị từ chối. |
| Mã hóa lưu trữ | Tạo DB, object và snapshot từ template | Tài nguyên mới tuân theo chính sách mã hóa/khóa đã duyệt. |
| Quyền giải mã | Gọi giải mã bằng service account không có quyền | KMS/policy từ chối; có audit phù hợp. |
| Toàn vẹn | Sửa ciphertext hoặc AAD rồi giải mã | Xác thực thất bại và không trả plaintext. |
| Không rò qua log | Gửi input chứa secret giả và tạo lỗi ứng dụng | Log/trace không chứa secret và payload nhạy cảm. |
| Phân quyền dữ liệu | User A yêu cầu dữ liệu của user B | API từ chối, kể cả nếu database có mã hóa. |
| Backup/restore | Khôi phục bản sao vào môi trường kiểm soát | Dữ liệu toàn vẹn, quyền đọc và khóa khôi phục phù hợp. |
| Mất khóa/KMS lỗi | Giả lập dịch vụ quản lý khóa không khả dụng | Thao tác cần giải mã thất bại an toàn, có cảnh báo và xử lý phục hồi. |
| Data retention | Dữ liệu hết thời hạn giữ trong điều kiện thử nghiệm | Quy trình xóa/hạn chế truy cập được thực thi theo phạm vi đã định. |
| Regression | Triển khai lại hạ tầng hoặc tạo tài nguyên mới | Không xuất hiện bucket public, quyền giải mã wildcard, kết nối plaintext bất ngờ. |

**Quan sát vận hành:** nên có tín hiệu về chứng chỉ gần hết hạn, lưu lượng TLS bị từ chối, lần gọi KMS bị từ chối, thay đổi chính sách khóa, tạo bucket/public ACL, xuất dữ liệu bất thường, backup lỗi và tăng đột biến lỗi giải mã. Cảnh báo phải có người sở hữu, ngưỡng phù hợp và quy trình xử lý; không đưa bí mật vào payload cảnh báo.

### 11.1. Tiêu chí hoàn thành cho một security objective

Ví dụ:

> **OBJ-DATA-01 — Bảo vệ bài làm đang truyền và lưu trữ:** mọi luồng truyền bài làm từ client đến API, từ API đến kho dữ liệu và các bản backup phải được bảo vệ theo chính sách mã hóa; chỉ danh tính có quyền được tiếp cận dữ liệu/khóa; không có đường xuất dữ liệu nhạy cảm qua plaintext hoặc public storage trong cấu hình mặc định.

**Acceptance criteria** có thể gồm: test TLS và chứng chỉ; test public access và cross-tenant; bằng chứng cấu hình mã hóa DB/object/backup; test quyền sử dụng khóa; negative test ghi log; restore thử nghiệm. Chủ sở hữu cần xác nhận vị trí lưu ciphertext, vị trí giải mã và mức rủi ro còn lại.

## 12. Bài tập thực hành: bảo vệ bài nộp trên nền tảng học tập

Một nền tảng có ba thành phần: `Submission API` nhận bài nộp, `Object Storage` lưu file, `Grading Worker` chấm bài và `Analytics Service` thống kê. Khi tạo môi trường mới, bucket lưu bài nộp có thể được đặt public, worker dùng chung credential với API, analytics nhận toàn bộ file gốc và log ghi cả token người dùng.

**Yêu cầu:**

1. Chỉ ra ít nhất ba **trust boundary** trong luồng dữ liệu.
2. Xác định mặc định cần áp dụng cho truyền/lưu trữ/khóa/quyền/log/backup.
3. Viết hai security objective có thể kiểm chứng, mỗi objective có test dương tính và âm tính.
4. Mô tả hành vi khi kết nối TLS bị lỗi và khi KMS không khả dụng.
5. Cho biết khi nào `Analytics Service` cần dữ liệu gốc và khi nào có thể thay bằng dữ liệu tổng hợp.

**Gợi ý đáp án:**

| Vấn đề | Thiết kế mặc định | Bằng chứng |
| --- | --- | --- |
| Trình duyệt → Submission API | HTTPS/TLS, kiểm tra phiên, phân quyền theo user và bài thi | Gửi bài hợp lệ thành công; kênh không bảo vệ và user sai quyền bị từ chối. |
| Submission API → Object Storage | Bucket private, mã hóa object, service identity chỉ ghi/đọc đúng prefix/tài nguyên cần thiết | Anonymous GET và service account khác bị từ chối; object mới có bảo vệ theo chính sách. |
| Object Storage → Grading Worker | Danh tính worker riêng, chỉ đọc bài nộp được giao; xác minh tác vụ chấm | Job hợp lệ đọc được; worker không đọc được bài của tenant khác. |
| API/Worker → KMS | Quyền dùng khóa theo dịch vụ và dữ liệu cần xử lý, có audit/rotation | Dịch vụ được cấp quyền sử dụng được; danh tính ngoài phạm vi bị từ chối. |
| Dịch vụ → Log/Analytics | Log metadata đã lọc; analytics nhận số liệu tổng hợp đủ cho nghiệp vụ | Test input chứa token không lộ qua log; analytics không nhận file cá nhân không cần. |
| Backup | Mã hóa, private, tách quyền restore/xóa, kiểm thử phục hồi | Job backup/restore có bằng chứng; danh tính không có quyền không đọc/xóa được. |

Một security objective có thể viết: *“File bài nộp mới tạo phải được lưu ở vùng private có mã hóa, không thể đọc ẩn danh; người dùng và service account chỉ truy cập được file thuộc nhiệm vụ đã được cấp.”* Objective thứ hai: *“Dữ liệu bài nộp và token không được lộ qua lưu lượng không bảo vệ hay log; lỗi chứng chỉ hoặc kiểm tra quyền phải dẫn đến từ chối có kiểm soát.”*

Nếu KMS tạm thời lỗi, chức năng đọc bài nộp cần giải mã có thể báo lỗi tạm thời và được retry an toàn; không dùng plaintext dự phòng. Nếu Analytics chỉ cần thống kê tỷ lệ hoàn thành hoặc điểm trung bình, nên cấp dữ liệu tổng hợp phù hợp, giảm quyền và lượng dữ liệu cá nhân xử lý.

## 13. Checklist trước khi chốt thiết kế và triển khai

- [ ] Tài sản, dữ liệu nhạy cảm, data owner, mục đích sử dụng và thời hạn lưu đã được xác định.
- [ ] Đã vẽ luồng dữ liệu và đánh dấu ranh giới tin cậy, gồm kết nối nội bộ và đối tác.
- [ ] Các kết nối cần bảo vệ dùng TLS, xác thực đúng peer; không có fallback plaintext.
- [ ] Database, object, snapshot, backup và bản xuất có chính sách mã hóa/quyền tương xứng.
- [ ] Cấu hình tài nguyên mới mặc định private và áp dụng **least privilege** theo hành động, phạm vi, tenant.
- [ ] Khóa/secret được tạo, lưu, sử dụng và theo dõi an toàn; có kế hoạch rotation, thu hồi và recovery.
- [ ] Không ghi password, token, khóa bí mật hoặc nội dung cá nhân không cần thiết vào log, trace hay thông báo lỗi.
- [ ] Cache, tệp tạm, bản sao phân tích và dữ liệu gửi đối tác được tính vào vòng đời bảo vệ.
- [ ] Có phương án fail securely khi TLS, phân quyền, giải mã, kiểm tra toàn vẹn hoặc backup thất bại.
- [ ] Có thử nghiệm dương tính/âm tính, kiểm tra hạ tầng từ template, rà soát cấu hình và diễn tập restore.
- [ ] Ngoại lệ cấu hình có người chịu trách nhiệm, lý do, phạm vi, thời hạn và đường thu hồi.
- [ ] Có bằng chứng triển khai và giám sát liên tục để phát hiện drift khỏi baseline an toàn.

**Kết quả mong đợi** là một chuỗi truy vết rõ ràng: *dữ liệu/tài sản → ranh giới tin cậy → rủi ro → mục tiêu bảo vệ → cấu hình mặc định và kiểm soát → phép kiểm thử*. Khi cách lưu, truyền hoặc chia sẻ dữ liệu thay đổi, đội phát triển có đủ thông tin để đánh giá lại quyết định kiến trúc **trước khi triển khai**, giảm bề mặt tấn công và hạn chế hậu quả khi một thành phần bị lỗi hoặc mất quyền kiểm soát.
