# Field-level encryption: Mã hóa ở cấp trường dữ liệu

## 1. Bối cảnh và mục tiêu học tập

Trong hệ thống xử lý dữ liệu cá nhân, một bản ghi khách hàng có thể chứa cả thông tin công khai lẫn thông tin nhạy cảm: mã khách hàng, tên hiển thị, số điện thoại, địa chỉ, số giấy tờ tùy thân hoặc thông tin thanh toán. **Field-level encryption** (mã hóa ở cấp trường) là cách mã hóa có chọn lọc từng trường dữ liệu trước khi lưu, đồng thời chỉ giải mã trường cần thiết cho một nghiệp vụ được phép.

Chủ đề này thuộc chương **Mã hóa và che giấu dữ liệu** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Mã hóa ở cấp trường góp phần bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu: xác định mục đích sử dụng, giảm lượng thông tin thu thập, hạn chế người có thể đọc dữ liệu, kiểm soát chia sẻ, thời hạn lưu giữ và xóa khi hết mục đích. Đây là một biện pháp kỹ thuật trong cách tiếp cận **Privacy by Design**, cần phối hợp với phân quyền, thông báo minh bạch, quản trị vòng đời dữ liệu và đánh giá tác động quyền riêng tư.

Sau bài học, người học có thể:

- Giải thích field-level encryption và phân biệt với mã hóa ổ đĩa, cơ sở dữ liệu, TLS, masking, hashing và tokenization.
- Chọn đúng trường cần mã hóa dựa trên mức độ nhạy cảm, mục đích xử lý và mô hình đe dọa.
- Thiết kế luồng mã hóa/giải mã với **authenticated encryption**, quản lý khóa tập trung và quyền truy cập tối thiểu.
- Nhận diện các giới hạn về tìm kiếm, lập chỉ mục, ghi log, phân tích dữ liệu, sao lưu, luân chuyển khóa và xóa dữ liệu.
- Đưa yêu cầu bảo mật vào thiết kế sản phẩm và đánh giá tác động quyền riêng tư.

## 2. Field-level encryption là gì?

**Field-level encryption** là kỹ thuật mã hóa giá trị của một hoặc một số trường được chọn trước khi ghi vào nơi lưu trữ, rồi chỉ giải mã khi chủ thể xử lý đã vượt qua kiểm tra quyền và có mục đích hợp lệ. Bản ghi có thể chứa trường mã hóa và trường không mã hóa cạnh nhau.

Ví dụ một bảng `customers`:

| Trường | Ví dụ dữ liệu gốc | Cách lưu đề xuất | Lý do |
|---|---|---|---|
| `customer_id` | `cus_2048` | Giữ định danh kỹ thuật, kiểm soát truy cập | Phục vụ quan hệ dữ liệu và định tuyến; bản thân vẫn có thể liên kết đến cá nhân |
| `display_name` | `Khách hàng A` | Cân nhắc mã hóa theo mục đích, độ nhạy cảm | Không mặc định mọi tên hiển thị đều có cùng rủi ro |
| `phone` | `+84901234567` | Mã hóa ở cấp trường | Dữ liệu liên hệ, có thể bị lạm dụng nếu lộ |
| `national_id` | `012345678901` | Mã hóa ở cấp trường, hạn chế đọc nghiêm ngặt | Định danh nhạy cảm, dễ dẫn đến gian lận |
| `email_lookup` | Dấu tra cứu có khóa | Chỉ tạo khi thật sự cần tìm chính xác | Hỗ trợ tra cứu mà không lưu bản rõ để lập chỉ mục |
| `created_at` | Thời điểm tạo | Tùy nhu cầu; không nhất thiết mã hóa | Cần cho thời hạn lưu giữ nhưng vẫn có thể tiết lộ hành vi |

Các giá trị trong bảng chỉ mang tính minh họa; phân loại thực tế phải dựa vào bối cảnh nghiệp vụ và khả năng tái định danh khi kết hợp nhiều trường.

Một giá trị được mã hóa thường đi kèm **metadata**: phiên bản định dạng, thuật toán, mã định danh khóa (`key_id`), nonce/IV và ciphertext kèm thẻ xác thực. Metadata này thường không bí mật nhưng vẫn cần chống sửa đổi trái phép và không được chứa dữ liệu cá nhân ở dạng rõ một cách vô ý.

### 2.1. Khác gì với các lớp bảo vệ khác?

| Biện pháp | Phạm vi bảo vệ chính | Giới hạn cần nhớ |
|---|---|---|
| TLS/HTTPS | Dữ liệu khi truyền giữa các điểm kết nối | Không bảo vệ bản rõ sau khi ứng dụng nhận hoặc trước khi ứng dụng gửi |
| Mã hóa toàn đĩa / TDE | Tệp, ổ đĩa, bản sao vật lý và dữ liệu ở tầng lưu trữ | Truy vấn hợp lệ qua DB thường vẫn thấy dữ liệu rõ; tài khoản DB bị lộ có thể đọc nội dung |
| **Field-level encryption** | Giá trị của trường được chọn, kể cả trong nhiều bản sao dữ liệu lưu trữ | Ứng dụng hoặc dịch vụ có quyền giải mã vẫn có thể tiết lộ dữ liệu |
| Masking / redaction | Cách hiển thị hoặc xuất dữ liệu, như `******4567` | Nếu bản rõ tồn tại ở DB hoặc log thì masking giao diện không bảo vệ được bản gốc |
| Hashing | Tạo dấu vết một chiều, phù hợp xác minh hoặc đối chiếu trong một số bài toán | Không thể khôi phục giá trị; hash không khóa của dữ liệu có ít khả năng có thể bị đoán |
| Tokenization | Thay giá trị nhạy cảm bằng token, ánh xạ qua kho token được kiểm soát | Kho ánh xạ/token service trở thành thành phần trọng yếu cần bảo vệ |

Các lớp này **bổ sung cho nhau**. Mã hóa ở cấp trường không thay thế TLS, phân quyền, kiểm soát xuất dữ liệu hoặc masking khi hiển thị.

## 3. Bắt đầu từ mục đích xử lý và mô hình đe dọa

Không nên mã hóa tất cả các trường chỉ vì hệ thống có dữ liệu cá nhân. Quyết định đúng cần trả lời trước: **vì sao cần dữ liệu, ai được dùng, dùng trong bao lâu và điều gì xảy ra nếu bị lộ?**

### 3.1. Những câu hỏi thiết kế quan trọng

1. **Mục đích:** Có thật sự cần thu thập số giấy tờ hoặc địa chỉ chi tiết không? Nếu chỉ cần xác minh độ tuổi, có thể lưu kết quả xác minh thay vì bản sao giấy tờ không?
2. **Phân loại:** Trường nào là định danh, liên hệ, tài chính, sức khỏe hoặc dữ liệu đặc biệt nhạy cảm trong ngữ cảnh sản phẩm? Trường nào có nguy cơ tái định danh khi kết hợp?
3. **Người dùng dữ liệu:** Dịch vụ nào cần bản rõ? Nhân viên hỗ trợ có cần số điện thoại đầy đủ hay chỉ bốn số cuối? Bộ phận phân tích có thể sử dụng thống kê tổng hợp không?
4. **Đầu ra:** Trường dữ liệu có bị đưa vào log, hàng đợi, bộ nhớ đệm, chỉ mục tìm kiếm, file export, kho phân tích hoặc hệ thống của bên thứ ba không?
5. **Thời hạn:** Khi hết mục đích hoặc có yêu cầu xóa hợp lệ, dữ liệu nằm ở những hệ thống và bản sao nào?

Nguyên tắc **data minimization** vẫn là ưu tiên đầu tiên: dữ liệu không cần thu thập sẽ không phải mã hóa, chia sẻ hay xóa về sau. Mã hóa giúp giảm hậu quả khi dữ liệu cần thiết phải được lưu và xử lý.

### 3.2. Mô hình đe dọa và giới hạn

| Tình huống | Field-level encryption có thể giúp | Biện pháp đi kèm bắt buộc |
|---|---|---|
| Kẻ tấn công đọc bảng dữ liệu qua tài khoản DB bị lộ | Các trường được mã hóa không hiện bản rõ nếu khóa nằm ngoài quyền của DB | Hạn chế quyền DB, tách khóa, giám sát và xử lý sự cố |
| Bản backup hoặc bản sao dữ liệu lưu trữ bị thất thoát | Ciphertext hạn chế tiết lộ trường nhạy cảm | Mã hóa backup, kiểm soát sao chép và thời hạn giữ bản sao |
| Nhân viên có quyền truy vấn DB nhưng không có quyền giải mã | Không đọc được trường mã hóa chỉ bằng truy vấn | Quyền tối thiểu, phân tách nhiệm vụ, kiểm toán |
| Kẻ tấn công chiếm quyền dịch vụ có thể gọi API giải mã | Bảo vệ bị suy giảm hoặc có thể mất hoàn toàn | Xác thực dịch vụ, ủy quyền theo mục đích, giới hạn tốc độ, phát hiện giải mã hàng loạt |
| Ứng dụng ghi bản rõ vào log hoặc gửi tới bên thứ ba | Hầu như không giúp sau khi bản rõ đã rời điểm giải mã | Loại bỏ dữ liệu nhạy cảm khỏi log, masking, kiểm soát egress và chia sẻ |
| Khóa và dữ liệu mã hóa bị lộ đồng thời | Có thể bị giải mã | KMS/HSM, phân tách quyền, quản trị khóa và ứng phó sự cố |

Vì thế, phạm vi bảo vệ của field-level encryption phụ thuộc trực tiếp vào **vị trí giải mã**, **nơi giữ khóa** và **quyền gọi chức năng giải mã**. Nếu ứng dụng vừa giữ dữ liệu, vừa giữ khóa cố định trong mã nguồn hoặc biến cấu hình truy cập rộng, lợi ích bảo vệ trước sự cố xâm nhập ứng dụng bị thu hẹp đáng kể.

## 4. Kiến trúc tham chiếu

```mermaid
flowchart LR
    U[Người dùng / nguồn dữ liệu] --> A[API: xác thực, kiểm tra mục đích, giảm dữ liệu]
    A --> P[Dịch vụ xử lý dữ liệu cá nhân]
    P -->|Yêu cầu khóa theo quyền dịch vụ| K[KMS / HSM]
    K -->|Khóa dữ liệu hoặc thao tác được cấp quyền| P
    P -->|Mã hóa trường trước khi ghi| D[(Cơ sở dữ liệu: ciphertext + metadata)]
    D -->|Đọc giá trị đã mã hóa| P
    P -->|Kiểm tra quyền, giải mã trường cần thiết| O[Đầu ra theo mục đích]
    O --> M[Masking hoặc tối thiểu hóa dữ liệu hiển thị]
    P --> T[Nhật ký kiểm toán không chứa bản rõ]
```

Luồng ghi và luồng đọc không nhất thiết dùng chung quyền. Một dịch vụ nhận dữ liệu có thể được **mã hóa để lưu** nhưng không được **giải mã tùy ý**; một dịch vụ tra cứu có thể chỉ xem giá trị đã che. Với nhiều tenant, phải bảo đảm quyền và ngữ cảnh mã hóa gắn đúng tenant để giảm nguy cơ truy cập chéo.

### 4.1. Luồng ghi dữ liệu

1. Xác minh căn cứ xử lý và mục đích đã thông báo; chỉ thu thập các trường thật sự cần thiết.
2. Xác thực, kiểm tra đầu vào và xác định trường cần mã hóa theo chính sách phân loại.
3. Lấy khả năng mã hóa hoặc khóa dữ liệu phù hợp từ hệ thống quản lý khóa; không lấy khóa từ chính bảng dữ liệu cần bảo vệ.
4. Mã hóa giá trị bằng thuật toán có xác thực, tạo nonce mới theo yêu cầu của thuật toán và gắn ngữ cảnh bản ghi.
5. Ghi ciphertext, metadata và thời điểm/hạn lưu giữ; tránh ghi bản rõ vào exception, log, tracing, queue hoặc cache.

### 4.2. Luồng đọc dữ liệu

1. Xác thực người gọi và kiểm tra **quyền với từng trường**, mục đích sử dụng, tenant và đối tượng dữ liệu.
2. Đọc ciphertext; chỉ dịch vụ được cấp quyền mới có thể yêu cầu giải mã.
3. Xác minh tính toàn vẹn khi giải mã. Nếu kiểm tra xác thực thất bại, từ chối trả dữ liệu và ghi sự kiện an toàn; không thử tự sửa ciphertext.
4. Trả về lượng thông tin tối thiểu: ví dụ nhân viên hỗ trợ chỉ thấy `*******4567` trong khi một quy trình gửi SMS được phép dùng số đầy đủ trong thời gian ngắn.
5. Ghi nhật ký kiểm toán gồm ai/dịch vụ nào, trường nào, mục đích, thời gian, kết quả cho phép/từ chối; **không ghi bản rõ hay khóa**.

## 5. Chọn thuật toán và sử dụng khóa đúng cách

### 5.1. Authenticated encryption (AEAD)

Đối với trường cần khôi phục bản rõ, lựa chọn phổ biến là **AES-GCM** hoặc một thuật toán AEAD được thư viện bảo mật đáng tin cậy hỗ trợ. AEAD cung cấp hai tính chất: giữ bí mật nội dung và phát hiện dữ liệu bị sửa đổi hoặc bị gắn sai ngữ cảnh.

Đầu vào của một lần mã hóa thường có:

- **Plaintext:** giá trị gốc, chẳng hạn số điện thoại đã chuẩn hóa.
- **Data Encryption Key (DEK):** khóa mã hóa dữ liệu có quyền truy cập giới hạn.
- **Nonce/IV:** giá trị phải thỏa điều kiện không tái sử dụng với cùng khóa trong AES-GCM; thường dùng nonce 96 bit được tạo bằng bộ sinh số ngẫu nhiên an toàn, kèm cơ chế quản trị giới hạn số lần mã hóa.
- **Additional Authenticated Data (AAD):** dữ liệu ngữ cảnh được xác thực nhưng không mã hóa, ví dụ `tenant_id`, `record_id`, tên trường, phiên bản schema và `key_id`.

Kết quả là **ciphertext và authentication tag**; nhiều thư viện ghép tag vào cuối ciphertext. Khi giải mã, AAD phải khớp chính xác giá trị đã dùng khi mã hóa. Không tự xây thuật toán mã hóa, không dùng ECB, không tái sử dụng nonce AES-GCM với cùng khóa, và không chọn mã hóa xác định chỉ để tiện tìm kiếm khi chưa đánh giá rò rỉ mẫu dữ liệu.

Ví dụ cùng một số điện thoại được mã hóa hai lần với nonce khác nhau sẽ tạo ciphertext khác nhau. Điều này là hành vi mong muốn vì tránh để người đọc DB nhận ra hai giá trị giống nhau qua ciphertext. Nếu cần tìm kiếm chính xác, có thể thêm chỉ mục riêng có khóa như mô tả ở phần 7.

### 5.2. Quản lý khóa và envelope encryption

Thiết kế thường dùng **envelope encryption**:

1. DEK mã hóa dữ liệu trường ở tầng ứng dụng hoặc dịch vụ mã hóa chuyên trách.
2. **Key Encryption Key (KEK)** được quản lý bởi KMS/HSM dùng để bọc (wrap) DEK; chỉ DEK đã bọc được lưu cùng metadata nếu kiến trúc cần lưu nó.
3. Dịch vụ được phân quyền mới có thể giải bọc DEK hoặc yêu cầu KMS thực hiện thao tác mã hóa/giải mã phù hợp.

Cần phân biệt **xoay KEK** (có thể chỉ cần bọc lại DEK) với **thay DEK** (thường cần giải mã rồi mã hóa lại dữ liệu). Chính sách khóa phải xác định chủ sở hữu, phạm vi theo môi trường/tenant/nhóm dữ liệu, quyền sử dụng, kiểm toán, luân chuyển, thu hồi và phương án phục hồi hợp lệ. Không dùng cùng một khóa cho mọi mục đích như mã hóa trường, HMAC chỉ mục và ký token.

Nếu hệ thống có nhiều dịch vụ, tránh phát DEK lâu dài tới mọi dịch vụ. Ưu tiên quyền tách biệt cho thao tác mã hóa và giải mã, phiên sử dụng ngắn, hạn chế bộ nhớ chứa bản rõ và cơ chế giám sát lượng dữ liệu được giải mã.

## 6. Ví dụ triển khai: mã hóa số điện thoại khách hàng

Giả sử dịch vụ lưu số điện thoại để gửi thông báo giao dịch. Bộ phận chăm sóc khách hàng chỉ xem bốn chữ số cuối, dịch vụ gửi tin nhắn có quyền truy cập số đầy đủ khi phát sinh thông báo hợp lệ, còn bộ phận phân tích không được truy cập bản rõ.

Một bản ghi lưu trữ có thể có dạng sau (các giá trị base64 là **ký hiệu minh họa**, không phải ciphertext hoạt động):

```json
{
  "customer_id": "cus_2048",
  "tenant_id": "tenant_07",
  "phone_encrypted": {
    "v": 1,
    "alg": "AES-256-GCM",
    "kid": "kms-key-ref-03",
    "nonce_b64": "<base64 nonce>",
    "ciphertext_and_tag_b64": "<base64 ciphertext + tag>"
  },
  "phone_last4": "4567",
  "retention_until": "<thời điểm theo chính sách>"
}
```

`phone_last4` vẫn là dữ liệu dẫn xuất có thể giúp nhận dạng trong một số bối cảnh; chỉ lưu nếu cần hiển thị và có chính sách truy cập phù hợp. Có thể tạo bốn số cuối sau khi giải mã trong bộ nhớ thay vì lưu lâu dài.

### 6.1. Mã Python minh họa thao tác AEAD

Đoạn sau dùng thư viện `cryptography` cho thao tác mã hóa và giải mã **một giá trị**. Nó giả định khóa AES 256 bit đã được hệ thống quản lý khóa cấp theo quyền; **không** mô phỏng cấp quyền KMS, lưu khóa hay truy vấn DB. Trong sản phẩm thật phải thiết kế các phần đó cùng kiểm thử an toàn và vận hành.

```python
import base64
import json
import secrets

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def make_aad(tenant_id: str, record_id: str, field: str,
             key_id: str) -> bytes:
    # Các thành phần ngữ cảnh phải ổn định từ lúc ghi đến lúc đọc.
    context = {
        "field": field,
        "key_id": key_id,
        "record_id": record_id,
        "schema_version": 1,
        "tenant_id": tenant_id,
    }
    return json.dumps(
        context, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def encrypt_field(value: str, *, key: bytes, key_id: str,
                  tenant_id: str, record_id: str, field: str) -> dict:
    if len(key) != 32:
        raise ValueError("AES-256 yêu cầu khóa 32 byte")
    nonce = secrets.token_bytes(12)  # 96 bit; không tái sử dụng với cùng khóa
    aad = make_aad(tenant_id, record_id, field, key_id)
    ciphertext_with_tag = AESGCM(key).encrypt(
        nonce, value.encode("utf-8"), aad
    )
    return {
        "v": 1,
        "alg": "AES-256-GCM",
        "kid": key_id,
        "nonce_b64": b64(nonce),
        "ciphertext_and_tag_b64": b64(ciphertext_with_tag),
    }


def decrypt_field(payload: dict, *, key: bytes, tenant_id: str,
                  record_id: str, field: str) -> str:
    # Quyền giải mã phải được kiểm tra TRƯỚC khi gọi hàm này.
    if payload["v"] != 1 or payload["alg"] != "AES-256-GCM":
        raise ValueError("Phiên bản hoặc thuật toán không được hỗ trợ")
    if len(key) != 32:
        raise ValueError("AES-256 yêu cầu khóa 32 byte")
    nonce = base64.b64decode(payload["nonce_b64"], validate=True)
    ciphertext_with_tag = base64.b64decode(
        payload["ciphertext_and_tag_b64"], validate=True
    )
    aad = make_aad(tenant_id, record_id, field, payload["kid"])
    plaintext = AESGCM(key).decrypt(nonce, ciphertext_with_tag, aad)
    return plaintext.decode("utf-8")
```

Trong code sản phẩm, hệ thống quản lý khóa phải chọn đúng DEK theo `kid` và xác thực danh tính/quyền dịch vụ trước khi cung cấp quyền giải mã. Phải từ chối `kid` hoặc thuật toán không nằm trong danh sách cho phép, giới hạn kích thước payload, xử lý ngoại lệ xác thực mà không ghi bản rõ, và bảo đảm nonce không trùng với cùng DEK ở quy mô vận hành. Ví dụ không lưu bản rõ hoặc khóa trong một biến toàn cục dùng lâu dài.

**Vì sao cần AAD?** Nếu kẻ tấn công sao chép ciphertext của `tenant_07/cus_2048/phone` sang một bản ghi, tenant hoặc trường khác, việc giải mã với AAD của đích sẽ thất bại. Đây là cách ràng buộc dữ liệu với ngữ cảnh, giảm nguy cơ tráo ciphertext giữa bản ghi. Đồng thời, nếu đổi `record_id`, chuyển tenant hoặc đổi tên trường, cần có quy trình di chuyển/giải mã rồi mã hóa lại; không tự sửa metadata khiến AAD mất khớp.

### 6.2. Kiểm soát truy cập trong nghiệp vụ

Một chính sách tham chiếu:

| Vai trò / dịch vụ | `phone` đầy đủ | Giá trị đã che | Quy tắc đi kèm |
|---|---|---|---|
| Dịch vụ gửi SMS | Chỉ trong lượt gửi hợp lệ | Có thể | Xác thực lệnh gửi, giới hạn mục đích và tần suất |
| Nhân viên hỗ trợ | Mặc định không | Có, nếu công việc yêu cầu | Phân quyền theo khách hàng được giao, nhật ký kiểm toán |
| Hệ thống phân tích | Không | Tốt nhất dùng số liệu tổng hợp | Chỉ cấp các thuộc tính đã giảm định danh cần thiết |
| Tài khoản quản trị DB | Không có quyền khóa | Không mặc định | Không được giải mã bằng câu lệnh SQL đơn thuần |
| Dịch vụ xuất dữ liệu của chủ thể | Theo căn cứ và quy trình hợp lệ | Tùy yêu cầu | Xác minh người yêu cầu, giới hạn nội dung và thời hạn đường dẫn tải |

Đặc biệt, một kiểm tra RBAC đơn thuần như `role == "support"` là chưa đủ nếu quyền phụ thuộc vào **tenant, hồ sơ đang xử lý, mục đích sử dụng và ngữ cảnh yêu cầu**. Có thể dùng chính sách dựa trên thuộc tính (ABAC) kết hợp kiểm soát mục đích; quyền giải mã không được suy ra chỉ vì người gọi có quyền đọc bản ghi.

## 7. Tìm kiếm và lập chỉ mục trên trường mã hóa

Mã hóa có nonce ngẫu nhiên khiến việc tìm `WHERE phone_encrypted = ...`, sắp xếp hay tìm kiếm theo đoạn văn bản **không hoạt động như với bản rõ**. Không được giải quyết vấn đề bằng cách lưu thêm trường `phone_plaintext` hoặc log bản rõ.

Một số lựa chọn và đánh đổi:

| Nhu cầu | Giải pháp có thể cân nhắc | Rủi ro / hạn chế |
|---|---|---|
| Tìm đúng một số điện thoại | **Blind index:** HMAC-SHA-256 trên giá trị chuẩn hóa, dùng khóa chỉ mục riêng | Giá trị giống nhau tạo dấu giống nhau; có thể lộ mẫu trùng và tần suất |
| Tìm theo tiền tố / gần đúng | Thiết kế tính năng tra cứu riêng, chỉ mục hạn chế hoặc dịch vụ tìm kiếm có quyền | Dễ tăng lượng thông tin rò rỉ; cần đánh giá mô hình đe dọa trước khi áp dụng |
| Thống kê theo khu vực | Lưu thuộc tính dẫn xuất ít nhạy cảm hoặc tính tổng hợp theo quyền | Thuộc tính dẫn xuất vẫn có thể là dữ liệu cá nhân khi kết hợp |
| Sắp xếp theo giá trị nhạy cảm | Cân nhắc bỏ yêu cầu hoặc xử lý trong vùng tin cậy sau khi kiểm soát quyền | Mã hóa giữ bí mật thường không hỗ trợ sắp xếp trực tiếp |

Ví dụ blind index cho số điện thoại:

```text
phone_normalized = E.164(phone_input)
phone_lookup = HMAC_SHA256(index_key,
                           UTF8("phone:v1|" + phone_normalized))
```

Khóa `index_key` phải được giữ riêng với DEK, quản trị bằng chính sách tương tự KMS. HMAC giúp chống việc kẻ chỉ đọc DB tạo bảng dò đơn giản khi không có khóa; tuy nhiên nó **không che được sự bằng nhau** giữa các giá trị đã lập chỉ mục. Phải chuẩn hóa nhất quán (ví dụ E.164 cho số điện thoại) trước khi tạo HMAC, và đánh giá rủi ro khi dữ liệu đầu vào có miền giá trị nhỏ. Việc đổi khóa chỉ mục thường đòi hỏi tính lại index từ nguồn dữ liệu được giải mã có kiểm soát.

Không coi deterministic encryption, format-preserving encryption hoặc searchable encryption là giải pháp thay thế mặc định. Chúng có thể tiết lộ mẫu, quan hệ hoặc cấu trúc dữ liệu; chỉ sử dụng sau khi phân tích yêu cầu và rủi ro cụ thể.

## 8. Privacy by Design trên toàn bộ vòng đời dữ liệu

Field-level encryption cần được gắn vào thiết kế xử lý dữ liệu cá nhân ngay từ đầu, thay vì chỉ bổ sung khi cơ sở dữ liệu đã có đầy dữ liệu nhạy cảm.

| Giai đoạn | Quyết định về quyền riêng tư | Vai trò của field-level encryption |
|---|---|---|
| Xác định mục đích và thu thập | Thông báo rõ mục đích, căn cứ xử lý, trường bắt buộc và trường tùy chọn; thu thập tối thiểu | Chỉ mã hóa các trường thực sự cần lưu; không xem mã hóa là lý do thu thập nhiều hơn |
| Thiết kế và lưu trữ | Phân loại, lựa chọn nơi lưu, phân tách môi trường và tenant | Mã hóa trước khi ghi, quản lý khóa độc lập, ngăn bản rõ lan sang log/cache |
| Truy cập và sử dụng | Quyền theo nhiệm vụ và mục đích cụ thể, giám sát giải mã | Giải mã tối thiểu, theo nhu cầu, che bớt khi hiển thị |
| Chia sẻ với đối tác | Xác định bên nhận, căn cứ xử lý, hợp đồng và giới hạn mục đích | Chỉ cung cấp trường cần thiết, dùng kênh bảo mật, khóa/phân quyền phù hợp mỗi bên |
| Quyền của chủ thể dữ liệu | Quy trình truy cập, chỉnh sửa, rút lại đồng ý nếu áp dụng, phản đối và yêu cầu xóa theo luật liên quan | Có thể giải mã có kiểm soát để thực hiện quyền; chỉnh sửa bằng mã hóa lại và cập nhật chỉ mục |
| Lưu giữ và kết thúc | Lịch lưu giữ, xóa dữ liệu ở các bản sao khi đủ điều kiện | Xóa ciphertext, chỉ mục, bản sao và xử lý vòng đời khóa theo chính sách |
| Kiểm toán và đánh giá tác động | Xác định rủi ro, biện pháp giảm thiểu, vai trò, quy trình xử lý sự cố | Ghi nhận các luồng giải mã, rủi ro khóa và điểm dữ liệu còn tồn tại ở dạng rõ |

### 8.1. Thông báo minh bạch và quyền của chủ thể

Việc một trường đã mã hóa **không loại bỏ** nghĩa vụ minh bạch về mục đích thu thập, đối tượng nhận dữ liệu, thời hạn lưu giữ hoặc cách thực hiện các quyền được pháp luật áp dụng bảo đảm. Giá trị mã hóa vẫn có thể là dữ liệu cá nhân nếu tổ chức có khả năng giải mã hoặc liên kết về một người.

Nếu chủ thể yêu cầu xem lại dữ liệu, ứng dụng cần xác minh danh tính và cung cấp đúng thông tin trong phạm vi được phép, qua kênh phù hợp. Nếu cần chỉnh sửa số điện thoại, cập nhật ciphertext **và** blind index liên quan trong một giao dịch có kiểm soát. Nếu có yêu cầu xóa hợp lệ, phải truy vết cả dữ liệu gốc, chỉ mục dẫn xuất, bản sao, hệ thống tích hợp và lịch dọn backup.

### 8.2. Xóa dữ liệu và cryptographic erasure

Hủy khóa có thể khiến dữ liệu đã mã hóa không còn khả năng giải mã (**cryptographic erasure**) **chỉ khi** khóa đủ độc lập và không còn bản sao khóa hoặc bản rõ ở nơi khác. Nếu nhiều hồ sơ dùng chung một DEK thì hủy khóa sẽ ảnh hưởng các hồ sơ khác; ngược lại, xóa riêng một hồ sơ không thể đạt được chỉ bằng cách hủy khóa dùng chung. Phải thiết kế phạm vi khóa và chính sách sao lưu tương ứng.

Để đáp ứng xóa dữ liệu thực tế, cần quản lý các nơi có thể giữ dấu vết: DB chính, replica, cache, queue, file export, kho phân tích, dữ liệu log, chỉ mục HMAC, backup và hệ thống đối tác. Backup có thể được xử lý theo chu kỳ hết hạn đã công bố và biện pháp cách ly/không khôi phục dữ liệu đã yêu cầu xóa ngoài trường hợp được phép. Không khẳng định dữ liệu đã xóa hoàn toàn khi vẫn còn bản rõ hoặc khóa truy cập ở các vị trí không được kiểm soát.

## 9. Thiết kế vận hành và những lỗi thường gặp

### 9.1. Các lỗi cần tránh

| Lỗi thiết kế | Hậu quả | Cách khắc phục |
|---|---|---|
| Lưu khóa cùng DB, đưa khóa vào repo hoặc log | Mất khóa và ciphertext trong cùng một sự cố | KMS/HSM, secrets management, phân tách quyền, quét bí mật |
| Dùng chế độ mã hóa không xác thực hoặc nonce AES-GCM tái sử dụng với cùng khóa | Có thể lộ nội dung hoặc cho phép sửa đổi không phát hiện | Dùng AEAD chuẩn và cơ chế tạo nonce/giới hạn số lượt mã hóa an toàn |
| Giải mã mọi trường ngay khi đọc bản ghi | Mở rộng nơi tồn tại bản rõ và khả năng lộ qua lỗi ứng dụng | Chỉ giải mã trường cần dùng, sau khi kiểm tra quyền |
| Lưu `phone_plaintext` để phục vụ tìm kiếm | Làm mất ý nghĩa bảo vệ tại trường đó | Thiết kế blind index có khóa hoặc thay đổi yêu cầu tìm kiếm |
| Trả bản rõ qua API rồi mới masking ở frontend | Bản rõ đã tới trình duyệt và có thể bị ghi log/copy | Masking hoặc tối thiểu hóa ngay tại backend được kiểm soát |
| Chỉ mã hóa DB chính | Bản rõ có thể còn ở log, backup, hàng đợi và phân tích | Lập bản đồ luồng dữ liệu, quét các bản sao và làm sạch đường đi |
| Gán quyền giải mã rộng cho toàn bộ ứng dụng | Một tài khoản bị chiếm có thể giải mã hàng loạt | Quyền theo dịch vụ và mục đích, giám sát bất thường, hạn mức |
| Xoay khóa nhưng không lưu phiên bản hoặc thử giải mã với mọi khóa | Dữ liệu cũ có thể không đọc được, tăng bề mặt tấn công | Gắn `kid`/version, thiết kế migration có kiểm toán và rollback |
| Coi mã hóa là ẩn danh hoặc thay thế yêu cầu pháp lý | Đánh giá sai trách nhiệm xử lý dữ liệu cá nhân | Tiếp tục quản lý quyền, thời hạn, chia sẻ và đánh giá tác động |

### 9.2. Kiểm thử và giám sát tối thiểu

- **Đúng chức năng:** Giải mã hoàn nguyên giá trị UTF-8; chuỗi rỗng và ký tự tiếng Việt được xử lý đúng chính sách; việc mã hóa lại cùng bản rõ cho kết quả khác nhờ nonce mới.
- **Phát hiện sửa đổi:** Sửa một byte ciphertext/tag, `tenant_id`, `record_id`, `field` hoặc `key_id` phải khiến giải mã thất bại, không trả dữ liệu lỗi hay bản rõ một phần.
- **Phân quyền:** Dịch vụ không được phép không thể gọi giải mã; người dùng khác tenant không đọc được bản rõ; chính sách cho phép/từ chối được kiểm tra trước khi truy cập khóa.
- **Vòng đời khóa:** Thử nghiệm luân chuyển, khóa bị thu hồi, phục hồi hợp lệ, dữ liệu cũ và migration giữa các phiên bản.
- **Rò rỉ gián tiếp:** Kiểm tra log, trace, exception, message queue, cache, file export, bản sao DB và báo cáo BI không chứa bản rõ ngoài thiết kế được phê duyệt.
- **Vận hành:** Theo dõi lỗi xác thực AEAD, lượt giải mã bất thường, spikes theo tenant/vai trò, giới hạn dịch vụ và độ trễ KMS. Cảnh báo cần có ngữ cảnh nhưng không được chép giá trị nhạy cảm.

Khi mã hóa ở cấp trường làm tăng độ trễ hoặc chi phí KMS, cân nhắc cache khóa ngắn hạn với giới hạn quyền và thời gian rõ ràng, hoặc dùng envelope encryption có kiểm soát. Tuyệt đối không đánh đổi bằng việc ghi khóa/bản rõ ra log hoặc lưu khóa không giới hạn thời gian.

## 10. Tình huống thiết kế từ đầu đến cuối

**Bài toán:** Một nền tảng đặt lịch cần số điện thoại để gửi xác nhận và hỗ trợ thay đổi lịch. Bộ phận phân tích chỉ cần thống kê số lịch hẹn theo khu vực; nhà cung cấp SMS chỉ cần số nhận và nội dung thông báo cho một lượt gửi.

**Cách thiết kế phù hợp:**

1. **Giảm thu thập:** Không thu số giấy tờ tùy thân nếu mục đích đặt lịch không yêu cầu. Thông báo rõ việc dùng số điện thoại và cách quản lý các quyền liên quan.
2. **Mã hóa khi ghi:** Chuẩn hóa số điện thoại, mã hóa bằng AES-GCM với AAD gắn tenant, lịch hẹn hoặc khách hàng, tên trường và `key_id`; lưu `nonce`, ciphertext và metadata.
3. **Tra cứu:** Nếu cần tìm đúng số điện thoại, sử dụng blind index HMAC với khóa riêng; không cung cấp chỉ mục cho hệ thống phân tích khi không cần.
4. **Hiển thị:** Nhân viên hỗ trợ chỉ thấy `*******4567` trừ khi quy trình đặc biệt yêu cầu đọc số đầy đủ và được phê duyệt.
5. **Chia sẻ:** Dịch vụ gửi SMS chỉ được giải mã ngay trước khi gửi; nhà cung cấp SMS nhận dữ liệu tối thiểu qua kết nối bảo mật, theo điều kiện chia sẻ và giới hạn lưu giữ đã xác định.
6. **Phân tích:** Lưu hoặc tạo tổng hợp số lịch theo khu vực mà không đưa số điện thoại bản rõ vào pipeline BI.
7. **Hết hạn và xóa:** Khi dữ liệu không còn cần thiết và đủ điều kiện xóa, dọn bản ghi, chỉ mục, cache, bản xuất và xử lý bản sao/backup theo chính sách; ghi lại tiến độ xử lý yêu cầu của chủ thể.

Trong một buổi đánh giá tác động quyền riêng tư (PIA/DPIA, tùy khuôn khổ áp dụng), nhóm thiết kế cần mô tả mục đích, loại dữ liệu, bên nhận, luồng giải mã, căn cứ và thời hạn xử lý; phân tích hậu quả nếu DB lộ, nếu KMS bị lạm dụng hoặc nhân viên giải mã hàng loạt; rồi kiểm tra liệu các biện pháp phân quyền, masking, mã hóa và giám sát đã giảm rủi ro đến mức chấp nhận được hay chưa.

## 11. Danh sách rà soát trước khi đưa vào sản phẩm

- [ ] Mục đích xử lý, dữ liệu bắt buộc và thời hạn lưu giữ được xác định; không thu thập trường không cần thiết.
- [ ] Các trường cần bảo vệ được phân loại; mô hình đe dọa chỉ rõ đối thủ, điểm giải mã và các bản sao dữ liệu.
- [ ] Dùng thư viện AEAD đã được kiểm chứng; quản lý nonce đúng thuật toán; AAD gắn với ngữ cảnh bất biến.
- [ ] Khóa dữ liệu, khóa bọc và khóa blind index được quản lý tách biệt với quyền tối thiểu và nhật ký kiểm toán.
- [ ] Quyền giải mã được kiểm tra theo người gọi, tenant, bản ghi, trường và mục đích; giao diện chỉ nhận dữ liệu tối thiểu.
- [ ] Không có bản rõ/khóa trong log, trace, DB shadow, cache, queue, search index, report hoặc file export ngoài phạm vi đã phê duyệt.
- [ ] Yêu cầu tìm kiếm và thống kê đã được thiết kế cùng đánh giá rò rỉ thông tin của chỉ mục dẫn xuất.
- [ ] Có quy trình luân chuyển và thu hồi khóa, phục hồi dữ liệu được phép, chỉnh sửa, xuất và xóa dữ liệu theo quyền của chủ thể.
- [ ] Luồng chia sẻ với nhà cung cấp/bên thứ ba được giới hạn theo mục đích và kiểm soát việc lưu giữ ở bên nhận.
- [ ] Đã kiểm thử sửa ciphertext/AAD, truy cập chéo tenant, quyền giải mã và dữ liệu còn sót trong các bản sao.
- [ ] Đã thực hiện đánh giá tác động quyền riêng tư khi cần, ghi lại rủi ro còn lại và chủ sở hữu biện pháp kiểm soát.

## 12. Ghi nhớ

**Field-level encryption bảo vệ một trường dữ liệu cần giữ bí mật ngay cả khi bản ghi lưu trữ bị đọc trái phép**, với điều kiện khóa và quyền giải mã được tách và kiểm soát phù hợp. Nó đặc biệt hữu ích cho các trường cá nhân có rủi ro cao nhưng cần được xử lý trong một số nghiệp vụ xác định. Cách làm tốt gắn mã hóa với **giảm thu thập, giới hạn mục đích, quyền truy cập tối thiểu, masking, quản trị khóa, kiểm toán và xóa đúng vòng đời**. Nếu bản rõ vẫn bị phát tán qua log, API, bản xuất hoặc người có quyền giải mã rộng, mã hóa ở cấp trường riêng lẻ không đủ bảo vệ quyền riêng tư.
