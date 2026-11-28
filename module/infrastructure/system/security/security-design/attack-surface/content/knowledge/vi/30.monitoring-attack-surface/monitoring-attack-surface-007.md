# Dependency change monitoring

## Mục tiêu

Trong một hệ thống đang phát triển, bề mặt tấn công thay đổi mỗi khi nhóm thêm, nâng cấp, gỡ bỏ hoặc thay thế một thành phần phụ thuộc. Một thư viện mới có thể kéo theo nhiều gói bắc cầu; một phiên bản cập nhật có thể thêm script cài đặt, quyền truy cập hoặc kết nối mạng; một dịch vụ SaaS mới có thể nhận dữ liệu nhạy cảm; một module hạ tầng mới có thể mở cổng hoặc tạo danh tính có quyền rộng. Nếu chỉ kiểm tra lỗ hổng tại một thời điểm, nhóm sẽ bỏ lỡ những thay đổi làm xuất hiện đường tấn công mới.

Bài học này hướng dẫn xây dựng hoạt động theo dõi thay đổi dependency để phát hiện sớm thành phần mới, phiên bản mới, nguồn cung cấp mới, quan hệ phụ thuộc mới và thay đổi về cách thành phần được sử dụng. Kết quả cần giúp nhóm trả lời được: thành phần nào đã thay đổi, thay đổi xuất hiện ở đâu, ai chịu trách nhiệm, nó mở rộng bề mặt tấn công ra sao, bằng chứng nào xác nhận thay đổi và cần xử lý ở mức ưu tiên nào.

Sau bài học, người học có thể:

- Xác định phạm vi dependency cần theo dõi trong mã nguồn, build, runtime, hạ tầng và dịch vụ bên ngoài.
- Thu thập baseline có thể đối chiếu và phát hiện thay đổi trực tiếp lẫn bắc cầu.
- Kết hợp dữ liệu phiên bản, nguồn gốc, lỗ hổng, khả năng tiếp cận và quyền thực thi để đánh giá rủi ro.
- Thiết kế cảnh báo, cổng kiểm soát và quy trình xử lý thay đổi có thể kiểm toán.
- Đo lường mức độ bao phủ, độ trễ phát hiện và chất lượng xử lý.

## 1. Dependency là một phần của bề mặt tấn công

Dependency là thành phần hoặc dịch vụ mà ứng dụng dựa vào để biên dịch, kiểm thử, triển khai hoặc vận hành. Phạm vi không chỉ gồm thư viện được khai báo trực tiếp trong manifest. Nó còn gồm dependency bắc cầu, runtime package, base image, hệ điều hành trong image, compiler, build tool, plugin, CI action, module Infrastructure as Code, provider, extension, agent, API đối tác và dịch vụ được gọi qua mạng.

Mỗi dependency tạo ra một hoặc nhiều quan hệ tin cậy. Mã của thành phần có thể chạy trong tiến trình ứng dụng, chạy trong pipeline, chạy khi cài đặt, hoặc được thực thi từ xa thông qua dịch vụ do bên thứ ba quản lý. Thành phần cũng có thể nhận dữ liệu, giữ bí mật, mở kết nối, tạo tài nguyên cloud hoặc tác động đến quá trình phát hành. Vì vậy, thay đổi dependency có thể làm thay đổi:

| Khía cạnh | Ví dụ thay đổi | Tác động tiềm tàng |
|---|---|---|
| Danh tính thành phần | Thêm gói mới hoặc đổi nhà cung cấp | Tạo thêm một bên được tin cậy |
| Phiên bản | Nâng cấp hoặc hạ cấp | Đưa vào mã mới, lỗi mới hoặc bản vá bảo mật |
| Đồ thị phụ thuộc | Một gói kéo thêm gói bắc cầu | Mở rộng số thành phần và chuỗi cung ứng |
| Nguồn phân phối | Đổi registry, repository hoặc URL tải | Thay đổi điểm cần xác minh tính toàn vẹn |
| Hành vi cài đặt/build | Thêm lifecycle script, plugin hoặc action | Mã bên ngoài có thể chạy trong môi trường build |
| Quyền và kết nối | Thêm quyền cloud, socket hoặc endpoint | Mở rộng khả năng truy cập và đường di chuyển ngang |
| Dữ liệu và vận hành | Chuyển sang API hoặc SaaS mới | Tạo luồng dữ liệu và ranh giới tin cậy mới |

Theo dõi dependency vì thế phải gắn thay đổi với tài sản, môi trường, luồng dữ liệu và chủ sở hữu. Danh sách tên gói đơn thuần không đủ để xác định mức độ phơi lộ.

## 2. Xác định phạm vi và nguồn dữ liệu

Trước khi thiết lập cảnh báo, hãy xác định dependency nào thuộc phạm vi quản lý. Bắt đầu từ các hệ thống và đường phát hành quan trọng, sau đó mở rộng đến toàn bộ kho mã, image và môi trường vận hành. Mỗi loại thành phần có nguồn dữ liệu phù hợp:

| Phạm vi | Nguồn quan sát nên thu thập |
|---|---|
| Mã nguồn ứng dụng | Manifest, lockfile, commit, pull request và cấu hình build |
| Thành phần bắc cầu | Đồ thị phân giải dependency và SBOM tại thời điểm build |
| Container và máy ảo | Image digest, package inventory, base image và danh sách bản vá |
| Toolchain và CI/CD | Phiên bản runner, action, plugin, compiler, build tool và script |
| Hạ tầng | Module IaC, provider, image tham chiếu, policy và thay đổi cấu hình |
| Runtime | Package thực tế được nạp, process, module, agent và kết nối mạng |
| Dịch vụ bên ngoài | Danh mục SaaS/API, nhà cung cấp, endpoint, loại dữ liệu và quyền tích hợp |

Không phải mọi hệ thống đều cung cấp đầy đủ tất cả dữ liệu. Ghi nhận rõ nguồn nào có thể quan sát, tần suất cập nhật, độ tin cậy và khoảng trống. Ví dụ, manifest thể hiện ý định khai báo nhưng không nhất thiết phản ánh chính xác thành phần đã được đóng gói; SBOM build phản ánh artifact tại thời điểm tạo nhưng không tự chứng minh thành phần vẫn đang chạy; inventory runtime có thể xác nhận việc sử dụng nhưng thường không cho biết lý do nghiệp vụ. Kết hợp các nguồn sẽ giảm điểm mù.

Mỗi bản ghi dependency nên có tối thiểu các trường sau:

- Định danh ổn định: tên chuẩn hóa, hệ sinh thái, namespace và phiên bản.
- Nguồn gốc: registry/repository, URL hoặc nhà cung cấp, digest hay checksum khi có.
- Quan hệ: dependency trực tiếp hay bắc cầu, thành phần cha và đường dẫn phụ thuộc.
- Vị trí sử dụng: repository, service, artifact, môi trường và phiên bản triển khai.
- Chủ sở hữu: nhóm chịu trách nhiệm, người phê duyệt và kênh xử lý.
- Ngữ cảnh: chức năng, dữ liệu được xử lý, quyền, mức phơi lộ mạng và khả năng tiếp cận từ bên ngoài.
- Bằng chứng: thời điểm thu thập, công cụ/phiên bản công cụ, commit hoặc digest artifact.

Chuẩn hóa tên và phiên bản trước khi so sánh. Cùng một thành phần có thể xuất hiện dưới nhiều cách viết hoặc tọa độ gói khác nhau. Với hệ sinh thái có checksum, digest hoặc định danh phiên bản bất biến, hãy lưu chúng để phân biệt hai artifact có cùng nhãn phiên bản nhưng khác nội dung.

## 3. Thiết lập baseline và phát hiện thay đổi

Baseline là ảnh chụp có thể tái tạo về dependency tại một thời điểm xác định. Một baseline hữu ích phải gắn với commit, build, artifact hoặc môi trường cụ thể; ghi lại thời điểm; và lưu cả quan hệ phụ thuộc. Không chỉ lưu danh sách phẳng vì danh sách đó không cho biết gói nào được kéo vào bởi thành phần nào.

Quy trình theo dõi thường có bốn bước:

1. **Thu thập:** phân tích manifest và lockfile, tạo SBOM, thu thập image inventory, cấu hình IaC và danh mục tích hợp bên ngoài.
2. **Chuẩn hóa:** chuyển dữ liệu về định dạng thống nhất, loại bỏ bản ghi trùng, chuẩn hóa tọa độ gói và giữ lại nguồn bằng chứng.
3. **Đối chiếu:** so sánh baseline trước với trạng thái mới theo từng artifact, môi trường và commit.
4. **Phân loại:** gắn nhãn thêm mới, gỡ bỏ, nâng cấp, hạ cấp, đổi nguồn, đổi digest, đổi quan hệ bắc cầu hoặc thay đổi cách sử dụng.

Một bản diff nên chỉ rõ thay đổi và đường dẫn tác động. Ví dụ:

```text
Service: billing-api
Artifact: billing-api:build-1842
Commit: 7f2a91c

ADDED      acme/http-client 4.2.0
ADDED      acme/retry-core 1.8.1       (transitive via acme/http-client)
UPGRADED   acme/json-parser 2.4.1 -> 2.6.0
SOURCE     registry.internal -> registry.partner.example
```

Thông tin này cho biết thay đổi không chỉ là một lần nâng cấp. Một dependency bắc cầu mới xuất hiện và nguồn phân phối cũng đổi. Nhóm cần xác minh lý do đổi registry, nguồn phát hành, chữ ký hoặc provenance, cũng như quyền mà các thành phần mới có thể sử dụng.

Theo dõi nên kết hợp sự kiện và lịch định kỳ. Sự kiện từ commit, pull request, build, deploy hoặc thay đổi cấu hình giúp phát hiện nhanh. Quét định kỳ giúp tìm drift khi có thay đổi ngoài pipeline, dependency được cài thủ công hoặc nguồn dữ liệu cập nhật muộn. Tần suất cần dựa trên mức quan trọng và tốc độ thay đổi của hệ thống; tài sản Internet-facing hoặc xử lý dữ liệu nhạy cảm thường cần chu kỳ ngắn hơn.

## 4. Phát hiện những thay đổi có ý nghĩa bảo mật

Không phải mọi thay đổi đều có rủi ro như nhau. Bộ theo dõi cần phát hiện tối thiểu các tình huống sau:

- Thành phần mới chưa có chủ sở hữu, chưa được phê duyệt hoặc đến từ nguồn chưa tin cậy.
- Dependency bắc cầu mới làm tăng đáng kể số gói, thêm thư viện ít được duy trì hoặc tạo đường phụ thuộc khó nhìn thấy.
- Phiên bản có advisory bảo mật, dấu hiệu bị xâm nhập, hành vi bất thường hoặc bị nhà cung cấp thu hồi.
- Gói đổi maintainer, namespace, registry, repository hoặc chữ ký phát hành.
- Thành phần có script cài đặt/build mới, quyền truy cập mới hoặc yêu cầu kết nối mạng ngoài dự kiến.
- Base image, runner, plugin hay CI action thay đổi và có thể thực thi mã trong môi trường chứa token hoặc bí mật.
- Dịch vụ bên ngoài mới nhận dữ liệu hoặc được cấp quyền truy cập tài nguyên.
- Dependency bị gỡ khỏi manifest nhưng vẫn còn trong artifact hoặc runtime, cho thấy drift hay quy trình triển khai không đồng bộ.

Để phát hiện, có thể kết hợp phân tích manifest/lockfile, SBOM diff, SCA, kiểm tra chữ ký và provenance, quét malware package, kiểm tra cấu hình quyền, phân tích kết nối runtime và đối chiếu danh mục nhà cung cấp. Công cụ phải ghi rõ loại bằng chứng và thời điểm đánh giá. Một kết quả “không phát hiện” chỉ có ý nghĩa trong phạm vi dữ liệu mà công cụ đã quan sát.

## 5. Đánh giá mức độ rủi ro theo ngữ cảnh

Xếp hạng chỉ theo điểm CVSS hoặc số lượng lỗ hổng có thể dẫn đến ưu tiên sai. Một dependency có lỗ hổng nghiêm trọng nhưng không được nạp trong đường chạy có thể ít khẩn cấp hơn một thành phần mới có thể thực thi script trong pipeline giữ thông tin xác thực phát hành. Ngược lại, không được xem một dependency không có CVE là an toàn tuyệt đối: nó vẫn có thể đến từ nguồn bị chiếm quyền, có hành vi độc hại hoặc mở thêm luồng dữ liệu.

Đánh giá mỗi thay đổi theo các chiều:

| Chiều đánh giá | Câu hỏi cần trả lời |
|---|---|
| Mức phơi lộ | Thành phần nằm trong dịch vụ Internet-facing, pipeline hay mạng nội bộ? |
| Khả năng sử dụng | Mã bị ảnh hưởng có được nạp hoặc đường chức năng có thể tiếp cận không? |
| Quyền thực thi | Thành phần chạy với quyền người dùng, quyền dịch vụ, quyền build hay quyền quản trị nào? |
| Dữ liệu | Thành phần có thể đọc, sửa hoặc truyền dữ liệu nhạy cảm nào? |
| Nguồn gốc | Nhà cung cấp, registry, chữ ký, provenance và digest có được xác minh không? |
| Mức độ khai thác | Có advisory, exploit công khai, khai thác thực tế hoặc cảnh báo xâm nhập không? |
| Phạm vi ảnh hưởng | Bao nhiêu service, artifact, môi trường và đường phát hành bị tác động? |
| Khả năng khôi phục | Có phiên bản an toàn, bản vá, biện pháp giảm thiểu và đường rollback không? |

Có thể dùng thang ưu tiên nội bộ như Critical, High, Medium và Low, nhưng phải định nghĩa tiêu chí rõ ràng. Ví dụ, thành phần mới chưa xác minh nguồn gốc và chạy trong pipeline có quyền phát hành cần được chặn hoặc cô lập để xác minh. Một bản cập nhật vá lỗi cho dependency đang dùng trong dịch vụ công khai có thể được ưu tiên triển khai nhanh sau kiểm thử. Một thay đổi tài liệu hoặc dependency phát triển không có mặt trong artifact runtime có thể xử lý theo lịch thông thường.

Mọi quyết định giảm mức ưu tiên cần có lý do, bằng chứng, người phê duyệt và thời hạn xem xét lại. Khả năng không tiếp cận được mã dễ bị tổn thương chỉ là một yếu tố giảm rủi ro trong bối cảnh hiện tại; khi kiến trúc, cấu hình hoặc chức năng thay đổi, kết luận đó phải được đánh giá lại.

## 6. Thiết kế luồng giám sát và kiểm soát

Một kiến trúc giám sát có thể triển khai theo luồng sau:

```mermaid
flowchart TD
    A[Manifest, lockfile, IaC, image, runtime, SaaS] --> B[Thu thập và tạo SBOM]
    B --> C[Chuẩn hóa và lưu baseline]
    C --> D[So sánh thay đổi]
    D --> E[Enrich: advisory, provenance, quyền, dữ liệu, exposure]
    E --> F[Đánh giá rủi ro theo ngữ cảnh]
    F --> G{Chính sách}
    G -->|Chấp nhận| H[Ghi nhận và theo dõi]
    G -->|Cần phê duyệt| I[Quy trình exception]
    G -->|Chặn hoặc xử lý khẩn| J[Block build/deploy hoặc cô lập]
    H --> K[Dashboard và audit trail]
    I --> K
    J --> L[Khắc phục, xác minh, rollback khi cần]
    L --> K
```

Đặt kiểm tra ở nhiều điểm trong vòng đời:

- **Khi thay đổi mã:** pull request hiển thị dependency diff, nguồn, advisory và tác động lên đồ thị phụ thuộc. Người đề xuất giải thích lý do thêm hoặc nâng cấp.
- **Khi build:** tạo SBOM gắn với artifact digest; xác minh nguồn và chữ ký; kiểm tra policy trước khi xuất bản artifact.
- **Trước deploy:** so sánh SBOM của artifact sắp triển khai với trạng thái được phê duyệt; đánh giá lại advisory và ngoại lệ còn hiệu lực.
- **Khi runtime:** quan sát package thực tế, image drift, kết nối mới và thay đổi quyền. Gửi sự kiện về đúng chủ sở hữu dịch vụ.
- **Theo lịch:** quét lại SBOM và inventory khi advisory mới xuất hiện, khi registry cập nhật hoặc khi danh mục nhà cung cấp thay đổi.

Chính sách phải phân biệt môi trường và loại dependency. Ví dụ, có thể yêu cầu xác minh provenance bắt buộc với thành phần chạy trong pipeline phát hành, yêu cầu review bổ sung khi một gói có script cài đặt mới, hoặc chặn artifact chứa phiên bản đã bị thu hồi. Cổng kiểm soát cần có thông báo giải thích, chủ sở hữu xử lý và cách khắc phục để tránh việc nhóm tìm cách bỏ qua kiểm tra.

## 7. Xử lý cảnh báo và quản lý ngoại lệ

Một cảnh báo hữu ích phải chứa đủ dữ liệu để người nhận hành động: dependency và phiên bản; thay đổi trước/sau; service và artifact bị ảnh hưởng; đường phụ thuộc; nguồn phân phối; bằng chứng phát hiện; mức rủi ro; chủ sở hữu; thời hạn xử lý; và liên kết đến advisory hoặc hồ sơ nội bộ liên quan.

Quy trình xử lý đề xuất:

1. **Xác nhận:** kiểm tra cảnh báo có phản ánh artifact hoặc runtime thực tế không; xác định nguồn dữ liệu có bị thiếu hoặc trùng.
2. **Khoanh phạm vi:** truy vấn mọi repository, image, service và môi trường có cùng thành phần hoặc digest.
3. **Đánh giá:** kiểm tra khả năng tiếp cận, quyền, dữ liệu, mức phơi lộ, exploit và nguồn gốc.
4. **Quyết định:** nâng cấp, thay thế, gỡ bỏ, khóa phiên bản, cô lập, chặn phát hành hoặc chấp nhận tạm thời có kiểm soát.
5. **Xác minh:** build lại, tạo SBOM mới, kiểm tra artifact/runtime và xác nhận đường tấn công đã được loại bỏ hoặc giảm thiểu.
6. **Đóng cảnh báo:** lưu bằng chứng, người thực hiện, thời điểm, commit/artifact mới và kết quả kiểm tra.

Nếu chưa thể khắc phục ngay, ngoại lệ phải ghi rõ phạm vi thành phần, service và môi trường; lý do; biện pháp bù; người có thẩm quyền phê duyệt; ngày hết hạn; và điều kiện thu hồi. Không dùng ngoại lệ chung cho mọi repository hoặc mọi phiên bản. Hệ thống nên tự nhắc trước ngày hết hạn và tự mở lại khi dependency, exposure hoặc advisory thay đổi.

Khi nghi ngờ dependency bị xâm nhập, cần xử lý như một sự kiện chuỗi cung ứng: dừng phát hành artifact bị ảnh hưởng, xác định phiên bản và digest, truy tìm nơi đã cài hoặc thực thi, thu hồi bí mật có thể đã bị lộ, kiểm tra log build/runtime, thay thế thành phần bằng nguồn đáng tin cậy và bảo toàn bằng chứng. Chỉ gỡ gói khỏi manifest chưa đủ nếu artifact cũ vẫn đang chạy hoặc cache build còn chứa thành phần nguy hiểm.

## 8. Ví dụ thực tế: thư viện mới kéo theo dependency bắc cầu

Một nhóm cập nhật HTTP client để sửa lỗi timeout. Pull request thay đổi lockfile và thêm một gói retry chưa từng xuất hiện. Bộ giám sát tạo SBOM mới, so sánh với baseline và phát hiện:

- HTTP client tăng phiên bản và có nguồn phân phối khác baseline.
- Gói retry mới là dependency bắc cầu, có script cài đặt.
- Gói retry yêu cầu kết nối đến một endpoint tải cấu hình.
- Dịch vụ billing chạy trong môi trường có quyền truy cập thông tin xác thực của nhà cung cấp thanh toán.

Hệ thống không nên kết luận ngay rằng gói retry độc hại. Cảnh báo cần yêu cầu nhóm xác minh registry, checksum/digest, maintainer, mã script và lý do endpoint mới cần thiết. Người phụ trách kiểm tra đồ thị dependency, thử build trong môi trường cô lập với quyền tối thiểu, xác nhận kết nối thực tế và đánh giá khả năng gói truy cập bí mật. Nếu nguồn gốc không xác minh được, policy chặn artifact. Nếu thay đổi hợp lệ, nhóm ghi nhận nguồn, khóa phiên bản, xác minh provenance, cập nhật baseline và triển khai sau khi kiểm thử.

Ví dụ này cho thấy giá trị của việc kết hợp diff, ngữ cảnh quyền và luồng mạng. Chỉ quét CVE có thể không phát hiện được rủi ro mới vì thành phần chưa có advisory.

## 9. Chỉ số và bằng chứng vận hành

Theo dõi hiệu quả bằng các chỉ số có mẫu số rõ ràng:

| Chỉ số | Cách hiểu |
|---|---|
| Độ bao phủ inventory | Tỷ lệ repository, artifact và service quan trọng có inventory cập nhật |
| Độ bao phủ SBOM | Tỷ lệ artifact phát hành có SBOM gắn với digest |
| Độ trễ phát hiện thay đổi | Thời gian từ khi dependency thay đổi đến khi hệ thống ghi nhận |
| Độ trễ phân loại | Thời gian từ cảnh báo đến khi xác định chủ sở hữu và mức ưu tiên |
| Thời gian khắc phục | Thời gian từ xác nhận rủi ro đến khi artifact/runtime an toàn được xác minh |
| Tỷ lệ cảnh báo hữu ích | Tỷ lệ cảnh báo được xác nhận là cần hành động sau triage |
| Ngoại lệ quá hạn | Số và tỷ lệ ngoại lệ hết hạn nhưng chưa đóng hoặc gia hạn hợp lệ |
| Drift chưa giải thích | Số dependency/runtime component không khớp baseline đã phê duyệt |

Không tối ưu chỉ số bằng cách giảm số cảnh báo hoặc tăng tỷ lệ đóng ticket. Hãy kiểm tra mẫu cảnh báo bị đóng, cảnh báo bị bỏ qua và các thành phần không có chủ sở hữu để phát hiện điểm mù. Lưu bằng chứng baseline, SBOM, diff, kết quả kiểm tra provenance, quyết định phê duyệt, ticket khắc phục và kết quả xác minh để có thể tái dựng quyết định sau này.

## 10. Những lỗi thiết kế thường gặp

- **Chỉ theo dõi dependency trực tiếp:** bỏ sót gói bắc cầu, plugin và thành phần được đưa vào từ image hoặc pipeline. Cần theo dõi đồ thị và artifact thực tế.
- **Chỉ quét khi tạo pull request:** không phát hiện advisory mới, thay đổi ngoài pipeline hoặc drift runtime. Cần kết hợp sự kiện với quét định kỳ.
- **Dùng tên và phiên bản làm định danh duy nhất:** có thể nhầm artifact khác nội dung hoặc nguồn. Lưu hệ sinh thái, namespace, nguồn và digest khi có.
- **Coi SBOM là bằng chứng runtime:** SBOM phản ánh artifact được tạo, không tự chứng minh artifact đang chạy. Đối chiếu với inventory triển khai và runtime.
- **Đánh giá chỉ bằng CVE:** bỏ qua nguồn bị chiếm quyền, script cài đặt, quyền build và luồng dữ liệu mới. Kết hợp nhiều loại bằng chứng.
- **Cảnh báo không có chủ sở hữu:** khiến phát hiện không chuyển thành hành động. Gắn dependency với service owner và quy trình trực ca.
- **Ngoại lệ không hết hạn:** biến chấp nhận tạm thời thành cấu hình vĩnh viễn. Đặt ngày hết hạn và tự đánh giá lại khi ngữ cảnh đổi.
- **Chỉ xóa khỏi manifest:** artifact cũ, cache hoặc instance đang chạy vẫn có thể chứa dependency. Xác minh toàn bộ đường triển khai.

## 11. Checklist triển khai

- [ ] Liệt kê repository, artifact, image, pipeline, IaC, runtime và dịch vụ bên ngoài thuộc phạm vi.
- [ ] Gán chủ sở hữu cho service và dependency quan trọng.
- [ ] Tạo baseline có phiên bản, nguồn, quan hệ phụ thuộc và bằng chứng thời điểm.
- [ ] Tạo SBOM cho artifact và lưu cùng digest.
- [ ] Thiết lập diff cho thêm, gỡ, nâng cấp, hạ cấp, đổi nguồn, đổi digest và thay đổi dependency bắc cầu.
- [ ] Kết hợp advisory, provenance, chữ ký, quyền, exposure, dữ liệu và khả năng tiếp cận.
- [ ] Đặt policy cho thành phần mới, nguồn chưa xác minh và phiên bản bị thu hồi.
- [ ] Tích hợp kiểm tra ở pull request, build, deploy và runtime.
- [ ] Thiết lập triage, SLA, ngoại lệ có thời hạn và quy trình xử lý nghi ngờ xâm nhập.
- [ ] Kiểm tra drift định kỳ và đo độ bao phủ, độ trễ phát hiện, thời gian khắc phục.

## Kết luận

Giám sát thay đổi dependency là hoạt động duy trì hiểu biết liên tục về những thành phần mà hệ thống tin cậy. Khi baseline gắn với artifact, thay đổi được đối chiếu theo đồ thị phụ thuộc, rủi ro được đánh giá theo quyền và luồng dữ liệu, còn cảnh báo được giao cho chủ sở hữu cụ thể, nhóm có thể phát hiện sớm đường tấn công mới và kiểm soát chúng trước khi đi vào vận hành. Chất lượng của hoạt động này phụ thuộc vào độ đầy đủ của inventory, tính xác thực của bằng chứng và việc xác minh kết quả sau khắc phục.
