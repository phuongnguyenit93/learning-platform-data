# Tham số Argon2

**Argon2** là họ thuật toán dẫn xuất khóa từ mật khẩu (*password-based key derivation function*, password KDF) có thể điều chỉnh cả **chi phí tính toán** lẫn **bộ nhớ làm việc**. Khác với hàm băm nhanh dùng trực tiếp như SHA-256, Argon2 được thiết kế để mỗi lần thử một mật khẩu ứng viên phải trả chi phí tài nguyên. Điều này đặc biệt quan trọng khi đối tượng tấn công đánh cắp bảng salt và password hash rồi **dò đoán ngoại tuyến**, không đi qua endpoint đăng nhập.

Bài học thuộc chương **Argon2** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Trọng tâm là hiểu ý nghĩa và cách chọn các **tham số Argon2**, nhận diện sự khác biệt giữa Argon2id/Argon2i/Argon2d, lưu đủ metadata để xác minh và nâng cấp hash, cũng như kiểm soát ảnh hưởng lên thời gian đáp ứng và RAM của dịch vụ. Các khái niệm này bổ trợ cho việc dùng salt riêng, mật khẩu khó đoán, quản lý pepper nếu có và bảo vệ toàn bộ luồng đăng nhập. Password hashing phục vụ **xác minh ứng viên**, không phải mã hóa để sau đó giải mã lấy lại mật khẩu.

## 1. Một lần Argon2 thực hiện công việc gì?

Ở mức khái niệm, kết quả được tính theo:

\[
\mathrm{tag}=\mathrm{Argon2}(\mathrm{password},\mathrm{salt},m,t,p,
                            \mathrm{type},\mathrm{version},\mathrm{tagLen},\ldots)
\]

Trong đó `tag` là đầu ra dùng để kiểm tra mật khẩu; các thông số điều chỉnh tài nguyên không phải bí mật. Argon2 tạo và xử lý các khối trong vùng nhớ làm việc, nhằm khiến quá trình tính với **ít RAM hơn** phải trả thêm chi phí theo mô hình thiết kế của thuật toán. Người dùng hợp lệ thực hiện một vài phép xác minh; đối tượng tấn công muốn thử hàng triệu ứng viên phải chi trả chi phí tương ứng cho từng phép thử.

```mermaid
flowchart LR
    A["Mật khẩu ứng viên"] --> K["Argon2id"]
    B["Salt riêng"] --> K
    C["m, t, p, phiên bản"] --> K
    K --> D["Đầu ra hash / tag"]
    D --> E{"Xác minh với bản ghi đã lưu"}
    E -->|Khớp| F["Tiếp tục kiểm tra đăng nhập"]
    E -->|Không khớp| G["Từ chối ứng viên"]
```

**Salt** cần được sinh ngẫu nhiên riêng cho **mỗi bản ghi hash** bằng CSPRNG; nó thường được lưu công khai cùng kết quả. Khi đăng nhập, thư viện phải dùng **salt và tham số đã lưu**, không sinh salt mới để xác minh bản ghi cũ.

Ba núm điều chỉnh chính của Argon2 là **`m` (memory cost), `t` (time cost), `p` (parallelism)**. Đây không phải ba thang đo thay thế nhau: tăng từng tham số sẽ làm thay đổi chi phí tấn công và tải dịch vụ theo những cách khác nhau.

## 2. Bảng tham số cần nắm

| Tham số | Tên API thường gặp | Đơn vị / ý nghĩa | Chú ý |
| --- | --- | --- | --- |
| **`m`** | `memory_cost` | Thông thường là **KiB**; dung lượng vùng nhớ làm việc **tổng cho một phép hash** | Không nhầm KiB với byte hoặc MiB; không tự nhân thêm `p` lần |
| **`t`** | `time_cost` | Số **pass** (lượt xử lý vùng nhớ), là số nguyên | Không phải số giây; cùng `t` có độ trễ khác nhau trên phần cứng khác nhau |
| **`p`** | `parallelism` | Số **lane** logic của thuật toán | Ảnh hưởng tổ chức tính toán và khả năng tận dụng CPU; không đồng nghĩa số yêu cầu đăng nhập đồng thời |
| **Biến thể** | `type` | `Argon2id`, `Argon2i` hoặc `Argon2d` | Đối với password hashing thông thường, ưu tiên **Argon2id** |
| **Phiên bản** | `version` / `v` | Phiên bản định dạng/thuật toán, ví dụ `v=19` | Giữ tương thích khi xác minh bản ghi cũ; không nhầm với `t` |
| **Salt length** | `salt_len` | Số byte salt ngẫu nhiên khi tạo bản ghi | Salt được lưu cùng hash; không phải entropy bổ sung của mật khẩu |
| **Tag length** | `hash_len` | Số byte đầu ra hash | Không dùng tăng độ dài tag làm thay thế tăng `m` hoặc `t` |

Một số thư viện cho phép các tuỳ chọn nâng cao như `secret` và `associated_data`. Chỉ dùng khi ứng dụng và tài liệu thư viện hỗ trợ một thiết kế bảo mật cụ thể; không coi các trường này là cách đơn giản để tự tạo pepper bằng phép nối chuỗi.

## 3. `m` — Memory cost: bộ nhớ của mỗi phép hash

Tham số `m` quyết định dung lượng bộ nhớ làm việc mà Argon2 sử dụng. Ở nhiều API, đặc biệt là `argon2-cffi`, `memory_cost` đo bằng **KiB** (*kibibyte*):

\[
1\ \mathrm{MiB}=1024\ \mathrm{KiB}.
\]

| `memory_cost` (KiB) | Dung lượng tương ứng |
| ---: | ---: |
| `16_384` | 16 MiB |
| `32_768` | 32 MiB |
| `65_536` | 64 MiB |
| `131_072` | 128 MiB |

Ví dụ, đặt `memory_cost=65536` có nghĩa khoảng **64 MiB** vùng làm việc cho **một phép tính**, chứ không phải 65.536 MiB và cũng không phải 64 MiB cho mỗi lane. Với `p > 1`, các lane cùng tổ chức công việc trên tổng vùng nhớ mà thuật toán cấp cho lần chạy ấy.

Argon2 có những ràng buộc kỹ thuật giữa bộ nhớ và số lane (ví dụ yêu cầu dung lượng đủ cho các khối của `p` lane). Trình triển khai phải chấp nhận **bộ tham số hợp lệ** theo phiên bản/thư viện sử dụng; không tự chọn những giá trị quá nhỏ rồi bỏ qua lỗi cấu hình. Một số chi tiết như việc làm tròn dung lượng sử dụng nội bộ theo số lane có thể phụ thuộc đặc tả Argon2.

### Vì sao tăng `m` có ích?

- Mỗi ứng viên cần một vùng nhớ lớn hơn, nên GPU/ASIC hoặc cụm máy có dung lượng bộ nhớ hữu hạn có thể bị hạn chế số phép thử chạy đồng thời.
- Việc truy cập nhiều khối có thể tiêu tốn băng thông và độ trễ bộ nhớ; chỉ có nhiều lõi tính toán không đảm bảo thông lượng tăng tương ứng.
- Trong một số chiến lược, cố dùng ít bộ nhớ hơn buộc đối tượng tấn công phải tính lại dữ liệu trung gian. Đây là ý tưởng cốt lõi của **memory hardness**.

Nhưng **không có bảo đảm “tăng gấp đôi `m` làm an toàn gấp đôi”**. Tác động còn phụ thuộc biến thể, `t`, `p`, băng thông RAM/VRAM và phương án tối ưu của đối tượng tấn công. Cùng lúc, máy chủ xác minh hợp lệ cũng phải cấp RAM cho mỗi yêu cầu.

## 4. `t` — Time cost: số lượt xử lý, không phải số giây

`time_cost` thường là **số pass** qua vùng nhớ làm việc. Khi tăng `t`, thuật toán thường thực hiện nhiều công việc hơn và thời gian để tính một bản ghi thường tăng, nhưng không nhất thiết tăng đúng tỉ lệ trong mọi môi trường.

Ví dụ:

```text
Argon2id(m=65536 KiB, t=2, p=1)
Argon2id(m=65536 KiB, t=3, p=1)
```

Hai cấu hình đều yêu cầu khoảng 64 MiB vùng làm việc, nhưng cấu hình `t=3` thực hiện thêm một lượt xử lý so với `t=2`. **`t=3` không có nghĩa thời gian là ba giây**. Cùng một bộ tham số có thể chạy với độ trễ rất khác giữa máy phát triển, máy chủ dùng CPU chia sẻ và GPU.

Tăng `t` có thể là cách tăng chi phí tính toán khi RAM đã nằm sát ngân sách máy chủ. Nhưng `t` không tạo dung lượng bộ nhớ lớn hơn. Việc chọn `m` và `t` nên dựa trên đánh giá rủi ro, cấu hình đã được khuyến nghị, phép đo trên hạ tầng thực tế và giới hạn vận hành.

**Lưu ý về so sánh cấu hình:** không nên lấy số `m × t` rồi coi đó là “điểm bảo mật” chính xác. Các cuộc tấn công đánh đổi bộ nhớ và thời gian, khả năng song song và đặc tính thiết bị có thể khiến hai cấu hình có cùng tích số đó có chi phí tấn công khác nhau.

## 5. `p` — Parallelism: các lane trong **một** phép Argon2

Argon2 tổ chức vùng nhớ thành những **lane**; `parallelism` xác định số lane logic của một lần tính. Một triển khai có thể sử dụng nhiều luồng thực thi để xử lý các lane, nhưng số luồng hệ điều hành hoặc mức tăng tốc thực tế phụ thuộc thư viện và máy chạy.

Hai khái niệm cần phân biệt:

- **`p` trong bản ghi hash:** cấu hình cấu trúc thuật toán cho **một lần** tính/xác minh.
- **`C` phép xác minh đồng thời:** số request đăng nhập mà server xử lý **cùng lúc**. Đây là số lượng tác vụ toàn hệ thống, không phải tham số `p`.

Với cùng một `m`, chuyển từ `p=1` sang `p=4` **không tự nhân vùng làm việc tổng của một hash lên bốn lần**. Tuy nhiên, nó có thể làm thay đổi cách phân chia bộ nhớ, thời gian phản hồi, số lõi được dùng và băng thông truy cập. Tăng `p` cũng **không nhất thiết tăng độ khó bẻ hash theo cùng một hệ số**; trong một số cấu hình, mức song song cao giúp cả máy chủ và phần cứng của kẻ tấn công khai thác tài nguyên tốt hơn.

Vì thế, hãy thử các cấu hình `p` phù hợp với CPU và mục tiêu độ trễ. Không chọn `p` chỉ bằng số lõi máy hay số người dùng đồng thời. Các giá trị `m, t, p` phải được lưu trong hash để xác minh đúng về sau.

## 6. Argon2id, Argon2i và Argon2d — chọn biến thể nào?

| Biến thể | Đặc tính cơ bản | Ý nghĩa khi xử lý mật khẩu |
| --- | --- | --- |
| **Argon2d** | Một phần cách truy cập bộ nhớ phụ thuộc dữ liệu đầu vào | Có đặc tính chống một số cách tối ưu tính toán nhưng cần cân nhắc rủi ro kênh kề khi mật khẩu được xử lý trên máy có người quan sát |
| **Argon2i** | Dùng kiểu truy cập bộ nhớ độc lập dữ liệu đầu vào | Giảm một số nguy cơ lộ thông tin qua mẫu truy cập; có các đánh đổi riêng về tính toán |
| **Argon2id** | Kết hợp các cách truy cập của Argon2i và Argon2d | **Lựa chọn ưu tiên thông thường** cho password hashing trên server theo hướng dẫn bảo mật hiện đại |

Trong ứng dụng đăng ký và đăng nhập, **Argon2id** thường là điểm khởi đầu hợp lý. Không tự chuyển sang Argon2d chỉ vì một benchmark cho thấy tốc độ cao hơn, và không coi Argon2i, Argon2d, Argon2id là những chuỗi tên có thể thay thế tuỳ ý trong bản ghi.

Phiên bản Argon2 phổ biến trong định dạng lưu hiện hành là **`v=19`** (giá trị thập phân tương ứng phiên bản `0x13`). Thuật toán, phiên bản và tham số được mã hóa trong bản ghi để công cụ xác minh biết chính xác cách tính. Nâng phiên bản/thư viện có thể đòi hỏi kiểm tra tương thích, không nên giả định thay cấu hình toàn cục sẽ làm thay đổi bản ghi cũ.

## 7. Salt length và hash length không phải núm điều chỉnh chi phí chính

### Salt length: ngăn chia sẻ kết quả giữa các bản ghi

Salt là giá trị ngẫu nhiên **độc lập cho từng bản ghi hash**, thường dài **16 byte (128 bit)** theo cấu hình thư viện thích hợp. Salt không cần bí mật và được lưu cùng bản ghi hash. Dùng salt riêng khiến hai tài khoản có cùng mật khẩu thường có hash khác nhau; kẻ tấn công không thể trực tiếp tái sử dụng một kết quả KDF tính cho salt của tài khoản A để xác minh hash của B.

Việc tăng `salt_len` từ 16 lên 32 byte **không cộng thêm 128 bit entropy vào mật khẩu**. Salt công khai không giúp mật khẩu yếu `123456` có thêm khả năng khó đoán; nó giúp chống tính sẵn và chia sẻ phép tính giữa các bản ghi.

Thư viện KDF đáng tin cậy nên là nơi tự sinh salt bằng CSPRNG. **Khi đăng nhập, không tạo salt mới**: thuật toán xác minh phải lấy lại salt của chính bản ghi đã lưu.

### Hash/tag length: độ dài kết quả để lưu và so khớp

`hash_len` điều chỉnh độ dài đầu ra Argon2, thường theo **byte**. Ví dụ `hash_len=32` tạo tag dài 32 byte, trước khi mã hóa thành chuỗi lưu trữ. Độ dài này cần đủ phù hợp cho mục tiêu xác minh và hướng dẫn của thư viện; không nên rút ngắn cực đoan để tiết kiệm vài byte dữ liệu.

**Tăng `hash_len` không làm `m` hoặc `t` tăng** và không giúp mật khẩu kém entropy trở nên khó đoán. Việc bảo mật trước thử đoán ngoại tuyến chủ yếu liên quan tới **độ khó của mật khẩu** và **chi phí KDF**; salt riêng giúp cô lập công sức giữa các bản ghi.

## 8. Bản ghi hash mã hóa tham số ra sao?

Một thư viện Argon2 thường xuất chuỗi ở **định dạng PHC** (*Password Hashing Competition string format*) có dạng khái niệm:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<tag-base64>
```

Các phần có ý nghĩa:

| Thành phần | Diễn giải |
| --- | --- |
| `argon2id` | Biến thể được dùng để tạo hash |
| `v=19` | Phiên bản thuật toán |
| `m=65536` | Bộ nhớ làm việc khai báo theo **KiB** (64 MiB) |
| `t=3` | Số pass |
| `p=1` | Số lane logic |
| `salt-base64` | Salt ngẫu nhiên của **bản ghi này**, mã hóa để lưu |
| `tag-base64` | Kết quả KDF đã mã hóa |

Các giá trị giữa dấu `<...>` là **placeholder**, không phải chuỗi hash có thể xác minh. Cách mã hóa Base64 trong định dạng PHC có quy tắc riêng; **đừng tự dựng chuỗi bằng thao tác nối** nếu thư viện đã có `hash()`, `verify()` và `check_needs_rehash()`.

Khi ứng dụng đổi chính sách từ `m=32768,t=2,p=1` sang `m=65536,t=3,p=1`, bản ghi cũ vẫn chứa tham số cũ. Khi xác minh, thư viện dùng đúng metadata của bản ghi; sau đó hệ thống có thể nhận biết cần **rehash** bằng cấu hình mới. Việc thay cấu hình cho những bản ghi được tạo *từ bây giờ* không tự nâng cấp hash đã lưu trong database.

## 9. Chọn `m, t, p` dựa trên tải và mô hình đe dọa

Không có một bộ tham số duy nhất phù hợp tất cả dịch vụ, bởi chi phí tính tăng cả với kẻ tấn công và **máy chủ thực hiện đăng nhập hợp lệ**. Quy trình hiệu chỉnh nên bắt đầu từ khuyến nghị cập nhật của thư viện/tiêu chuẩn bảo mật áp dụng, rồi đo trên phần cứng và tải thật.

### 9.1. Tính ngân sách RAM khi có nhiều phép xác minh

Một ước lượng ban đầu:

\[
M_{\mathrm{working}}\approx C\times m_{\mathrm{MiB}},
\]

trong đó `C` là số phép Argon2 cùng chạy, `m_{\mathrm{MiB}}` là bộ nhớ làm việc của **mỗi phép**, chưa gồm ứng dụng, runtime, kết nối, cache hoặc các overhead.

| Số phép Argon2 đồng thời | `m` = 32 MiB | `m` = 64 MiB | `m` = 128 MiB |
| ---: | ---: | ---: | ---: |
| 8 | 256 MiB | 512 MiB | 1 GiB |
| 32 | 1 GiB | 2 GiB | 4 GiB |
| 80 | 2,5 GiB | 5 GiB | 10 GiB |

Ví dụ, server xác minh 80 yêu cầu cùng lúc với `memory_cost=65536 KiB` cần khoảng **5 GiB** chỉ cho vùng làm việc của Argon2. Nếu container có giới hạn RAM thấp hơn, có thể xảy ra OOM hoặc suy giảm toàn bộ dịch vụ. Nhu cầu RAM còn thay đổi theo số instance, cách xếp hàng, luồng và bộ nhớ của thư viện.

Các hàng trong bảng là **ước lượng dung lượng**, không phải dự đoán thông lượng hay độ trễ. 80 tác vụ còn tranh chấp CPU, bộ nhớ và băng thông nên thời gian xử lý có thể chậm hơn nhiều so với một phép hash riêng lẻ.

### 9.2. Quy trình đo hiệu quả

1. **Chọn Argon2id** và phiên bản/thư viện đang được bảo trì. Xác nhận API sử dụng `memory_cost` theo KiB và cho phép lưu metadata.
2. **Đặt mục tiêu vận hành:** ngân sách độ trễ đăng nhập, p95/p99, RAM/CPU khả dụng, số xác minh đồng thời, giới hạn container và mức dự phòng cho đột biến.
3. **Bắt đầu từ bộ tham số được khuyến nghị** phù hợp chính sách bảo mật áp dụng; tránh sao chép một ví dụ mang tính giáo dục làm mặc định production.
4. **Thử lần lượt các giá trị `m`, `t` và `p`**, ghi lại độ trễ, RAM đỉnh, CPU, hàng đợi, băng thông và lỗi. Chỉ thay một vài biến có kiểm soát để thấy được tác động.
5. **Benchmark dưới tải đồng thời đại diện** cho giờ cao điểm và tình huống lạm dụng. Một kết quả `hash()` chạy riêng lẻ trên laptop không đủ làm căn cứ.
6. **Thiết kế trần xác minh đồng thời**, rate limiting, phân loại và phát hiện bot để bảo vệ tài nguyên. Cẩn trọng với luồng reset mật khẩu và tài khoản không tồn tại, nơi kẻ xấu có thể tạo khối lượng xác minh bất thường.
7. **Triển khai có giám sát:** đo p95/p99, CPU/RAM, OOM, tỉ lệ login thất bại và backlog; chuẩn bị phương án điều chỉnh khi ngân sách hệ thống thay đổi.

Đối với hashing có chi phí bộ nhớ, **chỉ tăng `m` lên rất cao không phải là thành công bảo mật** nếu người dùng thật không thể đăng nhập hoặc bot có thể làm hết RAM ứng dụng.

### 9.3. Cấu hình minh họa để thử nghiệm

Ví dụ `m=65536 KiB, t=3, p=1` là một **điểm thử nghiệm cụ thể** (64 MiB, 3 pass, 1 lane). Nó có thể nhanh trên một máy và quá đắt trên máy khác. Một cấu hình được lựa chọn phải có cơ sở đo tải và đánh giá rủi ro; số byte hash, số ký tự mật khẩu hoặc mức độ “trông phức tạp” không thay thế bước này.

Khi đánh giá tấn công ngoại tuyến, hãy nhớ kẻ tấn công có thể dùng GPU/ASIC và triển khai song song. Argon2id khiến chi phí bộ nhớ trở thành yếu tố quan trọng, **không làm GPU bất lực** và không tạo bảo đảm tuyệt đối đối với mật khẩu phổ biến hoặc ngắn.

## 10. Ví dụ Python: cấu hình Argon2id, lưu và xác minh

Ví dụ dùng thư viện `argon2-cffi` với API cấp cao. Các số dưới đây được chọn để minh họa **ý nghĩa tham số**; trước khi triển khai cần tham khảo khuyến nghị hiện hành của thư viện và hiệu chỉnh trên môi trường thực.

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.low_level import Type

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB: 64 MiB cho mỗi phép Argon2
    parallelism=1,      # 1 lane logic
    hash_len=32,        # 32 byte tag
    salt_len=16,        # 16 byte salt ngẫu nhiên do thư viện tạo
    type=Type.ID,       # Argon2id
)


def hash_new_password(raw_password: str) -> str:
    # Có thể kiểm tra policy trước; không log mật khẩu.
    # Trả về chuỗi đã chứa algorithm, version, params, salt và tag.
    return hasher.hash(raw_password)


def verify_candidate(encoded_record: str, candidate: str) -> bool:
    try:
        return hasher.verify(encoded_record, candidate)
    except (InvalidHashError, VerificationError):
        return False


record = hash_new_password("example-only-never-use-this-password")
assert verify_candidate(record, "example-only-never-use-this-password")
assert not verify_candidate(record, "wrong-candidate")

# Đối với bản ghi cũ, chỉ xét rehash sau khi xác minh thành công.
needs_upgrade = hasher.check_needs_rehash(record)
```

Lưu ý khi đọc mã:

- `PasswordHasher.hash()` tự sinh **salt mới** khi tạo bản ghi; không tự đưa salt lấy từ username/timestamp vào hàm.
- `verify()` đọc salt và tham số từ `encoded_record`. Nếu ứng dụng tự tạo salt mới khi verify, ngay cả mật khẩu đúng cũng không tái tạo hash cũ.
- `check_needs_rehash()` so sánh metadata với chính sách hiện hành; kết quả `True` **không có nghĩa** mật khẩu sai hay đã bị lộ.
- Mỗi lần tạo hash tiêu tốn RAM và CPU. Không dùng các câu lệnh `assert` minh họa thay cho kiểm thử tích hợp, kiểm tra đồng thời hoặc chính sách xử lý lỗi production.
- Trong ứng dụng thật, phải xử lý **lỗi tài nguyên, dữ liệu hỏng, cạnh tranh cập nhật và chống dò tài khoản** mà không để lộ mật khẩu/chuỗi bí mật qua log.

### Ví dụ đo thời gian cục bộ

```python
from time import perf_counter

start = perf_counter()
encoded_record = hasher.hash("test-only-representative-value")
latency_ms = (perf_counter() - start) * 1000

# Chỉ đo/ghi nhận thời gian và tài nguyên phục vụ benchmark.
# Không ghi mật khẩu, salt hoặc dữ liệu nhạy cảm vào telemetry.
```

Thời gian một phép hash này **chưa đủ để chọn tham số**. Cần đo nhiều lượt sau khi máy ổn định và dưới đồng thời đại diện, đồng thời ghi nhận giới hạn RAM và các phân vị độ trễ.

## 11. Nâng cấp tham số Argon2 mà không làm hỏng đăng nhập

Sau một thời gian, khả năng phần cứng tấn công tăng lên hoặc hệ thống được nâng cấp máy chủ. Lúc đó có thể cần tăng `m`/`t`, điều chỉnh `p`, cập nhật phiên bản thư viện hoặc chuyển từ KDF cũ (ví dụ bcrypt/PBKDF2) sang Argon2id.

**Nguyên tắc:** bản ghi hash phải mang đủ thông tin để **xác minh theo chính sách đã tạo ra nó**. Sau khi mật khẩu được xác minh đúng, hệ thống có thể hash lại plaintext vừa nhập theo chính sách mới với **salt mới** rồi cập nhật bản ghi an toàn:

```text
Người dùng gửi mật khẩu ứng viên qua TLS
       |
       v
Đọc password record đang lưu (thuật toán, phiên bản, m/t/p, salt, tag)
       |
       v
Xác minh với cấu hình được mã hóa trong record
       |
       +-- Sai --> Từ chối (có kiểm soát chống brute force trực tuyến)
       |
       +-- Đúng --> Nếu cần, hash lại bằng Argon2id chính sách mới
                        với salt mới và metadata mới
                     --> cập nhật bản ghi có kiểm soát cạnh tranh ghi
                     --> tiếp tục các bước MFA và cấp phiên
```

Mã giả điều phối:

```python
def login_and_maybe_rehash(user, entered_password):
    saved = user.password_record
    if not password_verifier_for(saved).verify(saved, entered_password):
        return generic_auth_failure()

    if password_policy.needs_upgrade(saved):
        replacement = current_argon2id_hasher.hash(entered_password)
        password_records.replace_if_unchanged(
            user_id=user.id, old_record=saved, new_record=replacement
        )

    return continue_authentication_with_required_checks(user)
```

Đây là **mã giả**, các đối tượng `password_verifier_for`, `password_policy`, `password_records` và `current_argon2id_hasher` đại diện cơ chế riêng của ứng dụng. Nếu phiên bản/kết cấu hash cũ không được thư viện Argon2 hiện hành hiểu, hệ thống phải có bộ xác minh tương ứng trong giai đoạn chuyển tiếp hoặc yêu cầu đặt lại mật khẩu.

**Không thể tính lại hash mới của mật khẩu gốc từ hash cũ** chỉ bằng cách tăng `m` hay chạy thêm vòng `t`. Để rehash đúng nghĩa cần biết mật khẩu gốc tại một lần xác minh hợp lệ hoặc thông qua quy trình đặt lại mật khẩu. Đồng thời, việc nâng chi phí hash hiện tại **không thu hồi** các bản sao hash cũ đã bị đánh cắp; nếu có sự cố lộ dữ liệu, phải đánh giá yêu cầu reset, thu hồi phiên và thông báo.

### So sánh nhanh khi cân nhắc thuật toán

| KDF | Núm chỉnh chi phí chủ đạo | Memory hardness | Điểm cần cân nhắc khi chuyển đổi |
| --- | --- | --- | --- |
| **Argon2id** | `memory_cost, time_cost, parallelism` | Có, có thể điều chỉnh rõ ràng | Cần ngân sách RAM đồng thời và lưu metadata đầy đủ |
| **scrypt** | `N, r, p` | Có | Cách tính bộ nhớ và cấu hình khác Argon2, không chuyển tham số theo tên |
| **bcrypt** | Cost / số vòng xử lý | Không có vùng làm việc lớn điều chỉnh như Argon2id | Nhiều triển khai giới hạn **72 byte đầu** của mật khẩu; tránh cắt ngầm |
| **PBKDF2** | Số vòng lặp PRF/HMAC | Chủ yếu tăng công việc CPU | Cần cấu hình số vòng theo yêu cầu tương thích/tuân thủ và phần cứng |

Không dùng một phép hash nhanh như `SHA256(password + salt)` làm thay thế cho Argon2id. **Salt riêng** ngăn chia sẻ bảng tiền tính giữa các bản ghi, còn **Argon2id với chi phí phù hợp** khiến từng lần đoán tốn tài nguyên.

## 12. Những lỗi cấu hình Argon2 thường gặp

| Lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| Đọc `memory_cost` theo byte thay vì KiB | Cấu hình RAM sai rất lớn, có thể OOM hoặc tham số không hợp lệ | Xác nhận đơn vị trong API và tính KiB/MiB chính xác |
| Tưởng `t` là số giây | Phán đoán sai độ trễ và chi phí | Hiểu `t` là số pass, benchmark để biết ms thực tế |
| Tưởng `p` là số request đồng thời | Đặt song song sai mục đích, không kiểm soát RAM toàn dịch vụ | Tách `p` của một hash với giới hạn `C` tác vụ hệ thống |
| Tính RAM một phép là `m × p` | Dự báo dung lượng sai | `m` thường là tổng RAM của một phép Argon2; đo overhead riêng |
| Tăng `m` cực lớn mà không giới hạn concurrency | OOM hoặc nguy cơ từ chối dịch vụ khi có bot | Đặt trần KDF đồng thời, rate limiting và kiểm tra tải |
| Dùng `Argon2d` mà không đánh giá kênh kề | Chọn biến thể không phù hợp mô hình đe dọa | Ưu tiên `Argon2id` theo hướng dẫn hiện hành |
| Dùng salt cố định chung hoặc salt từ username | Cho phép tái sử dụng phép tính và bảng tiền tính | Để thư viện sinh salt ngẫu nhiên riêng |
| Sinh salt mới khi xác minh | Mật khẩu đúng có thể luôn bị từ chối | Dùng salt mã hóa trong hash đã lưu |
| Chỉ lưu tag, bỏ thuật toán/version/`m,t,p`/salt | Không thể xác minh đúng sau khi cấu hình đổi | Lưu nguyên chuỗi hash có metadata theo thư viện |
| Chỉ sửa tham số cấu hình rồi nghĩ hash cũ đã mạnh hơn | Bản ghi cũ vẫn có chi phí cũ | Rehash sau khi xác minh thành công hoặc reset có kiểm soát |
| Đưa mật khẩu hoặc kết quả trung gian vào log | Lộ bí mật không cần phá hash | Redact đầu vào, giới hạn log và bảo vệ đường truyền |
| Giả định thuật toán mạnh thì khỏi cần MFA/rate limit | Credential stuffing, phishing và tấn công trực tuyến vẫn có thể thành công | Bảo vệ toàn bộ luồng xác thực, phiên và khôi phục tài khoản |

## 13. Tình huống thực hành: điều chỉnh tham số cho dịch vụ tăng trưởng

**Bối cảnh:** một hệ thống dùng Argon2id với `m=32768 KiB, t=2, p=1`. Khi người dùng tăng, máy chủ chạy tối đa 80 phép xác minh cùng lúc. Nhóm bảo mật muốn tăng lên `m=131072 KiB, t=3, p=2` vì lo ngại GPU có thể dò đoán hash đã lộ.

**Phân tích định lượng ban đầu:**

- Trước thay đổi: `32768 KiB = 32 MiB` mỗi phép; 80 phép cần khoảng **2,5 GiB** vùng làm việc.
- Sau thay đổi: `131072 KiB = 128 MiB` mỗi phép; 80 phép cần khoảng **10 GiB** vùng làm việc.
- `p=2` không làm 128 MiB thành 256 MiB cho mỗi phép chỉ vì có hai lane, nhưng có thể làm thay đổi nhu cầu CPU và băng thông.
- `t=3` tăng lượt xử lý so với `t=2`; chưa thể kết luận độ trễ tăng đúng 50% nếu không đo.

**Câu hỏi thiết kế:**

1. Giới hạn RAM thực tế của mỗi instance/container có cho phép 10 GiB vùng làm việc chưa tính overhead không?
2. Có thể giảm số phép xác minh đồng thời và dùng hàng đợi có giới hạn mà vẫn giữ độ trễ và khả năng phục vụ?
3. Độ trễ p95/p99 thay đổi thế nào khi có bot gửi yêu cầu đăng nhập, reset hoặc gọi endpoint có xác minh?
4. Bộ tham số được thử có cải thiện đủ chi phí ngoại tuyến theo mục tiêu, và có phù hợp tài nguyên hiện tại không?
5. Những người dùng còn bản ghi `m=32768, t=2, p=1` sẽ được xác minh và nâng cấp bằng cách nào?

**Hướng xử lý:** dùng benchmark chịu tải đại diện để chọn cấu hình, không triển khai ngay chỉ vì `m` cao hơn. Cân nhắc duy trì `m` vừa với ngân sách RAM, điều chỉnh `t` và `p` theo kết quả đo, giới hạn KDF đồng thời và triển khai rehash khi đăng nhập hợp lệ. Giám sát OOM, phân vị độ trễ, lỗi xác minh và tiến độ chuyển đổi. Những tài khoản chưa đăng nhập cần chính sách xử lý rõ ràng thay vì giả định toàn bộ database đã được nâng cấp.

## 14. Checklist và câu hỏi tự kiểm tra

### Checklist cấu hình và vận hành

- [ ] Đang dùng **Argon2id** của thư viện được bảo trì; hiểu phiên bản và định dạng hash?
- [ ] Biết `m` tính theo **KiB**, `t` là **số pass**, `p` là **số lane logic**?
- [ ] Có salt ngẫu nhiên riêng sinh bằng CSPRNG; không sinh salt mới khi xác minh?
- [ ] Có `hash_len`, `salt_len` và metadata thuật toán/tham số phù hợp, không cắt ngầm dữ liệu?
- [ ] Đã benchmark p50/p95/p99, CPU, RAM, băng thông và OOM với số login đồng thời thực tế?
- [ ] Có rate limiting, trần phép KDF đồng thời, bảo vệ endpoint và cơ chế phản hồi lỗi không rò thông tin?
- [ ] Bản ghi cũ vẫn xác minh được, có `needs_rehash` hoặc cơ chế tương đương và cập nhật nguyên tử?
- [ ] Có hỗ trợ password manager, mật khẩu duy nhất, MFA/passkey và không log plaintext?
- [ ] Có phương án điều tra/đổi mật khẩu, thu hồi phiên và nâng cấp hash nếu xảy ra rò rỉ dữ liệu?

### Câu hỏi tự kiểm tra

1. `memory_cost=65536` trong `argon2-cffi` tương ứng bao nhiêu MiB? Tại sao không được đọc là 65536 MiB?
2. `time_cost=3` có nghĩa một lần xác minh kéo dài ba giây không? Yếu tố nào quyết định độ trễ thực tế?
3. Tăng `parallelism` từ 1 lên 4 có tự làm RAM mỗi phép tăng gấp bốn không? Nó có giống việc xử lý bốn request đồng thời không?
4. Vì sao một cấu hình `m=128 MiB` có thể phù hợp trên máy đơn lẻ nhưng làm dịch vụ OOM khi 80 phép xác minh cùng chạy?
5. Trong chuỗi `$argon2id$v=19$m=65536,t=3,p=1$...`, những giá trị nào được lưu để thư viện xác minh bản ghi?
6. Vì sao tăng `hash_len` hoặc `salt_len` không tương đương tăng `memory_cost`? Salt có cần bí mật không?
7. Khi đổi chính sách Argon2, vì sao không thể tự nâng cấp các hash cũ từ hash đã lưu mà không có mật khẩu gốc?
8. Argon2id giúp chống dò đoán ngoại tuyến, nhưng vì sao vẫn phải dùng mật khẩu duy nhất, MFA, rate limiting và bảo vệ phiên?

**Ghi nhớ:** tham số Argon2 phải được hiểu **đúng đơn vị và đúng vai trò**: `m` quyết định tổng bộ nhớ làm việc, `t` quyết định số pass, `p` quyết định các lane logic, trong khi salt, độ dài tag, biến thể và phiên bản giúp tạo và xác minh bản ghi nhất quán. **Argon2id + salt riêng + tham số đo trên tải thực** là nền tảng tốt để lưu mật khẩu, nhưng vẫn cần mật khẩu khó đoán, cơ chế nâng cấp hash và bảo vệ luồng đăng nhập trước phishing, credential stuffing và lạm dụng tài nguyên.
