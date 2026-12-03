# Trust anchor và root of trust

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa **trust anchor** (điểm neo tin cậy) và **root of trust** (gốc tin cậy), phân biệt chúng với chứng chỉ tự ký, CA, khóa gốc của KMS và tài khoản quản trị.
2. Mô tả cách hệ thống thiết lập niềm tin ban đầu (*trust bootstrap*) trước khi xác minh TLS, chữ ký cấu hình, chuỗi khởi động và danh tính workload.
3. Trình bày vì sao chuỗi chữ ký hợp lệ **chưa đủ**: vẫn cần phạm vi, mục đích khóa, audience, tên đích, phiên bản, thời gian và chính sách ủy quyền.
4. Thiết kế đường tin cậy từ nguồn phát hành, kênh phân phối, bộ xác minh đến điểm thực thi với **đặc quyền tối thiểu, phòng vệ chiều sâu và mặc định từ chối**.
5. Phân tích khác biệt giữa **Secure Boot**, **measured boot/TPM**, **hardware root of trust**, **PKI trust store**, **KMS/HSM** và dịch vụ danh tính.
6. Xây quy trình xoay chuyển, thu hồi, thay thế và khôi phục trust anchor mà không âm thầm mở rộng quyền khi sự cố xảy ra.
7. Xây ma trận kiểm thử, mã minh họa và quyết định kiến trúc kiểm soát phạm vi thiệt hại nếu một khóa hoặc thành phần trong chuỗi tin cậy bị chiếm.

## 1. Vì sao hệ thống cần một điểm tin cậy ban đầu?

Giả sử một gateway nhận được gói cấu hình mới:

```json
{
  "target_service": "payments-gateway",
  "revision": 104,
  "auth_mode": "enforce",
  "routes": [{"path": "/pay", "upstream": "payments-api"}]
}
```

Gateway cần biết gói này thật sự do dịch vụ điều khiển được ủy quyền phát hành, chưa bị thay và thuộc đúng môi trường. Nếu lấy luôn public key xác minh từ chính gói gửi đến, kẻ tấn công có thể thay cả gói lẫn khóa. Nếu chỉ dựa vào URL `https://config.internal` mà không xác minh certificate, danh tính peer và quyền phát hành, việc trỏ lưu lượng sang đích giả có thể khiến gateway tin nhầm nguồn.

Bài toán xuất hiện tại mọi tầng:

- Trình duyệt cần căn cứ ban đầu để tin một chứng chỉ TLS thuộc máy chủ đang truy cập.
- Một thiết bị cần biết firmware hoặc bootloader nào được phép chạy.
- Một worker cần xác minh cấu hình, job hoặc artifact thực sự do hệ thống có thẩm quyền phát hành.
- Một dịch vụ cần xác định public key nào được phép kiểm chứng chữ ký token, và token dành cho audience nào.
- Một người vận hành cần xác minh đường tải bản cập nhật, chứ không chỉ nhìn nhãn “signed”.

Các quyết định tin cậy cuối cùng phải dừng ở một căn cứ ban đầu được thiết lập và bảo vệ theo cơ chế khác. Căn cứ đó là **trust anchor** hoặc nằm trong một **root of trust** tùy ngữ cảnh.

> **Bất biến:** Không được để một nguồn dữ liệu chưa được xác minh tự chọn và cấp quyền cho chính khóa, chính sách hoặc danh tính dùng để xác minh nó.

Điều này liên quan trực tiếp đến mục tiêu module: phân định ranh giới tin cậy, giảm bề mặt tấn công, giữ mặc định an toàn và xem xét quyết định kiến trúc trước khi triển khai.

## 2. Các khái niệm dễ nhầm lẫn

| Thuật ngữ | Ý nghĩa chính | Ví dụ | Không nên suy diễn |
|---|---|---|---|
| **Trust anchor** | Đối tượng/khóa hoặc thông tin được cấu hình **tin trực tiếp** để bắt đầu xác minh chuỗi | Root CA được tin cậy trong trust store; public key phát hành firmware được cài sẵn | “Mọi chữ ký có liên quan đều được phép làm mọi việc” |
| **Root of trust (RoT)** | Thành phần hoặc tập năng lực nền tảng được giả định tin cậy ban đầu cho một chức năng bảo mật | ROM cố định xác minh bootloader; phần cứng bảo vệ khóa và phép đo khởi động | “Hễ có TPM/HSM là mọi chính sách an toàn” |
| **Root CA** | CA cấp cao trong mô hình PKI, có thể được dùng làm trust anchor | Root certificate/public key trong kho CA hệ điều hành | “Bất kỳ cert tự ký nào cũng là root được tin cậy” |
| **Intermediate CA** | CA có quyền phát hành trong phạm vi delegation được cấp | CA cấp chứng chỉ server cho tổ chức | “Intermediate được ký thì tự có quyền không giới hạn” |
| **Self-signed certificate** | Chứng chỉ được ký bằng khóa tương ứng với chính nó | Root certificate; chứng chỉ thử nghiệm | “Tự ký tự động được tin cậy” |
| **Hardware-backed key** | Khóa được bảo vệ/sử dụng thông qua phần cứng phù hợp | HSM, secure element, TPM key | “Không export được thì không thể bị lạm dụng chức năng ký/giải mã” |
| **Trust store** | Tập trust anchor và quy tắc tin cậy được phân phối cho verifier | Kho CA của OS/browser, tập public key update | “Trust store không cần quản lý phiên bản hay quyền sửa” |
| **Chain of trust** | Chuỗi bước xác minh/dẫn xuất niềm tin từ anchor theo quy tắc | Root CA → intermediate → leaf; boot ROM → bootloader → OS | “Có một chữ ký bất kỳ là đủ” |
| **Key hierarchy** | Quan hệ khóa dùng để bảo vệ hoặc dẫn xuất khóa khác | KEK bọc DEK; root key bảo vệ key cấp dưới | “Phân cấp mã hóa là cùng một thứ với phân cấp cấp quyền” |

**Phân biệt quan trọng:** trust anchor là điểm neo **trong một mô hình xác minh**. Root of trust có thể là **cơ chế nền tảng** gồm mã, khóa, phần cứng và trạng thái bất biến hoặc được bảo vệ. Một root public key lưu trong firmware có thể đồng thời là trust anchor của quy trình cập nhật firmware và là thành phần của root of trust cho Secure Boot. Nhưng hai khái niệm không luôn đồng nhất.

### 2.1. “Root” không luôn có nghĩa tin cậy hơn trong mọi tình huống

Một khóa gốc mã hóa dữ liệu (root KEK) có thể có vai trò rất cao trong key hierarchy; nó không nhất thiết là trust anchor cho việc xác minh nguồn gốc phần mềm. Một tài khoản `root` của OS có nhiều quyền vận hành nhưng không mặc nhiên là chứng cứ mật mã rằng firmware vừa khởi động là hợp lệ.

Tên gọi “root” phải đi kèm câu hỏi: **root cho mục đích bảo mật nào, dựa trên giả định nào và có quyền tới đâu?**

### 2.2. Trust anchor là giả định, không phải bằng chứng tuyệt đối

Một verifier tin vào public key vì key đó được đưa vào thiết bị, image, hệ điều hành hoặc cấu hình qua **quy trình bootstrap có thẩm quyền**. Nó không thể lấy mọi giả định ban đầu chỉ từ chính thứ cần được xác minh.

Khi trust store bị thay trái phép, verifier có thể chấp nhận những chuỗi chữ ký do attacker tạo, dù thuật toán mật mã vẫn hoạt động chính xác. Vì vậy cần bảo vệ **phân phối, lưu trữ, thay đổi và khả năng phục hồi trust anchor**.

## 3. Trust bootstrap: giải bài toán “ai xác minh người xác minh?”

Xét một hệ thống tự cập nhật ứng dụng. Trước lần cập nhật đầu tiên, verifier phải có **một public verification key hoặc một anchor tương ứng** đã được cài đặt qua kênh đáng tin cậy. Bản cập nhật có thể mang chữ ký kiểm chứng bởi khóa đó. Nếu bản cập nhật được phép **tự thay trust anchor**, phải có chính sách rotation được ký/ủy quyền bằng anchor đang tin cậy hoặc một cơ chế phục hồi độc lập.

```mermaid
flowchart TD
    B["Bootstrap tin cậy: image / ROM / trust-store"] --> A["Trust anchor đã được bảo vệ"]
    U["Gói cập nhật không tin cậy"] --> V["Verifier"]
    A --> V
    V --> C{"Chữ ký, scope, version, policy hợp lệ?"}
    C -- "Không" --> X["Từ chối, không thực thi"]
    C -- "Có" --> D["Áp dụng nội dung theo quyền và điều kiện"]
    D --> L["Audit và cập nhật trạng thái chống rollback"]
```

Điểm mạnh của mô hình:

1. Khóa được **pin/configure từ nguồn tin cậy trước**; key ID do gói gửi chỉ chọn một entry đã được tin, không tạo anchor mới.
2. Verifier tách **xác minh nguồn gốc/tính toàn vẹn** khỏi **ủy quyền thực thi nội dung**.
3. Trạng thái phiên bản không được lấy từ một trường do gói không tin cậy tự đề xuất.
4. Phần phát hành và phần thực thi có quyền riêng; attacker ở một bước không tự sửa luật của bước khác.
5. Khi lỗi xác minh, không fallback sang “cho chạy nếu tải từ mạng nội bộ”.

### 3.1. Các đường bootstrap thường gặp

| Môi trường | Anchor ban đầu được phân phối qua đâu? | Cần bảo vệ thêm |
|---|---|---|
| Browser/OS | Trust store và quy trình cập nhật hệ điều hành/browser | Quyền sửa trust store, tin cậy CA mở rộng, thu hồi |
| Thiết bị nhúng | Public key hoặc hash trong ROM/OTP/fuse được bảo vệ | Khả năng ghi lại, lựa chọn boot path, recovery, chống rollback |
| Container/workload | Root CA, bundle hoặc workload identity qua platform được bảo vệ | Kênh phân phối bundle, role cấp identity, mối liên hệ Pod–workload |
| Gateway xác minh config | Public key phát hành cấu hình và policy target được cài/đồng bộ an toàn | Chống giả bundle, sửa anchor và rollback |
| CI/CD kiểm tra artifact | Public key/identity policy của hệ thống ký cùng nguồn trust store | Phê duyệt release, nguồn build, quyền ký, metadata artifact |
| KMS/HSM | Root keys và policy của tenant/tổ chức trong dịch vụ quản lý khóa | IAM, quyền quản trị, audit, backup, recovery, sử dụng khóa |

Không phải mọi trust anchor đều phải “đóng cứng trong phần cứng”. Vấn đề là **mức đảm bảo của kênh bootstrap phải tương xứng với quyền mà anchor mở ra**.

## 4. Hierarchical trust: tính kế thừa có điều kiện

Một chuỗi tin cậy không phải phép cộng vô điều kiện kiểu “A tin B, B tin C, vậy C được làm mọi việc của A”.

Ví dụ PKI:

```mermaid
flowchart TD
    R["Trust anchor: Root CA trong trust store"] --> I["Intermediate CA: path/name constraints"]
    I --> S["Leaf certificate: server.example.test"]
    S --> C["TLS peer / service đang kết nối"]
    C --> P{"Hostname, usage, time, policy hợp lệ?"}
    P -- "Không" --> X["Không chấp nhận danh tính"]
    P -- "Có" --> Y["Danh tính TLS đã xác minh"]
    Y --> Z{"Được phép action/resource này?"}
    Z -- "Không" --> X
    Z -- "Có" --> A["Thực hiện operation trong scope"]
```

Một verifier đúng cần kết hợp nhiều lớp:

- **Đường ký:** chữ ký mỗi chứng chỉ trong chuỗi được xác minh bằng khóa của issuer thích hợp.
- **Kết thúc tại anchor được tin cậy:** không tự chấp nhận một root do peer gửi.
- **Ràng buộc CA:** chứng chỉ dùng để phát hành phải có khả năng CA và các giới hạn phù hợp.
- **Thời gian, mục đích sử dụng và tên đích:** leaf phải phù hợp hostname/identity, Key Usage/Extended Key Usage và trạng thái hiệu lực theo yêu cầu.
- **Constraints, algorithm policy, path length và các điều kiện liên quan:** delegation không được tự nới rộng.
- **Revocation và policy tổ chức:** mức kiểm tra phụ thuộc mô hình rủi ro, ứng dụng và khả năng của nền tảng.
- **Authorization:** một danh tính TLS hợp lệ vẫn có thể **không được quyền** đọc tenant B hoặc chỉnh IAM.

**Ví dụ phản mẫu:** một API thấy certificate đã được ký bởi một CA nội bộ và lập tức cấp `admin`. CA chỉ chứng minh một phần danh tính hoặc thuộc tính đã được phát hành; việc cấp quyền `admin` phải có chính sách riêng, đúng workload/tenant/action.

## 5. Trust anchor trong TLS/PKI

### 5.1. Trình tự xác minh một TLS peer

Khi client kết nối `https://api.example.test`, thư viện TLS đáng tin phải kiểm tra đúng endpoint. Ở mức khái niệm:

1. Thiết lập kết nối và nhận certificate chain từ peer.
2. Xây và xác minh path tới anchor **có sẵn trong trust store được phép**.
3. Kiểm tra certificate, thuật toán, ràng buộc phát hành, thời hạn và các điều kiện thư viện/chính sách áp dụng.
4. Xác minh server identity theo hostname hoặc service identity **mong đợi**, không theo một tên do peer tự khai.
5. Kiểm tra các chính sách bổ sung như revocation, yêu cầu về CT hay pinning nếu ứng dụng thực sự quy định.
6. Chỉ sau đó mới sử dụng kênh bảo mật để gửi credential hoặc dữ liệu nhạy cảm.
7. Tại tầng API, tiếp tục kiểm tra **authorization** trên action/resource/tenant.

Không tự viết code xác minh X.509 nếu có thư viện TLS đã được kiểm chứng. Phần lớn sai sót thực tế xảy ra khi ứng dụng tắt hostname verification, chấp nhận mọi cert hoặc thay trust store từ nguồn không đáng tin.

### 5.2. Root CA không nhất thiết được gửi bởi server

Peer có thể gửi leaf và intermediate để giúp xây path. Trust anchor quyết định cuối phải là **anchor mà client đã cấu hình tin cậy**. Chứng chỉ root xuất hiện trong handshake không khiến nó đáng tin.

### 5.3. Trust store quá rộng

Kho CA hệ thống phù hợp cho nhiều kết nối web công khai. Nhưng một dịch vụ chỉ cần xác minh **một nguồn phát hành cấu hình nội bộ** có thể không muốn tin tất cả các CA công khai. Cân nhắc trust store giới hạn theo mục đích hoặc mô hình danh tính workload nội bộ, với quy trình rotation được thiết kế.

Nếu dùng pinning với một key cố định, phải cân bằng: giảm một số rủi ro CA ngoài phạm vi nhưng tăng nguy cơ ngừng dịch vụ khi khóa bị đổi/mất. Nên có **cơ chế thay pin/anchor an toàn**, không đưa ra hướng dẫn “tắt kiểm tra TLS tạm thời” khi gặp sự cố.

### 5.4. Certificate Transparency và revocation

Certificate Transparency giúp **phát hiện và kiểm toán** việc phát hành certificate trong hệ sinh thái phù hợp; nó không thay chain/hostname validation hay cấp quyền ứng dụng. Revocation cũng có giới hạn thực tế về tính sẵn sàng, độ trễ, khả năng truy cập trạng thái và cách client xử lý khi kiểm tra thất bại.

Không tuyên bố “certificate còn hạn là chắc chắn an toàn”. Cần xác định threat model, yêu cầu thu hồi và chính sách xử lý khi không thể biết trạng thái.

## 6. Root of trust phần cứng: Secure Boot và measured boot

Một số hệ thống cần niềm tin ngay từ khi thiết bị khởi động, trước khi có OS và TLS.

### 6.1. Secure Boot: xác minh trước khi cho chạy

Mô hình đơn giản:

```mermaid
flowchart LR
    ROM["ROM / nền tảng tin cậy ban đầu"] --> BL["Xác minh bootloader"]
    BL --> FW["Xác minh firmware / OS loader"]
    FW --> OS["Khởi động thành phần tiếp theo"]
    OS --> AP["Application / workload"]
```

Trong secure/verified boot, một thành phần tin cậy ban đầu kiểm tra chữ ký hoặc điều kiện ủy quyền của thành phần kế tiếp theo chính sách nền tảng. Nếu xác minh không thành công, thiết bị phải có một hành vi **đã xác định an toàn**: dừng, vào recovery được bảo vệ, hoặc dùng image dự phòng được xác minh. Không nên cho người dùng tùy ý “boot anyway” đối với môi trường có dữ liệu/khóa nhạy cảm nếu điều đó phá yêu cầu tin cậy.

**Lưu ý:** các nền tảng có cách triển khai khác nhau. Một chuỗi có Secure Boot không bảo đảm ứng dụng sau khi khởi động không có lỗ hổng, không chống mọi tấn công vật lý, và không thay phân quyền runtime.

### 6.2. Measured boot: đo và ghi nhận, không nhất thiết chặn

**Measured boot** đo hash/trạng thái của các thành phần khởi động và có thể ghi vào thanh ghi được bảo vệ như TPM PCR. Phép đo là **bằng chứng về những gì đã xảy ra** theo mô hình nền tảng; tự nó không đồng nghĩa đã **ngăn** mọi thành phần lạ chạy.

Sự khác nhau:

| Thuộc tính | Secure/verified boot | Measured boot |
|---|---|---|
| Mục tiêu trực tiếp | Thực thi chỉ thành phần được chính sách cho phép | Ghi nhận/attest trạng thái thành phần khởi động |
| Hành vi khi không phù hợp | Có thể chặn hoặc chuyển recovery theo policy | Có thể tiếp tục boot nhưng tạo measurement khác |
| Căn cứ cần bảo vệ | Verifier/anchor, chính sách cập nhật, đường khởi động | Root of trust for measurement, log/PCR, key attestation |
| Lợi ích | Giảm nguy cơ boot code không được phép | Tạo dữ liệu cho verifier đánh giá độ tin cậy của máy |
| Giới hạn | Không chứng minh runtime không bị khai thác | Measurement không tự là quyết định authorization |

### 6.3. Remote attestation cần người kiểm chứng độc lập

Nếu một máy gửi attestation cho dịch vụ điều khiển, verifier cần kiểm tra:

1. **Nguồn chứng thực:** chứng chỉ/khóa attestation và chuỗi liên quan tới anchor đáng tin.
2. **Freshness:** nonce/challenge và chống replay, không chỉ chấp nhận log cũ.
3. **Measurement:** PCR/event log hoặc claims khớp baseline/phần mềm được cho phép.
4. **Binding:** kết quả gắn đúng thiết bị, môi trường, workload hoặc khóa phiên đang xin quyền.
5. **Policy:** attestation hợp lệ **không tự cấp quyền đọc mọi dữ liệu**; xác minh scope và yêu cầu hiện tại.
6. **Revocation/update:** firmware có lỗ hổng hoặc measurement baseline thay đổi được xử lý theo quy trình.

Không có một hash “tốt” duy nhất cho mọi phiên bản. Baseline phải được quản lý, ký/duyệt và cập nhật phù hợp sau bản vá hợp lệ. Nếu baseline sai, hệ thống có thể chặn bản vá an toàn hoặc tin nhầm image cũ.

## 7. Trust anchor trong danh tính workload

Trong kiến trúc service-to-service, các workload có thể dùng chứng chỉ ngắn hạn, JWT, SPIFFE-like identity hoặc identity do nền tảng cloud cấp. Điều quan trọng là **bên cấp danh tính được tin như thế nào** và quyền có được truyền vượt phạm vi không.

Ví dụ một dịch vụ tài liệu nhận mTLS certificate của `report-worker`:

- Chain có thể xác minh tới CA nội bộ đã cấu hình.
- SAN hoặc workload identity phải khớp `report-worker` dự kiến.
- Certificate còn hạn và các điều kiện phát hành đáp ứng policy.
- Server vẫn cần xác minh `report-worker` **được phép đọc object nào**, cho tenant nào và trong thời hạn nào.
- Nếu một Pod khác lấy nhầm cùng workload identity, việc phân vùng quyền có thể thất bại dù TLS vẫn hợp lệ.

### 7.1. Hai chiều tin cậy

| Chiều | Câu hỏi |
|---|---|
| Workload → CA / identity issuer | CA có thực sự là bên được tin để phát identity cho trust domain này không? |
| Workload → service đích | Service đích đã kiểm tra đúng identity, audience/namespace và action chưa? |
| Control plane → workload | Ai được cấp và rotate certificate? Có thể giả mạo service account không? |
| Workload → data plane | Có thể dùng identity hợp lệ để đọc chéo tenant hoặc gọi admin API không? |

**mTLS kiểm tra peer và bảo vệ kênh**, nhưng không tự biến danh tính đã xác thực thành quyền thao tác. Đây là điểm kết nối hierarchical trust với **complete mediation** và **least privilege**.

### 7.2. Trust domain riêng hay chung?

Một doanh nghiệp có thể dùng một CA/workload trust domain chung trong nhiều cluster hoặc nhiều CA riêng. Chia sẻ giảm chi phí quản lý nhưng tăng **blast radius** nếu issuer/key quản trị bị chiếm. Tách trust domain giúp giới hạn khả năng nhận nhầm danh tính, nhưng thêm overhead cho federation/rotation.

Nếu cần liên thông giữa trust domains, dùng **quy tắc federation được kiểm soát**, không tự thêm CA bên ngoài vào mọi trust store rồi cho mọi workload quyền ngang nhau.

## 8. Trust anchor cho artifact, cấu hình và chuỗi cung ứng

Một nhóm triển khai có thể ký container image, manifest, model file hoặc bản cập nhật OTA. Data plane trước khi thực thi cần biết:

- **Ai được phát hành?** Khóa/identity nào được tin cậy cho loại artifact này?
- **Cái gì được ký?** Chữ ký gắn với bytes/digest của artifact, metadata và mục tiêu cụ thể nào?
- **Cho phép triển khai ở đâu?** Production hay staging, namespace, service, tenant nào?
- **Phiên bản nào?** Bản mới hơn có bị rollback về bản dễ bị tấn công không?
- **Ai được duyệt?** Khóa kỹ thuật dùng ký có đủ thẩm quyền phát hành production không?
- **Có thể thu hồi?** Nếu signing key bị lộ, verifier xử lý artifact cũ và đường cập nhật anchor thế nào?

### 8.1. Ký số không tự chứng minh an toàn nội dung

Một container image có chữ ký hợp lệ có thể vẫn chứa lỗ hổng. Chữ ký xác minh **nguồn gốc/tính toàn vẹn theo mô hình ký**, không chứng minh image đã được review, có SBOM đúng hoặc không có malware. Muốn ràng buộc quy trình build/release, có thể dùng policy đối với provenance/attestation và nguồn artifact, nhưng vẫn phải xác minh **identity, claims, digest và policy phát hành**.

### 8.2. Chống nhầm loại chữ ký

Không nên chấp nhận public key ký tài liệu thử nghiệm như khóa phát hành firmware production chỉ vì đều là Ed25519/RSA. **Key purpose và target scope** phải được ràng buộc trong policy, metadata được bảo vệ và cấu hình verifier.

### 8.3. Không tin metadata phát cùng gói nếu chưa xác minh

Một gói phát hành có thể chứa `key_id`, `signature` và `payload`. `key_id` chỉ là **gợi ý chọn trong tập anchor đã cấu hình**, không được là URL tải public key mà verifier tự tin ngay.

Nếu một manifest tự đính kèm `root_certificate` và code chấp nhận certificate đó làm root, attacker có thể ký manifest giả hoàn toàn hợp lệ theo “root” của chính mình. Đây là lỗi bootstrap nghiêm trọng.

## 9. Hierarchy trong KMS/HSM: khác với chuỗi chứng chỉ

KMS/HSM có thể giữ **KEK/master key** để bọc data encryption keys (DEK), hoặc giữ private key để ký cấu hình/token. Hai mô hình bảo mật khác nhau:

| Mô hình | Cái được bảo vệ | Quyền nhạy cảm | Rủi ro nếu cấp quá rộng |
|---|---|---|---|
| PKI chain | Nguồn gốc/identity qua chuỗi chữ ký | Issue/Sign và thay trust anchor | Phát hành identity giả được tin |
| Signing key trong HSM | Vật liệu private key và chức năng ký | `Sign`, `ManageKey`, `UpdatePolicy` | Không lấy được key nhưng ký tùy ý |
| Envelope encryption | DEK được KEK bọc, dữ liệu mã hóa bằng DEK | `Decrypt`, `GenerateDataKey`, `Rewrap` | Giải mã dữ liệu ngoài tenant/purpose |
| TPM measurement/attestation | Bằng chứng trạng thái platform | Quote/attestation key, policy verifier | Báo trạng thái sai hoặc cho quyền theo claims bị hiểu nhầm |
| Release trust store | Danh sách khóa/issuer được chấp nhận | Thêm/bỏ anchor, cấp quyền phát hành | Một nguồn ít tin cậy thành người phát hành production |

**Một KEK gốc không tự là trust anchor xác minh code**. Nếu hệ thống dùng HSM để ký firmware hoặc phát hành certificate, quyền ký/cấp phát mới liên quan trực tiếp tới chuỗi tin cậy phần mềm.

### 9.1. Private key không export được vẫn có thể bị lợi dụng

Giả sử HSM giữ private signing key và chỉ cung cấp API `Sign`. Nếu worker xử lý dữ liệu chưa tin cậy có `Sign` trên mọi nội dung, kẻ tấn công chiếm worker có thể yêu cầu chữ ký hợp lệ trên payload độc hại.

Cần kiểm soát **ai được yêu cầu ký cái gì**, có workflow duyệt, scope, rate, audit và chống ký sai loại dữ liệu. Không để một hàm `sign_anything(payload)` trở thành đường vòng policy chỉ vì private key an toàn trong HSM.

### 9.2. Root key bị lộ cần phân tích riêng

Một root signing key bị lộ có thể làm giả chuỗi chứng nhận hoặc artifact thuộc phạm vi được tin, ảnh hưởng khó khắc phục hơn lộ một service token đơn lẻ. Ngược lại, mất key giải mã gốc có thể khiến dữ liệu và backup **không thể khôi phục**.

Vì vậy các kế hoạch incident, backup, rotation và recovery không nên gộp tất cả “root keys” vào một thủ tục chung.

## 10. Threat modeling theo chuỗi tin cậy

Hãy giả định từng điểm trong chuỗi bị chiếm và mô tả tác động tối đa:

| Điểm yếu | Khả năng attacker có | Hệ quả nếu thiếu kiểm soát | Kiểm soát |
|---|---|---|---|
| Trust store có thể sửa bởi app không đặc quyền | Thêm CA/key mới | Chấp nhận TLS/config/artifact giả | ACL, secure update, review, integrity của trust store |
| Root signing key bị lộ | Ký bản phát hành giả | Giả mạo nhiều thành phần cấp dưới | Bảo vệ key, tách nhiệm vụ, revocation, recovery anchor |
| Intermediate CA bị cấp sai scope | Phát cert ngoài miền hợp lệ | Giả identity hệ thống khác | Path/name constraints, key usage, policy phát hành |
| Public key lấy từ manifest | Chọn cả nội dung và verifier | Mọi manifest giả đều có thể “được ký hợp lệ” | Pin/distribute anchor độc lập |
| Verifier bỏ kiểm tra audience | Dùng token/bundle của app A cho app B | Confused deputy, nâng quyền | Kiểm tra target, tenant, purpose, environment |
| Chỉ kiểm tra chữ ký, không revision | Replay image có lỗ hổng cũ | Rollback chống chính sách mới | Monotonic revision/epoch bền vững |
| Thu hồi không tới data plane | Tiếp tục dùng cert/key đã bị thu hồi | Quyền cũ tồn tại quá lâu | TTL, invalidation, revoke SLA, fallback an toàn |
| Bootstrap credential dùng chung | Chiếm một service → sửa trust ở mọi nơi | Blast radius toàn nền tảng | Identity và trust domain riêng, JIT và SoD |
| TPM đo boot nhưng verifier bỏ qua nonce | Replay attestation tốt từ trước | Cấp quyền cho máy ở trạng thái xấu | Challenge freshness, measurement policy |
| Một signing service không kiểm tra nội dung | Ký artifact không được duyệt | Lạm dụng chữ ký hợp lệ | Publish policy, approval và audit ngoài HSM |
| Đồng hồ hoặc version state có thể sửa | Cho dùng config hết hạn hoặc cũ | Bypass thu hồi/policy | Bảo vệ time source, anti-rollback state và recovery |

### 10.1. Một chuỗi tấn công mẫu

```mermaid
flowchart LR
    W["Chiếm một worker ít quyền"] --> S{"Có secret quản trị / quyền Sign?"}
    S -- "Có" --> K["Phát chữ ký hoặc policy giả"]
    K --> P["Verifier ở data plane chấp nhận"]
    P --> D["Mở route / đọc dữ liệu ngoài quyền"]
    S -- "Không" --> F["Giới hạn trong scope của worker"]
    F --> A["Audit, thu hồi identity, phục hồi"]
```

Cắt chuỗi ở nhiều điểm:

- Worker không giữ credential quản trị trust store, release key hay policy.
- Signing service kiểm soát scope/approval của từng thao tác ký.
- Data plane kiểm tra chữ ký **và** target, policy, revision, thời hạn.
- Backend tiếp tục kiểm tra quyền dữ liệu theo đối tượng.
- Audit và thu hồi không nằm dưới quyền chỉnh sửa của cùng attacker.

**Phòng vệ chiều sâu** không nhất thiết làm root key “không thể lộ”, nhưng giảm tác động của việc một thành phần yếu bị chiếm.

## 11. Quy trình cấp phát và bảo vệ trust anchor

### 11.1. Xác định chủ sở hữu và mục đích

Mỗi anchor nên có metadata vận hành rõ:

- Mục đích: TLS CA, workload CA, signing config, firmware boot hay artifact release.
- Trust domain: tổ chức, môi trường, sản phẩm, khu vực, tenant hoặc nhóm thiết bị.
- Phạm vi đối tượng: service/host/audience nào, hành động nào được phép.
- Nơi cài đặt verifier và phương thức cấp phát/rotate.
- Người/role được quyền thay anchor và quy trình phê duyệt.
- Version, thời hạn, fingerprint/key ID và audit thích hợp.
- Điều kiện thu hồi, phương án khôi phục và thời gian hoàn thành cho phép.

### 11.2. Giảm tối thiểu số anchor và phạm vi mỗi anchor

Ít anchor hơn có thể đơn giản hóa review, nhưng **một root chung cho mọi mục đích** cũng tăng blast radius. Cần cân bằng:

- Không thêm CA công khai hoặc signer nội bộ không cần thiết.
- Không dùng cùng trust root của staging làm nguồn tin cậy production.
- Không trao một signing key quyền phát cả firmware, policy IAM và report khi không có yêu cầu.
- Không để mọi tenant đều có quyền sửa trust store của nền tảng.
- Khi cần federation, ánh xạ rõ identity và trust domain được chấp nhận.

### 11.3. Thiết lập trust anchor qua kênh độc lập

Một số lựa chọn:

- Burn/pin root key hash trong ROM hoặc phần cứng được bảo vệ.
- Phân phối cùng image hệ điều hành/ứng dụng được ký và triển khai bằng pipeline đáng tin.
- Cấp trust bundle qua dịch vụ quản lý cấu hình đã được bootstrap và có cơ chế kiểm tra độc lập.
- Thiết lập quản trị thủ công qua quy trình có đối chiếu fingerprint độc lập khi hoàn cảnh phù hợp.

Không nên tải `root.pem` qua HTTP từ một URL do đối tác cung cấp rồi thêm ngay vào trust store sản xuất **chỉ vì tên file là root**.

## 12. Ví dụ Python: xác minh manifest dựa trên anchor đã cài

Ví dụ dùng Ed25519 từ thư viện `cryptography` để minh họa **xác minh chữ ký trên bytes chính xác**, sau đó kiểm tra signer, environment, service, revision, thời hạn và digest artifact. Đây là ví dụ **bộ xác minh nhỏ**, không tự thay thế hệ thống quản lý key/PKI/CI đầy đủ.

Các giả định:

1. Public key nằm trong `trusted_keys` **được cấp từ cấu hình tin cậy**, không nhận từ manifest.
2. `allowed_signers` là policy server-side ánh xạ target/environment tới tập key ID có quyền phát hành.
3. `last_revision` được nạp từ trạng thái chống rollback **được bảo vệ bền vững**.
4. `artifact_bytes` là bytes thật chuẩn bị dùng, không phải digest do caller tự khai.
5. Signer ký **chính xác payload bytes** lưu dưới dạng Base64 trong envelope.
6. Trước khi thực sự chạy artifact, lớp tiếp theo còn phải kiểm tra schema/nội dung và các bất biến nghiệp vụ.

```python
import base64
import binascii
import hashlib
import json
import hmac
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


def _strict_json_object(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError("Duplicate JSON field")
        result[name] = value
    return result


def _decode_b64(value, limit):
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError("Invalid input size")
    return base64.b64decode(value, validate=True)


def may_accept_release(
    envelope: dict,
    artifact_bytes: bytes,
    *,
    trusted_keys: dict[str, bytes],
    allowed_signers: dict[tuple[str, str], frozenset[str]],
    revoked_keys: frozenset[str],
    expected_target: str,
    expected_environment: str,
    last_revision: int,
    now_epoch: int,
) -> bool:
    # Các tham số policy, state và trust anchor phải được lấy từ nguồn
    # có thẩm quyền, không phải request của bên gửi artifact.
    try:
        if not isinstance(envelope, dict):
            return False
        key_id = envelope["key_id"]
        if not isinstance(key_id, str) or len(key_id) > 128:
            return False
        if key_id in revoked_keys or key_id not in trusted_keys:
            return False

        payload_bytes = _decode_b64(envelope["payload_b64"], 44000)
        signature = _decode_b64(envelope["signature_b64"], 256)
        if len(payload_bytes) > 32000 or len(signature) != 64:
            return False

        # Không đọc algorithm từ envelope; policy cố định Ed25519.
        verifier = Ed25519PublicKey.from_public_bytes(trusted_keys[key_id])
        verifier.verify(signature, payload_bytes)

        payload = json.loads(
            payload_bytes.decode("utf-8"),
            object_pairs_hook=_strict_json_object,
        )
        if not isinstance(payload, dict):
            return False
        required = {
            "key_id", "target", "environment", "revision",
            "not_before", "expires_at", "artifact_sha256",
        }
        if set(payload) != required:
            return False
        if payload["key_id"] != key_id:
            return False
        if payload["target"] != expected_target:
            return False
        if payload["environment"] != expected_environment:
            return False
        if key_id not in allowed_signers.get(
            (expected_target, expected_environment), frozenset()
        ):
            return False
        if type(payload["revision"]) is not int:
            return False
        if type(payload["not_before"]) is not int:
            return False
        if type(payload["expires_at"]) is not int:
            return False
        if payload["revision"] <= last_revision:
            return False
        if not (payload["not_before"] <= now_epoch < payload["expires_at"]):
            return False
        if payload["expires_at"] - payload["not_before"] > 3600:
            return False

        actual_digest = hashlib.sha256(artifact_bytes).hexdigest()
        if not isinstance(payload["artifact_sha256"], str):
            return False
        return hmac.compare_digest(
            actual_digest, payload["artifact_sha256"]
        )
    except (
        KeyError, ValueError, TypeError, UnicodeError,
        binascii.Error, InvalidSignature,
    ):
        return False
```

**Điểm bảo mật quan trọng:**

- `key_id` của envelope chỉ chọn một public key **đã tin**; thêm key khác vào envelope không làm key đó được tin.
- Thuật toán xác minh không được lấy từ `alg` do attacker tự chọn; giảm lỗi algorithm confusion.
- Kiểm tra **bytes đã được ký** trước khi diễn giải metadata thành quyết định cấp quyền.
- Trường trùng tên trong JSON bị từ chối để tránh các bộ parse khác nhau hiểu khác nhau.
- Một signer hợp lệ chỉ được phát cho `target + environment` mà **policy phía verifier** cho phép.
- Artifact thực tế phải có digest khớp metadata đã ký; ký metadata mà không ràng buộc artifact là chưa đủ.
- `revision` và `last_revision` là kiểm tra chống rollback; **lưu trạng thái sau apply phải có cơ chế nguyên tử/bền vững**, chưa có trong ví dụ.
- `revoked_keys` là trạng thái thu hồi phải được phân phối và bảo vệ, chứ không thể cho bên gửi bundle tự khai.
- `now_epoch` phải từ nguồn thời gian đáng tin đủ mức cho hệ thống.
- Không có nhánh `allow_all_on_error`.

### 12.1. Test minh họa chữ ký thật, scope và downgrade

Đoạn dưới đây là **kiểm thử mẫu** khi cài thư viện `cryptography`, không khẳng định các test đã được chạy. Khóa riêng được tạo trong test và không dành cho production.

```python
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat


def example_release():
    signer = Ed25519PrivateKey.generate()
    trusted = signer.public_key().public_bytes(
        Encoding.Raw, PublicFormat.Raw
    )
    artifact = b"reviewed-artifact-fixture"
    now = 1800000000
    body = {
        "key_id": "release-prod-1",
        "target": "payments-gateway",
        "environment": "production",
        "revision": 42,
        "not_before": now - 60,
        "expires_at": now + 600,
        "artifact_sha256": hashlib.sha256(artifact).hexdigest(),
    }
    payload_bytes = json.dumps(
        body, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    envelope = {
        "key_id": "release-prod-1",
        "payload_b64": base64.b64encode(payload_bytes).decode("ascii"),
        "signature_b64": base64.b64encode(
            signer.sign(payload_bytes)
        ).decode("ascii"),
    }
    return envelope, artifact, trusted, now


def verify(envelope, artifact, trusted, now, **overrides):
    args = {
        "trusted_keys": {"release-prod-1": trusted},
        "allowed_signers": {
            ("payments-gateway", "production"):
                frozenset({"release-prod-1"})
        },
        "revoked_keys": frozenset(),
        "expected_target": "payments-gateway",
        "expected_environment": "production",
        "last_revision": 41,
        "now_epoch": now,
    }
    args.update(overrides)
    return may_accept_release(envelope, artifact, **args)


def test_valid_release():
    envelope, artifact, trusted, now = example_release()
    assert verify(envelope, artifact, trusted, now)


def test_tampered_artifact_or_signature_is_rejected():
    envelope, artifact, trusted, now = example_release()
    assert not verify(envelope, b"modified-artifact", trusted, now)
    forged = dict(envelope)
    forged["signature_b64"] = base64.b64encode(b"x" * 64).decode("ascii")
    assert not verify(forged, artifact, trusted, now)


def test_wrong_target_and_revoked_signer_are_rejected():
    envelope, artifact, trusted, now = example_release()
    assert not verify(
        envelope, artifact, trusted, now,
        expected_target="identity-service"
    )
    assert not verify(
        envelope, artifact, trusted, now,
        revoked_keys=frozenset({"release-prod-1"})
    )


def test_replay_expiration_and_untrusted_anchor_are_rejected():
    envelope, artifact, trusted, now = example_release()
    assert not verify(
        envelope, artifact, trusted, now, last_revision=42
    )
    assert not verify(envelope, artifact, trusted, now + 3600)
    assert not verify(
        envelope, artifact, trusted, now,
        trusted_keys={"release-prod-1": b"0" * 32}
    )
```

**Giới hạn của bài thực hành:**

- Đây là verifier **một signer** với danh sách key tin cậy và chính sách ánh xạ tĩnh. Nó không tự xử lý chain X.509, threshold signatures, phân phối trust root hay TUF-style metadata.
- Cách cài đặt verifier thật phải có kiểm soát bytes/kích thước, error handling, tính bền vững và **atomic activation** của cấu hình/artifact, chính sách phiên bản, khôi phục và lưu audit.
- Không dùng `last_revision` trong RAM làm bằng chứng chống rollback qua restart. Phải bảo vệ state khỏi rollback ở mức phù hợp threat model và xử lý migration/recovery.
- Signer có quyền ký không chứng minh nội dung an toàn; **release approval** và policy thực thi phải được cưỡng chế riêng.
- Unit test thành công không chứng minh rằng image thực tế có đúng trust store, IAM, secret mount hoặc quyền sửa trust anchor. Cần integration/runtime test.
- Mã trên chỉ có mục đích giảng giải: không triển khai hệ thống phát hành production nếu thiếu review mật mã, vòng đời khóa, quy trình khôi phục và kiểm thử thực tế.

## 13. Rotation trust anchor: rủi ro lớn hơn đổi service token

Thay trust anchor ảnh hưởng đến **những gì toàn hệ thống sẽ chấp nhận trong tương lai**. Nếu chỉ đưa key mới vào payload do key mới ký rồi yêu cầu verifier tin ngay, quy trình trở thành **tự cấp quyền**.

### 13.1. Mẫu chuyển đổi hai giai đoạn

Giả sử verifier hiện chỉ tin `root-A`, cần chuyển sang `root-B`:

1. **Chuẩn bị:** tạo `root-B` bằng kênh quản lý khóa phù hợp, phân quyền mục đích, xác minh quyền ký/đọc và kế hoạch recovery.
2. **Phê duyệt:** cập nhật trust policy/bundle **bằng quy trình đang tin cậy**, ví dụ bản cập nhật trust store được ký/duyệt bởi `root-A` theo chính sách.
3. **Phân phối:** verifier nhận và xác minh bundle đưa `root-B` vào tập cho phép, gắn phạm vi và version.
4. **Giai đoạn chuyển tiếp:** phát hành nội dung bằng key được phép trong khoảng thời gian xác định; giám sát các verifier đã cập nhật.
5. **Khóa đường cũ:** ngừng phát bằng `root-A`, thu hồi quyền và loại anchor cũ theo lịch sau khi bảo đảm không làm mất khả năng cập nhật thiết bị chưa nâng cấp.
6. **Xác minh:** thử rollback, cold start, failover, client offline và trường hợp một trong hai key bị thu hồi.

Không phải lúc nào cũng được phép chạy song song hai anchor. Nếu `root-A` đã bị chiếm, cơ chế “tin cả A và B vô thời hạn” là nguy hiểm. Có thể cần kênh phục hồi độc lập hoặc cơ chế cập nhật đặc biệt đã chuẩn bị trước khi sự cố xảy ra.

### 13.2. Không mất quyền cập nhật thiết bị đang offline

Thiết bị offline lâu có thể bỏ lỡ lần thay root. Nếu thiết bị chỉ tin `root-A` nhưng server đã ngừng hỗ trợ tất cả metadata ký bởi A, nó có thể không cập nhật được nữa.

Vì vậy kế hoạch rotation cần xác định:

- Thời gian hỗ trợ thiết bị/agent cũ.
- Trình tự chuyển đổi và các bước trung gian hợp lệ.
- Bản sao dự phòng/đường cập nhật offline được xác minh.
- Xử lý thiết bị không có RTC tin cậy hoặc version state bị reset.
- Điều kiện thu hồi khi root thật sự bị lộ, không chỉ hết hạn bình thường.

### 13.3. Trust anchor có thể cần duy trì khả năng đọc dữ liệu cũ?

Với certificate/root ký, mục tiêu chủ yếu là **xác minh chữ ký và delegation**. Với KEK giải mã, cần bảo đảm dữ liệu/backup cũ được giải được theo retention và quy trình rewrap. Hai loại lifecycle không được nhập nhằng.

## 14. Revocation và phản ứng khi trust anchor bị chiếm

Một leaf certificate bị lộ, intermediate CA bị lạm dụng và root anchor bị xâm phạm có phạm vi khác nhau.

| Sự cố | Phạm vi xem xét | Hành động thường cần |
|---|---|---|
| Service token bị lộ | Một identity và tài nguyên đã cấp | Thu hồi token/role, đánh giá audit, xoay credential |
| Leaf private key bị lộ | Danh tính tương ứng; các kênh dùng key | Thu hồi/đổi cert, rotate key, kiểm tra mạo danh |
| Intermediate CA key bị lộ | Tất cả certificate có thể được phát từ intermediate | Chặn/thu hồi chain liên quan, thay issuer, đánh giá trust store |
| Root CA / release root signing key bị lộ | Miền tin cậy rộng được neo bởi root | Kích hoạt kế hoạch recovery anchor, cập nhật verifier, kiểm tra artifact/identity giả |
| Hardware RoT bị lỗi hoặc bị vô hiệu | Boot/attestation của dòng thiết bị hoặc cấu hình liên quan | Kiểm chứng phạm vi thiết bị, cập nhật phần cứng/firmware/recovery theo nền tảng |
| KMS root KEK mất hoặc bị lộ | Dữ liệu/DEK và backup dưới key | Cách ly quyền, rewrap/re-encrypt khi cần, kiểm tra khả năng khôi phục |

### 14.1. Thu hồi không được chỉ dựa vào một dòng trong log

Việc ghi “root-B revoked” vào dashboard không có tác dụng nếu các verifier offline vẫn tiếp tục tin B trong nhiều ngày. Cần thiết kế **cơ chế phân phối thông tin thu hồi, thời gian hiệu lực, trạng thái offline, kiểm tra độ mới và fail secure**.

### 14.2. Root bị chiếm có thể ký thông tin “chính mình vẫn hợp lệ”

Khi root đã bị lộ, không thể chỉ tin mọi bản cập nhật ký bởi root đó để đưa hệ thống về trạng thái sạch. Một **kênh khôi phục tin cậy độc lập**, root dự phòng được bảo vệ trước, hoặc cơ chế recovery có xác minh ngoài băng có thể cần thiết.

Vì vậy recovery chính là một **quyết định kiến trúc từ trước**, không nên tạo bằng cách tắt xác minh chữ ký trong tình huống khẩn cấp.

## 15. Fail secure khi chuỗi tin cậy bị đứt

| Lỗi | Hành vi nguy hiểm | Lựa chọn an toàn |
|---|---|---|
| Không tìm thấy trust anchor | Tự chấp nhận certificate/root trong payload | Từ chối xác minh, cảnh báo/cung cấp quy trình bootstrap có kiểm soát |
| Chữ ký không hợp lệ | Coi nội dung là “nội bộ nên được tin” | Không áp dụng config/artifact/credential |
| Root key đang bị thu hồi | Cho dùng vì certificate/manifest chưa hết hạn | Áp dụng chính sách revoke có thẩm quyền, giới hạn tiếp tục sử dụng |
| Certificate không khớp hostname/audience | Bỏ kiểm tra tên để kết nối thành công | Từ chối, sửa cấu hình endpoint/certificate |
| Bundle có revision cũ | Rollback thẳng về policy yếu hơn để cứu hệ thống | Phát revision mới theo quy trình rollback đã duyệt |
| Không truy cập được nguồn revocation | Vô hạn chấp nhận trạng thái cũ | Áp dụng chính sách độ mới/availability đã định cho từng loại tác vụ |
| Đồng hồ thiết bị không đáng tin | Bỏ hết hạn chứng chỉ/metadata | Dùng nguồn thời gian có đảm bảo hoặc chế độ phục hồi giới hạn |
| HSM/KMS timeout | Fallback sang key mặc định hoặc private key chia sẻ | Dừng phép ký/giải mã nhạy cảm; retry có giới hạn |
| Trust store bị hỏng | Tải một root bất kỳ từ Internet | Khôi phục từ nguồn tin cậy/bản sao có kiểm chứng |
| Rotation một phần | Bật “skip signature” cho các node chưa cập nhật | Chuyển đổi có kiểm soát, hỗ trợ giai đoạn cần thiết |

**Fail secure** không đồng nghĩa **mọi hệ thống phải ngừng tuyệt đối** khi control plane mất mạng. Một data plane có thể tiếp tục dùng **cấu hình last-known-good đã xác minh** trong thời hạn và phạm vi được phép; nhưng nó không được lấy lỗi xác minh làm quyền mở thêm route hoặc cấp quyền mới. Với revoke khẩn cấp, cần định nghĩa yêu cầu độ mới cụ thể.

## 16. Chống “đi vòng” trust anchor qua quản trị và CI/CD

Ngay cả khi verifier viết đúng, một đường quản trị có thể làm hỏng mô hình:

- Kỹ sư tự thêm CA vào trust store production không qua review.
- Operator đặt `VERIFY_SIGNATURE=false` trong biến môi trường.
- Pipeline có quyền thay signer policy, build artifact và tự duyệt deploy.
- Script bảo trì sửa trực tiếp `last_revision` trong DB để chạy bản cũ.
- Data-plane worker giữ khóa ký release vì “tiện debug”.
- Một người vừa có quyền sửa policy signer, vừa có quyền xóa audit.
- Endpoint `/internal/trust/bootstrap` nhận public key tùy ý khi gọi từ mạng riêng.

Đây là các đường **non-bypassability** cần đánh giá. Một system có chain-of-trust về lý thuyết nhưng ai cũng có thể tắt verifier khi khó vận hành **không đạt** yêu cầu bảo vệ.

### Biện pháp kiến trúc

1. **Tách identity:** signer, policy administrator, publisher, verifier và worker có credential/role riêng.
2. **Tách quyền:** quyền sử dụng key, cấp quyền cho signer, cập nhật trust store, thay phiên bản và xóa audit không mặc nhiên gộp.
3. **Protected release:** artifact được review/phê duyệt theo chính sách, hash được liên kết với metadata ký.
4. **Chặn bypass flags:** trong production không có cấu hình cho caller thường quy bỏ chain validation.
5. **Trust anchor immutable hoặc tamper-resistant khi thích hợp:** quyền sửa anchor phải được kiểm soát độc lập với workload xử lý dữ liệu.
6. **Audit và cảnh báo:** thay root, giảm revision, cấp `Sign`, bật recovery và thêm trust domain đều là sự kiện quan trọng.
7. **Kiểm thử runtime:** verifier có sử dụng key policy thật, state chống rollback thật và IAM thực tế không?
8. **Break-glass:** ngoại lệ phải có scope, thời hạn, danh tính, approval/audit và kênh phục hồi đã xác định, không là mật khẩu root dùng chung.

## 17. Ma trận kiểm thử T01–T26

| ID | Tình huống | Bất biến cần chứng minh |
|---|---|---|
| T01 | Gói ký đúng bằng signer production được phép | Xác minh và kiểm tra target/version trước khi áp dụng |
| T02 | Gói tự đính kèm public key attacker | Không trở thành anchor mới; bị từ chối |
| T03 | Một chứng chỉ tự ký không có trong trust store | Không được tin chỉ vì self-signed |
| T04 | Chuỗi TLS ký hợp lệ nhưng hostname không khớp | Không chấp nhận danh tính của endpoint |
| T05 | Cert/key đúng chain nhưng sai usage hoặc audience | Không dùng cho mục đích không được cấp |
| T06 | Intermediate phát cert ngoài name/path constraints | Verifier từ chối chain không hợp lệ |
| T07 | Staging signer ký artifact dành cho production | Không triển khai sai môi trường |
| T08 | Release signer được tin nhưng không có quyền trên target cụ thể | Policy verifier từ chối phát hành vượt scope |
| T09 | Manifest hoặc artifact bị sửa sau khi ký | Digest/chữ ký không hợp lệ; không side effect |
| T10 | Payload có JSON field trùng, field lạ hoặc quá lớn | Parser/schema bảo vệ; không chấp nhận không rõ nghĩa |
| T11 | Chữ ký báo thuật toán yếu/khác trong envelope | Không thể đổi thuật toán xác minh bằng dữ liệu bên gửi |
| T12 | Phát lại bundle revision cũ hơn | Chặn rollback dù chữ ký còn đúng |
| T13 | Verifier restart sau khi áp dụng revision mới | State chống rollback vẫn có hiệu lực |
| T14 | Gói hợp lệ nhưng hết hạn/chưa đến thời hạn | Bị từ chối theo policy thời gian |
| T15 | Khóa ký trong danh sách thu hồi | Không thể phát hành nội dung mới theo chính sách |
| T16 | Thu hồi quyền leaf nhưng session/token cũ còn tồn tại | Không vượt thời gian thu hồi cho phép |
| T17 | Workload bình thường thử thay root trust store | IAM/ACL/admission từ chối |
| T18 | Worker thử gọi HSM `Sign` bằng key release | Không có quyền hoặc không vượt policy ký |
| T19 | Data plane có cert hợp lệ nhưng cố sửa control policy | Không biến identity thành quyền quản trị |
| T20 | TPM quote không có nonce hoặc nonce cũ | Không chấp nhận attestation replay |
| T21 | Measurement khác baseline cho workload nhạy cảm | Không cấp quyền dựa trên trạng thái chưa được duyệt |
| T22 | Firmware/bootloader không hợp lệ | Boot policy chặn hoặc vào recovery được bảo vệ |
| T23 | Root rotation A → B có verifier offline | Có kế hoạch nâng cấp/khôi phục không cần tắt xác minh |
| T24 | Root A bị lộ ngay khi đang trong giai đoạn chuyển đổi | Kế hoạch revoke/recovery không tiếp tục tin A vô hạn |
| T25 | Hỏng trust store/KMS/control plane | Fail secure và chế độ hạn chế theo quy định, không `allow all` |
| T26 | Rollback release hoặc break-glass | Không để lại bypass flag, credential, trust anchor tạm và state sai |

### 17.1. Kiểm tra cả bằng chứng và tác động

Một dòng log “signature verified” không đủ. Cần xem:

- **Nguồn:** verifier đã dùng trust anchor được cấp từ đâu, có thực sự nằm trong trust store đã duyệt?
- **Danh tính:** signer/CA/workload được phép cho **mục đích và target nào**?
- **Hành động:** có thay routing, cấp quyền, cập nhật DB, xuất dữ liệu hoặc triển khai artifact không?
- **Version:** sau reboot/failover/restore có nhận lại bundle cũ không?
- **Thu hồi:** thời điểm hết hiệu lực thực tế ở các node là bao lâu?
- **Audit:** có lưu actor, key ID, revision, policy version và kết quả mà không ghi secret?
- **Rollback:** các khóa, policy, flag, token và bản sao cấu hình tạm có được thu hồi đúng không?

### 17.2. Mẫu ghi kết quả thử nghiệm

```text
TEST_ID: T12
ENVIRONMENT: staging cô lập; artifact tổng hợp
TRUST_ANCHOR: khóa public release được cấp từ trust store test
ACTOR: client giả lập với bundle đã ký hợp lệ nhưng revision cũ
EXPECTED: từ chối, active revision và artifact đang chạy không đổi
OBSERVED: <điền sau khi chạy>
VERSION_STATE: <kiểm tra state sau restart>
SIDE_EFFECT: <cấu hình, DB, IAM, log>
EVIDENCE: <signature check, runtime policy, log đã lọc secret>
RESULT: <PASS/FAIL>
OWNER: <người chịu trách nhiệm>
```

Không ghi PASS khi chưa thực thi. Chỉ thử Secure Boot/TPM hoặc root rotation trên thiết bị, cloud account và môi trường được ủy quyền; không phá khóa production hay xóa dữ liệu backup để “chứng minh” recovery.

## 18. Tình huống thực hành: cập nhật gateway ở nhiều tenant

Một công ty có `edge-gateway` chạy ở nhiều khu vực. Control plane gửi policy tới từng gateway. Thiết kế ban đầu:

- Mỗi gateway tải `trust-root.pem` từ cùng URL với bundle cấu hình.
- Bundle ghi `key_id`, `revision`, `auth_mode` nhưng gateway chỉ xác minh chữ ký, không kiểm tra audience/tenant.
- Hệ thống dùng chung private signing key cho staging và production.
- Gateway lưu `last_revision` trong RAM và quên sau khi restart.
- Nếu tải root thất bại, gateway cho phép `--skip-verification` để duy trì hoạt động.
- Một `report-worker` có quyền gọi KMS `Sign` bằng key phát hành cấu hình.
- Khi nhân viên phát hiện key bị lộ, nhóm định “rotate root” bằng cách đưa key mới vào bundle **ký bằng chính key mới**.
- CI/CD có thể deploy bất kỳ bundle có chữ ký mà không kiểm tra approval.

### Phân tích rủi ro

| Vấn đề | Lỗi phân cấp tin cậy | Hướng sửa |
|---|---|---|
| Root tải từ cùng nguồn chưa xác minh | Gói không tin cậy được chọn anchor cho chính nó | Bootstrap trust root độc lập, bảo vệ update |
| Chỉ kiểm tra chữ ký | Bản hợp lệ sai target/tenant vẫn được chấp nhận | Binding target, environment, issuer, scope, version và policy |
| Dùng key staging cho production | Trust domain bị gộp | Signing key/policy tách môi trường |
| Revision chỉ trong RAM | Replay sau restart | Persistent anti-rollback state, recovery đúng |
| `--skip-verification` | Đường vận hành bypass trust chain | Cấm fail open; runbook recovery có kiểm soát |
| Worker có quyền `Sign` | Compromise dữ liệu trở thành phát hành control config | Tách workload identity, khóa/role và approval |
| Root mới tự cấp quyền bằng chữ ký mới | Không có liên kết với anchor được tin cậy trước | Rotation qua root đang tin, root dự phòng hoặc kênh recovery |
| CI chỉ nhìn chữ ký | Người giữ key có thể triển khai mọi nội dung | Release approval, target policy, provenance và audit |

### Thiết kế đề xuất

1. Cài **trust bundle ban đầu** cùng hệ thống đã kiểm chứng, không lấy trực tiếp từ payload gateway đang xác minh.
2. Tách signing key/policy cho môi trường, mục đích và phạm vi sản phẩm; tránh cấp quyền ký cho data-plane worker.
3. Bundle có target, tenant, revision/epoch, hạn hiệu lực, digest artifact và metadata đã ký.
4. Gateway xác minh **nguồn + toàn vẹn + policy cấp quyền + schema + version + bất biến** trước khi apply.
5. Lưu version state bằng phương án có thể chịu restart/rollback và kiểm chứng consistency giữa các node.
6. Quản lý rotation theo giai đoạn; có recovery độc lập nếu key ban đầu bị chiếm.
7. Backend vẫn kiểm tra quyền theo action/object/tenant; config hợp lệ không cho phép dữ liệu chéo tenant.
8. Có cảnh báo khi thấy signer mới, root thay đổi, chữ ký lỗi, bundle cũ, cơ chế recovery được kích hoạt hoặc một node bị lệch version.

### Bài tập cho người học

1. Vẽ sơ đồ trust chain từ **bootstrap image → root verification key → release metadata → artifact**. Đánh dấu nơi cần kiểm tra target và version.
2. Xác định quyền IAM tối thiểu cho `report-worker`, `release-signer`, `config-distributor` và `edge-gateway`.
3. Lập kịch bản nếu root signing key bị lộ trong khi 30% gateway đang offline. Đề xuất kế hoạch khôi phục mà không bật `skip-verification`.
4. Thiết kế chính sách phân biệt bản cập nhật staging, production và bản rollback có chủ đích.
5. Viết thêm test cho signer hợp lệ nhưng cố phát hành bundle của **tenant khác** hoặc policy tắt xác thực.

### Câu hỏi tự kiểm tra

- **Chữ ký của gói đúng có đủ để data plane áp dụng không?** Không. Cần nguồn anchor tin cậy, thẩm quyền signer, target, scope, version, validity và điều kiện an toàn.
- **Certificate tự ký có phải trust anchor?** Chỉ nếu đã được cấu hình tin cậy qua một quy trình thích hợp; tự ký không tạo niềm tin.
- **TPM đo được bản boot đã chạy thì chắc chắn boot hợp lệ?** Không. Measurement cần verifier và policy baseline; measured boot khác secure boot.
- **KMS không cho export private key có ngăn attacker phát hành chữ ký giả không?** Không nếu attacker vẫn có quyền gọi `Sign` vượt phạm vi.
- **Root mất kết nối có được phép tiếp tục dùng policy cũ không?** Tùy loại policy, độ mới, TTL và revoke SLA được thiết kế; không mặc định vô thời hạn.
- **Đổi CA có tự sửa lỗi IDOR trong API không?** Không. Authentication và chain of trust không thay authorization theo đối tượng.

## 19. Architecture Decision Record mẫu

> **ADR-SEC-HT-008 — Root of trust cho phát hành cấu hình và danh tính**
>
> **Bối cảnh:** Nền tảng nhiều tenant cần nhận bản cấu hình và identity từ các dịch vụ quản lý. Nếu verifier tin key do bundle tự cung cấp hoặc một worker dùng chung key phát hành, một sự cố cục bộ có thể chiếm quyền điều khiển rộng.
>
> **Mục tiêu:** Chỉ chấp nhận artifact, config hoặc identity có nguồn trust bootstrap được bảo vệ, chuỗi xác minh đúng, phạm vi/phiên bản/thời gian hợp lệ. Credential data plane không thể tự thay trust anchor, ký release hoặc sửa policy.
>
> **Phương án:** (A) Chấp nhận signer root động trong payload; (B) Cài root key/trust store trước, phân tách signer theo purpose/environment và kiểm tra policy tại verifier; (C) Bổ sung HSM/hardware RoT, threshold approval và trust domain riêng cho phần rủi ro cao.
>
> **Quyết định:** Chọn B làm nền; C áp dụng khi threat model, tài sản và mức đảm bảo yêu cầu. Tất cả cập nhật trust root phải qua cơ chế đang được tin hoặc recovery độc lập đã chuẩn bị.
>
> **Bảo vệ:** IAM least privilege, signer và key admin tách biệt, ký metadata gắn artifact digest, target, tenant/environment, version/expiry; verifier xác minh chữ ký **và** policy, chống rollback bằng state bền vững.
>
> **Chế độ lỗi:** Thiếu root hợp lệ, chữ ký lỗi, signer revoked, version cũ hoặc policy unknown làm thao tác nhạy cảm từ chối. Không có `skip-verification` trong đường production thông thường. Last-known-good chỉ theo hạn/loại policy đã quy định.
>
> **Đánh đổi:** Quản lý key/anchor, version store, recovery của thiết bị offline, CI approval và rotation phức tạp hơn; đổi lại giảm khả năng một service ít quyền phát hành cấu hình trái phép toàn nền tảng.
>
> **Bằng chứng:** Test T01–T26, xác minh runtime IAM/KMS và trust store, thử root rollover, signer revoke, restart/failover/replay, phân quyền theo tenant/target và kiểm thử cold-start/recovery.
>
> **Rủi ro còn lại:** Compromise root hoặc signing-service administrator, sai baseline attestation, lỗ hổng implementation verifier, policy drift, quyền vận hành quá rộng, đồng hồ lỗi và thiết bị không thể nhận bản cập nhật khẩn cấp. Có owner và lịch đánh giá lại.

## 20. Checklist thiết kế và review trước triển khai

- [ ] Đã xác định **root of trust cho chức năng nào**: TLS, firmware, artifact/config, danh tính workload hay key hierarchy.
- [ ] Có sơ đồ trust bootstrap, chain of trust, luồng ký, kênh phân phối và điểm thực thi; phân biệt chúng với luồng dữ liệu.
- [ ] Mọi trust anchor có chủ sở hữu, purpose, trust domain, môi trường, target và quy trình thay đổi rõ.
- [ ] Anchor được cấp từ nguồn tin cậy **độc lập với payload đang xác minh**; không tự thêm root do peer gửi.
- [ ] Không suy ra “self-signed” = “trusted”, “signature valid” = “authorized”, hoặc “mTLS connected” = “admin”.
- [ ] PKI verifier xác minh chain, hostname/service identity, constraints, key usage, thời hạn và trạng thái theo policy.
- [ ] Đã phân biệt Secure Boot với measured boot; attestation có nonce, trust chain, baseline và policy verifier.
- [ ] Data plane/worker không có private root signing key, quyền sửa trust store hoặc gọi `Sign` ngoài mục đích.
- [ ] Signing/issuance role, policy admin, deployment approver và verifier có danh tính/quyền tách biệt theo rủi ro.
- [ ] Public verification key và trust bundle được bảo vệ khi phân phối/cập nhật; có version và kiểm tra tính toàn vẹn.
- [ ] Bundle/manifest gắn chữ ký với artifact digest, target, environment, tenant/purpose và quyền signer.
- [ ] Verifier không nhận thuật toán hoặc public key tùy ý từ nguồn không tin cậy để thay chính sách xác minh.
- [ ] Metadata được parse an toàn, hạn chế kích thước, xử lý field không hợp lệ và chặn các cách hiểu mơ hồ.
- [ ] Có chống replay/rollback bằng revision/epoch state bền vững, không chỉ trong RAM.
- [ ] Thời gian hiệu lực, đồng hồ và điều kiện khi không thể lấy revocation state được định nghĩa theo threat model.
- [ ] Policy có phân biệt cấp quyền sử dụng key với quyền quản lý/rotate/delete key và quyền sửa audit.
- [ ] Đã đánh giá blast radius khi lộ leaf, intermediate, root signer, KMS KEK hoặc credential bootstrap.
- [ ] Rotation root có trình tự phân phối, kiểm thử node offline, rollback hợp lệ và recovery khi root bị chiếm.
- [ ] Không có flag `skip-signature`, `verify=false`, trust-any-cert hoặc backdoor khẩn cấp vô hạn trong production.
- [ ] Nếu last-known-good được sử dụng, đã xác định loại policy nào được cache, hạn hiệu lực và thời gian thu hồi.
- [ ] Mọi người dùng/worker sau xác thực vẫn phải qua authorization trên action/resource/tenant; chain of trust không thay policy nghiệp vụ.
- [ ] Kiểm thử cả thành công và từ chối: signer sai, wrong audience, version cũ, signature lỗi, key revoked, restart và failover.
- [ ] Kết quả test kiểm tra side effect ở DB, route, storage, IAM, cấu hình thực tế và audit; không chỉ log “verified”.
- [ ] Có runbook compromise/recovery, trách nhiệm phê duyệt, phương án giữ dữ liệu/backup và kế hoạch khôi phục anchor.
- [ ] Có ADR và bằng chứng cấu hình runtime thực tế, xác định rủi ro còn lại trước khi triển khai.

**Ghi nhớ:** Trust anchor và root of trust là **nền móng cho một quyết định xác minh**, không phải quyền lực tuyệt đối được truyền vô điều kiện dọc chuỗi. Một hệ thống an toàn phải bảo vệ điểm bootstrap, kiểm tra từng giới hạn ủy quyền, gắn chữ ký với đúng mục tiêu và dữ liệu, chống rollback, cô lập quyền ký/quản trị và chuẩn bị recovery khi gốc tin cậy bị mất. Khi kết hợp các biện pháp đó với đặc quyền tối thiểu, kiểm soát ranh giới tin cậy, phòng vệ chiều sâu và fail secure, một sự cố ở thành phần cấp thấp khó lan thành quyền điều khiển toàn bộ hệ thống.
