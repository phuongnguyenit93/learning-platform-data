# Build artifact

## Mục tiêu bài học

Sau bài này, bạn có thể xác định build artifact trong chuỗi cung ứng phần mềm, giải thích vì sao artifact là tài sản bảo mật cần được quản lý, theo dõi nguồn gốc và bảo vệ tính toàn vẹn. Bạn sẽ biết cách gắn định danh bất biến, tạo và xác minh provenance, quản lý SBOM, bảo vệ kho lưu trữ, thúc đẩy cùng một artifact qua các môi trường và xử lý khi phát hiện artifact có dấu hiệu bị can thiệp.

## 1. Build artifact là gì?

**Build artifact** là đầu ra được tạo ra từ một quy trình build hoặc đóng gói phần mềm. Artifact có thể được triển khai, phân phối, cài đặt hoặc sử dụng trong một bước tiếp theo của vòng đời phát triển và vận hành.

Ví dụ phổ biến gồm:

- Tệp thực thi, thư viện đã biên dịch và package như `.jar`, `.war`, `.dll`, `.so`, `.whl` hoặc package của hệ sinh thái tương ứng.
- Container image được đóng gói để chạy ứng dụng hoặc worker.
- Gói frontend đã bundle, tệp JavaScript/CSS, static site và tài nguyên được phát hành.
- Gói cài đặt, firmware hoặc binary dành cho thiết bị.
- Gói triển khai, chart, manifest, template hoặc bundle cấu hình hạ tầng.
- Tệp mô hình hoặc thành phần đã được đóng gói để phục vụ một workload chuyên biệt.

Artifact thường được tạo từ mã nguồn, dependency, công cụ build, cấu hình và tham số của pipeline. Các đầu vào này kết hợp với nhau để tạo ra một đầu ra cụ thể. Vì vậy, artifact là điểm nối giữa hoạt động phát triển và hệ thống chạy thật: thứ được triển khai lên production thường chính là artifact đã được tạo, lưu trữ và phát hành qua chuỗi cung ứng.

Một artifact cần được xem như một tài sản độc lập vì nó có thể tồn tại lâu hơn phiên build, được sao chép giữa nhiều kho, được triển khai ở nhiều môi trường và được nhiều hệ thống sử dụng. Nếu artifact bị thay thế hoặc sửa đổi, ứng dụng có thể chạy mã khác với mã đã được review và phê duyệt.

## 2. Phân biệt artifact với mã nguồn và các đầu vào build

Các thành phần sau có liên hệ nhưng không đồng nhất:

| Thành phần | Vai trò | Câu hỏi bảo mật chính |
|---|---|---|
| Mã nguồn (*source code*) | Nội dung được phát triển và quản lý trong repository | Ai có thể sửa, review và hợp nhất thay đổi? |
| Dependency | Thư viện, package, base image hoặc công cụ được dùng trong build | Nguồn có đáng tin cậy, phiên bản có được kiểm soát và lỗ hổng có được theo dõi không? |
| Build environment | Runner, máy build, container build, toolchain và cấu hình thực thi | Ai kiểm soát môi trường và pipeline có thể bị can thiệp không? |
| Build artifact | Đầu ra cụ thể của một lần build | Artifact có đúng nội dung, đúng nguồn gốc và được bảo vệ khi lưu trữ, phát hành không? |
| Release/deployment | Quyết định và quy trình đưa artifact đến môi trường hoặc người dùng | Artifact nào được phép triển khai, ai phê duyệt và hệ thống đích xác minh ra sao? |

Mã nguồn được review không tự bảo đảm artifact an toàn. Một dependency có thể bị thay thế trong lúc build; runner có thể bị chiếm; pipeline có thể thêm bước không được phê duyệt; hoặc kho artifact có thể bị ghi đè sau khi build hoàn tất. Ngược lại, artifact có chữ ký hợp lệ cũng không chứng minh mã nguồn không có lỗi hay không chứa hành vi độc hại.

Do đó, cần duy trì mối liên hệ có thể kiểm chứng giữa mã nguồn, dependency, môi trường build, artifact và lần triển khai. Mỗi mắt xích trả lời một câu hỏi riêng về tính toàn vẹn và nguồn gốc.

## 3. Vì sao build artifact là tài sản quan trọng?

Artifact thường nằm trên đường đi trực tiếp đến production. Khi artifact bị can thiệp, tác động có thể lan đến mọi hệ thống triển khai phiên bản đó. Một artifact cũng có thể được tái sử dụng trong nhiều ứng dụng hoặc khách hàng, làm tăng phạm vi ảnh hưởng.

Những rủi ro chính gồm:

- **Thay thế artifact:** kẻ tấn công ghi đè package hoặc image bằng nội dung khác nhưng giữ nguyên tên hoặc tag.
- **Đầu độc pipeline:** thay đổi script, dependency hoặc bước build để tạo đầu ra có hành vi không mong muốn.
- **Chiếm runner:** lợi dụng quyền hoặc môi trường build để lấy secret, sửa đầu ra hay truy cập repository và registry.
- **Dependency bị xâm nhập:** package độc hại hoặc phiên bản bị chiếm quyền được đưa vào artifact.
- **Rò rỉ thông tin:** token, khóa, thông tin kết nối hoặc dữ liệu nhạy cảm vô tình được đóng gói vào binary, image, bundle hay log build.
- **Artifact không rõ nguồn gốc:** package được tải hoặc triển khai mà không xác định được repository, commit, builder hay lần build đã tạo ra nó.
- **Nhầm lẫn phiên bản:** tag có thể trỏ sang digest khác, khiến môi trường kiểm thử và production chạy những nội dung không giống nhau.
- **Lưu trữ không an toàn:** người không có nhiệm vụ có thể tải xuống, thay thế, xóa hoặc công khai artifact.

Hãy đánh giá artifact theo ba thuộc tính cơ bản:

- **Tính toàn vẹn:** nội dung có bị thay đổi ngoài quy trình được phép không?
- **Tính xác thực và nguồn gốc:** artifact được tạo bởi builder nào, từ nguồn và đầu vào nào, theo quy trình nào?
- **Tính sẵn sàng:** artifact cần thiết có được lưu giữ và khôi phục khi registry, region hoặc nhà cung cấp gặp sự cố không?

Tính bí mật cũng có thể quan trọng nếu artifact chứa mã độc quyền, cấu hình nội bộ hoặc thông tin nhạy cảm. Tuy nhiên, nhiều artifact cần được phân phối rộng rãi; khi đó cần kiểm soát quyền truy cập theo mục đích và bảo đảm nội dung phát hành đúng là nội dung đã được phê duyệt.

## 4. Mô hình luồng tạo và phát hành artifact

Một quy trình điển hình bắt đầu từ thay đổi mã nguồn, lấy dependency, chạy build, kiểm tra đầu ra, tạo metadata và đẩy artifact vào registry. Sau đó, một quy trình release lấy đúng artifact để triển khai lên môi trường.

```mermaid
flowchart LR
    SRC[Repository và commit] --> CI[CI pipeline]
    DEP[Dependency và base image] --> CI
    CI --> BUILD[Build environment]
    BUILD --> TEST[Kiểm tra và đóng gói]
    TEST --> ART[Artifact]
    BUILD --> PROV[Provenance / attestation]
    TEST --> SBOM[SBOM và kết quả kiểm tra]
    ART --> REG[Artifact registry]
    PROV --> REG
    SBOM --> REG
    REG --> GATE[Release policy / approval]
    GATE --> STAGE[Staging]
    STAGE --> PROD[Production]
```

Các ranh giới quan trọng trong luồng này gồm:

1. **Repository sang CI:** pipeline nhận mã và thông tin xác thực để truy cập nguồn.
2. **Dependency sang build:** môi trường build lấy package, image và công cụ từ nguồn bên ngoài hoặc registry nội bộ.
3. **Build sang artifact:** đầu ra được tạo trong môi trường có quyền truy cập vào mã, dependency và có thể cả secret.
4. **Artifact sang registry:** đầu ra được tải lên và gắn với định danh, metadata, chữ ký hoặc attestation.
5. **Registry sang môi trường triển khai:** hệ thống release chọn artifact, kiểm tra chính sách và đưa nó đến staging hoặc production.

Mỗi ranh giới cần xác định danh tính, quyền, dữ liệu được chuyển, cách xác minh và cách ghi nhận hoạt động. Pipeline build có quyền đọc repository không nhất thiết cần quyền deploy production; tiến trình triển khai cũng không nên có quyền ghi đè mọi artifact trong registry.

## 5. Định danh artifact và tính bất biến

Artifact cần một định danh đủ chính xác để xác định nội dung đang được kiểm tra hoặc triển khai. Tên và tag như `orders-api:latest` hữu ích cho con người nhưng có thể thay đổi để trỏ đến nội dung khác. Đối với quyết định bảo mật, nên dùng digest mật mã của nội dung, chẳng hạn SHA-256, cùng tên repository và loại artifact.

Ví dụ tham chiếu container image bằng tag và digest:

```text
registry.example.internal/commerce/orders-api:2.4.1
registry.example.internal/commerce/orders-api@sha256:<digest>
```

Tag cho biết nhãn phiên bản mà nhóm phát hành sử dụng. Digest xác định nội dung cụ thể. Nếu nội dung thay đổi, digest sẽ thay đổi theo. Khi triển khai, nên tham chiếu digest đã được kiểm tra để tránh việc tag bị di chuyển giữa lúc phê duyệt và lúc tải artifact.

**Artifact bất biến** nghĩa là một phiên bản đã được phát hành không bị ghi đè bằng nội dung khác. Nếu cần sửa lỗi, hãy tạo artifact mới với digest mới và metadata mới. Registry nên hỗ trợ chính sách ngăn ghi đè phiên bản, giới hạn quyền xóa và ghi nhận lịch sử thay đổi.

Không phải mọi định dạng artifact đều có cách biểu diễn digest giống nhau, nhưng nguyên tắc vẫn là lưu một định danh nội dung có thể xác minh và sử dụng nó xuyên suốt quá trình kiểm tra, phê duyệt, triển khai và điều tra.

## 6. Provenance: chứng minh artifact được tạo ra như thế nào

**Provenance** là thông tin mô tả nguồn gốc và quá trình tạo artifact. Một bản ghi provenance hữu ích giúp trả lời: artifact được tạo từ repository nào, commit nào, bởi builder nào, theo pipeline và tham số nào, sử dụng dependency hoặc đầu vào nào, vào thời điểm nào.

Thông tin thường cần có:

- Định danh artifact và digest của nội dung.
- Repository và revision/commit nguồn.
- Định danh builder, workflow hoặc pipeline đã chạy.
- Tham số và cấu hình build quan trọng.
- Danh sách hoặc tham chiếu các dependency, base image và đầu vào liên quan.
- Thời điểm build và môi trường thực hiện.
- Kết quả kiểm tra hoặc các attestation được liên kết.
- Danh tính hoặc hệ thống ký xác nhận provenance.

Provenance cần được gắn với đúng digest của artifact. Nếu metadata chỉ ghi tên package mà không ràng buộc với nội dung cụ thể, nó có thể bị dùng nhầm cho một artifact khác.

### 6.1. Attestation và chữ ký

Attestation là một tuyên bố có cấu trúc về một thuộc tính hoặc sự kiện liên quan đến artifact, chẳng hạn artifact được tạo bởi một workflow cụ thể hoặc đã qua một bước kiểm tra. Attestation thường được ký để bên nhận có thể xác minh người hoặc hệ thống phát hành tuyên bố.

Khi xác minh chữ ký, hệ thống triển khai cần kiểm tra:

- Chữ ký có hợp lệ với đúng nội dung hoặc attestation đang xét không?
- Danh tính ký có nằm trong danh sách builder hoặc issuer được tin cậy không?
- Chữ ký có gắn với digest artifact sẽ triển khai không?
- Workflow, repository, revision và các thuộc tính quan trọng có đáp ứng chính sách không?
- Chứng thư hoặc khóa ký có còn hiệu lực, chưa bị thu hồi và được quản lý đúng không?

Chữ ký hợp lệ chỉ chứng minh rằng nội dung được ký bởi danh tính tương ứng và không bị thay đổi sau khi ký, trong phạm vi cơ chế ký. Nó không tự chứng minh artifact không có lỗ hổng, builder không bị xâm nhập hoặc nguồn mã là an toàn. Vì vậy, cần xác minh danh tính ký, nguồn gốc build và chính sách chấp nhận cùng nhau.

### 6.2. Bảo vệ khóa ký

Khóa ký artifact hoặc provenance là tài sản có giá trị cao. Nếu kẻ tấn công có thể sử dụng khóa hợp lệ, họ có thể ký artifact không đáng tin cậy khiến hệ thống downstream chấp nhận nhầm.

Nên giới hạn quyền sử dụng khóa cho workload hoặc dịch vụ ký được chỉ định, dùng cơ chế lưu trữ khóa phù hợp, tránh đưa khóa riêng vào repository hoặc biến môi trường dài hạn, ghi log việc ký và có quy trình xoay vòng, thu hồi. Khi có nghi ngờ khóa bị lộ, cần xác định những artifact và attestation được ký trong khoảng thời gian có rủi ro.

## 7. SBOM và khả năng truy vết thành phần

**SBOM** (*Software Bill of Materials*) là danh mục các thành phần phần mềm có trong một sản phẩm hoặc artifact. Tùy định dạng và công cụ, SBOM có thể mô tả package, phiên bản, nhà cung cấp, quan hệ phụ thuộc và thông tin nhận diện thành phần.

SBOM hỗ trợ:

- Tìm artifact nào có chứa một thư viện hoặc phiên bản đang bị ảnh hưởng bởi lỗ hổng.
- Xác định dependency trực tiếp và gián tiếp.
- Theo dõi thành phần có giấy phép hoặc nguồn phân phối cần xem xét.
- Đánh giá phạm vi ảnh hưởng khi có cảnh báo bảo mật mới.
- So sánh thành phần giữa các bản phát hành.

SBOM cần được liên kết với artifact cụ thể, tốt nhất bằng digest hoặc định danh phát hành rõ ràng. SBOM của mã nguồn hoặc của một lần build khác có thể không phản ánh đúng nội dung artifact đã triển khai.

SBOM cũng có giới hạn: nó mô tả thành phần được phát hiện theo công cụ và thời điểm tạo, không tự chứng minh mã nguồn sạch, dependency không có hành vi độc hại hoặc mọi thành phần đều được nhận diện đầy đủ. Cần giữ thông tin về công cụ, phiên bản, phạm vi quét và thời điểm tạo SBOM để diễn giải kết quả chính xác.

## 8. Bảo vệ build environment và pipeline

Artifact chỉ đáng tin khi quá trình tạo ra nó được kiểm soát. Build environment thường có quyền truy cập mã nguồn, dependency, registry và đôi khi cả secret. Một runner bị chiếm có thể thay đổi đầu ra hoặc đánh cắp thông tin xác thực để tiếp tục tấn công các hệ thống khác.

Các biện pháp thiết kế quan trọng:

- **Cô lập runner:** sử dụng môi trường build tạm thời hoặc được tái tạo từ cấu hình tin cậy; tránh dùng chung workspace giữa các job có mức tin cậy khác nhau.
- **Giới hạn quyền:** cấp quyền đọc repository và ghi registry theo đúng nhu cầu; không cấp quyền deploy production cho mọi job build.
- **Bảo vệ pipeline definition:** review thay đổi workflow, giới hạn ai có thể sửa script build và áp dụng kiểm soát cho nhánh phát hành.
- **Quản lý secret an toàn:** cấp secret ngắn hạn khi có thể, giới hạn theo job và không đưa secret vào artifact, log hoặc cache.
- **Kiểm soát dependency:** pin phiên bản hoặc digest, xác minh nguồn và checksum/chữ ký khi phù hợp, dùng registry được quản lý và rà soát dependency mới.
- **Hạn chế truy cập mạng:** chỉ cho phép runner truy cập những nguồn và dịch vụ cần thiết; theo dõi kết nối bất thường.
- **Tách nhiệm vụ:** tách người sửa pipeline, người phê duyệt release và danh tính triển khai khi mức rủi ro yêu cầu.
- **Ghi nhận build:** lưu log, định danh runner, revision, tham số và kết quả kiểm tra để hỗ trợ truy vết.

Build tái lập (*reproducible build*) là khả năng tạo lại cùng đầu ra từ cùng đầu vào và quy trình được xác định. Khi khả thi, nó giúp bên khác kiểm tra độc lập rằng artifact khớp với nguồn đã công bố. Tuy nhiên, không phải mọi hệ thống đều có thể tái lập hoàn toàn; cần hiểu các yếu tố biến thiên như timestamp, môi trường, dependency động và toolchain. Build tái lập hỗ trợ xác minh, nhưng vẫn cần kiểm soát nguồn, builder và quyền phát hành.

## 9. Bảo vệ artifact registry và kho lưu trữ

Artifact registry là nơi lưu trữ và phân phối package, image hoặc đầu ra build. Registry có thể là dịch vụ nội bộ hoặc nền tảng do nhà cung cấp vận hành. Vì artifact được dùng lại qua nhiều môi trường, registry là tài sản quan trọng của chuỗi cung ứng.

Các kiểm soát nên có:

- Xác thực người dùng và workload; không để kho riêng tư có thể tải xuống hoặc ghi mà không cần danh tính.
- Phân quyền tách biệt đọc, ghi, xóa, quản trị và cấu hình retention.
- Áp dụng chính sách bất biến hoặc ngăn ghi đè phiên bản đã phát hành.
- Bảo vệ tag phát hành quan trọng và ưu tiên tham chiếu bằng digest.
- Ghi log thao tác push, pull, delete, thay đổi quyền và thay đổi cấu hình.
- Quét artifact để tìm lỗ hổng, malware hoặc secret bị đóng gói nhầm.
- Bảo vệ backup, replication và thông tin xác thực của registry.
- Thiết lập retention theo nhu cầu vận hành, điều tra và yêu cầu lưu giữ.

Không nên cho mọi pipeline quyền ghi vào mọi repository. Tách namespace theo ứng dụng hoặc nhóm, dùng credential riêng cho từng workflow và giới hạn quyền xóa để giảm nguy cơ xóa nhầm hoặc phá hoại.

Artifact công khai cũng cần quản lý. Việc package được phép tải công khai không có nghĩa là mọi metadata, log build hoặc artifact thử nghiệm cũng nên được công khai. Kiểm tra nội dung và metadata trước khi phát hành ra ngoài.

## 10. Thúc đẩy artifact qua các môi trường

Một thực hành tốt là tạo artifact một lần từ nguồn đã được kiểm tra, sau đó thúc đẩy chính artifact đó qua các môi trường như development, staging và production. Nếu mỗi môi trường build lại từ mã nguồn, dependency hoặc tham số khác nhau, nhóm có thể vô tình triển khai nội dung khác với nội dung đã kiểm thử.

Quy trình tham khảo:

1. Build artifact từ revision đã được review và pipeline được kiểm soát.
2. Tạo digest, provenance, SBOM và kết quả kiểm tra gắn với artifact.
3. Đưa artifact vào registry với quyền ghi hạn chế và chính sách bất biến.
4. Triển khai lên môi trường thử nghiệm bằng digest cụ thể.
5. Kiểm tra chức năng, bảo mật và chính sách release; lưu kết quả gắn với digest đó.
6. Phê duyệt và triển khai cùng digest lên production.
7. Ở thời điểm triển khai, xác minh chữ ký, provenance, digest, chính sách và trạng thái artifact.

```mermaid
flowchart TD
    A[Build một lần] --> B[Artifact digest D]
    B --> C[Provenance + SBOM + scan]
    C --> D[Registry bất biến]
    D --> E[Deploy staging theo digest D]
    E --> F[Kiểm thử và phê duyệt]
    F --> G[Deploy production theo digest D]
    G --> H[Theo dõi digest đang chạy]
```

Cấu hình môi trường như URL dịch vụ, feature flag hoặc tham số vận hành nên được quản lý riêng theo chính sách và không làm thay đổi nội dung artifact đã kiểm thử. Nếu cần tạo một artifact khác, hãy coi đó là một bản build mới và thực hiện lại các bước xác minh tương ứng.

Kiểm soát tại thời điểm deploy rất quan trọng. Việc xác minh chỉ trong CI không đủ nếu artifact có thể bị thay thế sau khi CI kết thúc. Hệ thống release hoặc admission controller cần kiểm tra artifact thực tế sắp được triển khai và từ chối digest không đáp ứng chính sách.

## 11. Quản lý lỗ hổng và thay đổi trong artifact

Artifact có thể tồn tại trong registry lâu sau khi phiên bản mới được phát hành. Khi một dependency có lỗ hổng mới, nhóm cần biết artifact nào chứa dependency đó và artifact nào đang chạy trong production.

Một quy trình xử lý gồm:

1. Nhận cảnh báo lỗ hổng hoặc phát hiện mới từ công cụ quét.
2. Tìm các SBOM, provenance và digest liên quan để xác định artifact bị ảnh hưởng.
3. Đối chiếu với danh sách deployment để biết môi trường và dịch vụ đang sử dụng artifact.
4. Đánh giá khả năng khai thác, mức phơi lộ, quyền và tác động của tài sản bị ảnh hưởng.
5. Cập nhật dependency hoặc cấu hình, tạo artifact mới và chạy kiểm tra cần thiết.
6. Triển khai artifact đã sửa, xác minh digest đang chạy và theo dõi kết quả.
7. Xử lý artifact cũ theo chính sách lưu giữ; ngăn chúng được triển khai trở lại ngoài ý muốn.

Không nên xóa ngay mọi artifact cũ khi có cảnh báo nếu chúng cần cho điều tra, rollback hoặc yêu cầu lưu giữ. Cần đánh dấu trạng thái không được triển khai, cách ly hoặc thu hồi theo quy trình để tránh sử dụng nhầm nhưng vẫn giữ bằng chứng cần thiết.

## 12. Ứng phó khi artifact bị nghi ngờ xâm nhập

Các dấu hiệu có thể gồm digest thay đổi bất thường, chữ ký không hợp lệ, provenance không khớp repository hoặc builder, artifact chứa secret, dependency không được phê duyệt, image có tiến trình lạ hoặc registry ghi nhận thao tác push ngoài lịch triển khai.

Khi phát hiện, cần phối hợp với chủ sở hữu ứng dụng, nhóm build/release và nhóm bảo mật để:

- Xác định digest, tag, repository, thời điểm và nguồn phát hiện.
- Tạm ngăn artifact bị nghi ngờ được triển khai hoặc phân phối thêm theo quy trình ứng phó.
- Xác định các môi trường, dịch vụ và khách hàng đang sử dụng đúng digest đó.
- Bảo toàn log, provenance, attestation, SBOM, metadata registry và bằng chứng liên quan.
- Điều tra repository, dependency, runner, pipeline, secret và tài khoản registry để tìm điểm xâm nhập.
- Thu hồi hoặc xoay vòng credential, token và khóa ký nếu có khả năng bị lộ.
- Tạo artifact thay thế từ nguồn và môi trường build đã được xác minh; kiểm tra và triển khai theo quy trình khẩn cấp phù hợp.
- Xác minh các môi trường đã chuyển sang digest an toàn và theo dõi dấu hiệu tái xuất hiện.

Nếu khóa ký bị nghi ngờ lộ, cần thu hồi hoặc thay thế theo cơ chế quản lý khóa, xác định các chữ ký và attestation được tạo trong thời gian rủi ro, rồi đánh giá lại artifact liên quan. Không nên tin một artifact chỉ vì nó có chữ ký được tạo bởi khóa đã bị xâm phạm.

## 13. Ví dụ: bảo vệ container image của Orders API

Giả sử nhóm phát triển Orders API sử dụng repository Git, một số package bên thứ ba, pipeline CI và registry container nội bộ. Nhóm muốn phát hành image cho staging rồi production.

Quy trình được thiết kế như sau:

1. Pull request được review và hợp nhất vào nhánh phát hành. Thay đổi pipeline cũng phải được review.
2. Runner tạm thời checkout commit cụ thể, lấy dependency đã được pin và build image.
3. Pipeline quét dependency, kiểm tra secret, tạo SBOM và ghi nhận provenance gồm repository, commit, builder và tham số build.
4. Image được gắn digest và đẩy vào repository chỉ cho pipeline phát hành có quyền ghi. Tag phiên bản không được phép ghi đè.
5. Dịch vụ ký phát hành ký attestation gắn với digest. Khóa ký được quản lý riêng và pipeline chỉ được yêu cầu ký theo chính sách.
6. Staging triển khai image bằng digest. Kết quả kiểm thử được liên kết với digest đó.
7. Release gate xác minh chữ ký, danh tính builder, commit được phê duyệt, SBOM và kết quả kiểm tra trước khi production chấp nhận image.
8. Production triển khai đúng digest đã kiểm thử; hệ thống quan sát ghi nhận digest thực tế đang chạy.

Nếu tag `2.4.1` bị di chuyển sang image khác sau khi staging kiểm thử, production vẫn tham chiếu digest đã phê duyệt nên thay đổi tag không làm đổi nội dung được triển khai. Nếu registry ghi nhận một digest mới không có provenance hợp lệ, release gate từ chối artifact và tạo cảnh báo cho nhóm phụ trách.

Ví dụ cho thấy bảo vệ artifact là một chuỗi kiểm soát liên tục: kiểm soát nguồn và build, xác định nội dung, lưu trữ an toàn, phê duyệt, xác minh tại điểm triển khai và theo dõi nội dung đang chạy.

## 14. Những hiểu lầm thường gặp

- **“Mã nguồn đã review thì artifact chắc chắn an toàn.”** Runner, dependency, pipeline hoặc registry vẫn có thể bị can thiệp sau bước review.
- **“Tag phiên bản là định danh bất biến.”** Tag có thể được di chuyển hoặc ghi đè. Dùng digest để xác định nội dung cụ thể.
- **“Có chữ ký nghĩa là artifact an toàn.”** Chữ ký cần được xác minh theo danh tính tin cậy và chính sách; nó không chứng minh mã không có lỗ hổng.
- **“SBOM chứng minh không có lỗ hổng.”** SBOM liệt kê thành phần được nhận diện; cần kết hợp dữ liệu lỗ hổng, phạm vi quét và đánh giá khả năng khai thác.
- **“Chỉ cần quét artifact trước khi push.”** Artifact có thể bị thay đổi hoặc thay thế sau đó. Cần xác minh lại khi lấy và triển khai.
- **“Staging và production có thể build riêng mà vẫn tương đương.”** Hai lần build có thể dùng đầu vào hoặc môi trường khác nhau. Thúc đẩy cùng digest giúp giữ nguyên nội dung đã kiểm thử.
- **“Registry nội bộ mặc nhiên an toàn.”** Quyền ghi, xóa, đọc, tag và cấu hình registry vẫn cần được kiểm soát và giám sát.
- **“Artifact cũ có thể xóa ngay.”** Artifact cũ có thể cần cho rollback, điều tra hoặc nghĩa vụ lưu giữ. Hãy quản lý trạng thái và quyền triển khai theo chính sách.

## 15. Checklist bảo vệ build artifact

- [ ] Artifact có định danh rõ ràng và digest gắn với nội dung cụ thể chưa?
- [ ] Có thể truy vết artifact về repository, commit, dependency, builder và lần build không?
- [ ] Provenance hoặc attestation có được ký và gắn đúng digest không?
- [ ] Danh tính ký, khóa và quyền ký có được giới hạn, giám sát và có quy trình thu hồi không?
- [ ] SBOM có được tạo, lưu và liên kết với đúng artifact không?
- [ ] Runner được cô lập, pipeline được review và quyền build được giới hạn chưa?
- [ ] Dependency và base image có nguồn, phiên bản và digest được kiểm soát chưa?
- [ ] Secret có được loại khỏi artifact, log và cache không?
- [ ] Registry có phân quyền đọc/ghi/xóa, chính sách bất biến và log kiểm toán không?
- [ ] Cùng một digest đã được kiểm thử ở staging và triển khai lên production chưa?
- [ ] Hệ thống deploy có xác minh digest, chữ ký, provenance và chính sách trước khi chạy không?
- [ ] Có thể tìm các deployment đang sử dụng artifact bị ảnh hưởng khi có lỗ hổng hoặc sự cố không?
- [ ] Có quy trình cách ly artifact, bảo toàn bằng chứng, xoay vòng khóa và phát hành bản thay thế không?

## Kết luận

Build artifact là đầu ra có thể được triển khai và phân phối, vì vậy nó là tài sản quan trọng trong bề mặt tấn công và chuỗi cung ứng phần mềm. Khi định danh artifact bằng digest, bảo vệ môi trường build và registry, duy trì provenance và SBOM, xác minh chữ ký theo chính sách và thúc đẩy cùng một artifact qua các môi trường, đội ngũ có thể chứng minh nguồn gốc, phát hiện thay đổi trái phép, xác định phạm vi ảnh hưởng và giảm nguy cơ đưa mã không đáng tin cậy vào production.
