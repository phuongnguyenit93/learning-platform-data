# Lợi ích, chi phí vận hành và trường hợp nên sử dụng Sonatype Nexus Repository

## Mục tiêu bài học

Sau bài học, người học có thể:

1. Giải thích giá trị của **Sonatype Nexus Repository** trong chuỗi build và phát hành phần mềm, đặc biệt với Maven, npm và Docker.
2. Phân biệt lợi ích do **hosted**, **proxy** và **group repository** mang lại; nhận ra giới hạn của từng cơ chế.
3. Ước tính các nhóm chi phí triển khai và vận hành, từ dung lượng artifact đến sao lưu, bảo mật và nhân lực.
4. Quyết định khi nào nên triển khai Nexus, khi nào nên dùng dịch vụ artifact registry được quản lý, dựa trên nhu cầu thực tế.
5. Đề xuất các chỉ số và bước thử nghiệm để kiểm chứng hiệu quả trước khi mở rộng.

## 1. Vì sao cần một hệ thống quản lý artifact?

Trong CI/CD, **artifact** là đầu ra được tạo từ một quy trình build hoặc đóng gói để lưu trữ, kiểm thử, phân phối hoặc triển khai. Ví dụ:

| Hệ sinh thái | Artifact tiêu biểu | Nhu cầu thường gặp |
| --- | --- | --- |
| Java / Maven | Tệp JAR, WAR, POM và metadata | Quản lý thư viện nội bộ, phát hành bản release |
| JavaScript / npm | Gói npm và metadata phiên bản | Dùng lại package chung, kiểm soát nguồn cài đặt |
| Container / Docker | Manifest, layer và image theo tag hoặc digest | Phân phối image đến môi trường kiểm thử và production |
| Thành phần nhị phân khác | File ZIP, gói build hoặc định dạng được phiên bản Nexus hỗ trợ | Giữ đầu ra cần phát hành độc lập với mã nguồn |

Nếu mỗi pipeline tải dependency trực tiếp từ Internet rồi đưa artifact lên thư mục chia sẻ hoặc giữ tạm trên máy CI, tổ chức dễ gặp những vấn đề như: tải lặp lại, không biết bản build nào đã triển khai, phụ thuộc vào khả năng truy cập nguồn bên ngoài, phân quyền không nhất quán và khó khôi phục bản phát hành cũ.

Nexus Repository đóng vai trò **điểm quản lý và phân phối artifact tập trung**. Nó không thay thế hệ thống quản lý mã nguồn, công cụ build, CI server hay nền tảng triển khai; nó cung cấp kho lưu trữ và giao diện truy cập artifact để các công cụ đó phối hợp đáng tin cậy.

Ba kiểu repository cốt lõi giải quyết những nhu cầu khác nhau:

- **Hosted:** tổ chức tự xuất bản và quản lý artifact của mình, chẳng hạn thư viện Maven nội bộ hoặc Docker image do pipeline tạo ra.
- **Proxy:** Nexus làm trung gian đến repository bên ngoài và có thể lưu cache nội dung đã tải để phục vụ các lần truy cập tiếp theo. Nội dung chưa được cache vẫn có thể cần kết nối đến upstream.
- **Group:** cung cấp một địa chỉ đọc tổng hợp cho nhiều repository cùng định dạng tương thích, giảm số endpoint mà client phải cấu hình. Group không tự tạo một bản sao độc lập của toàn bộ nội dung.

Ví dụ luồng làm việc điển hình:

```mermaid
flowchart LR
    DEV["Lập trình viên / CI build"] -->|Tải dependency| GRP["Nexus: group (đọc)"]
    GRP --> HOST["Hosted: gói nội bộ"]
    GRP --> PROXY["Proxy: cache gói bên ngoài"]
    PROXY --> UP["Maven Central / npm registry / nguồn phù hợp"]
    DEV -->|Publish artifact đã build| HOST
    DEP["CI/CD triển khai"] -->|Lấy artifact theo phiên bản hoặc digest| GRP
```

*Sơ đồ mang tính khái niệm. Maven, npm và Docker cần repository/endpoint phù hợp với từng định dạng; cách cấu hình Docker registry, connector và group phụ thuộc phiên bản Nexus và hạ tầng mạng.*

## 2. Lợi ích có thể đo lường

### 2.1. Tăng tính ổn định và giảm phụ thuộc vào dịch vụ bên ngoài

Khi nhiều build liên tục sử dụng cùng một dependency công khai, proxy repository có thể phục vụ bản đã cache từ mạng nội bộ. Điều này giảm số lần tải từ upstream, tiết kiệm lưu lượng Internet và hạn chế một phần tác động khi upstream chậm.

**Ví dụ:** 40 runner CI cùng cần một phiên bản thư viện Maven. Thay vì để mỗi runner trực tiếp tải từ nguồn công khai, chúng truy cập Maven proxy tại Nexus. Sau khi nội dung được cache, các lần yêu cầu phù hợp có thể lấy từ Nexus.

**Giới hạn:** cache không biến Nexus thành bản sao đầy đủ của Internet. Dependency chưa từng tải, metadata cần làm mới hoặc nội dung hết hiệu lực vẫn có thể phụ thuộc upstream. Nếu chính Nexus ngừng hoạt động và mọi client chỉ biết một endpoint của nó, điểm tập trung này cũng trở thành điểm lỗi. Cần cân nhắc khả năng sẵn sàng của Nexus và quy trình dự phòng.

### 2.2. Quản lý phiên bản phát hành và truy xuất nguồn gốc

Hosted repository tạo một địa điểm rõ ràng để lưu artifact sau build. Pipeline phát hành có thể chỉ đến đúng tọa độ Maven, phiên bản npm hoặc digest Docker đã được kiểm thử, thay vì vô tình lấy bản mới nhất.

Một chuỗi truy xuất nên liên kết được:

```text
Commit / tag nguồn
    -> CI run + thông số build
    -> Artifact name + version + checksum/digest
    -> Kết quả kiểm thử / phê duyệt
    -> Môi trường và thời điểm triển khai
```

Nexus giữ và phân phối artifact; **thông tin commit, quy trình phê duyệt và lịch sử triển khai vẫn cần được CI/CD hoặc hệ thống quản trị phát hành ghi lại, liên kết**. Đối với Docker, digest thể hiện nội dung cụ thể đáng tin cậy hơn việc chỉ dựa vào tag có thể đổi đích. Đối với release Maven, cần áp dụng chính sách ngăn ghi đè nếu yêu cầu bất biến.

### 2.3. Dùng lại thư viện và artifact giữa các nhóm

Khi nhiều dịch vụ cùng dùng thư viện Java hoặc package npm nội bộ, việc xuất bản vào hosted repository làm rõ trách nhiệm phát hành và quan hệ phụ thuộc. Nhóm phát triển không cần sao chép file thủ công giữa các dự án.

Lợi ích lớn nhất xuất hiện khi **nhiều nhóm hoặc nhiều pipeline dùng chung một đầu ra**: build một lần, lưu bản đã kiểm thử, triển khai cùng artifact đó đến staging và production. Điều này giảm nguy cơ môi trường khác nhau dùng các binary được build lại bằng điều kiện khác nhau.

### 2.4. Tập trung quyền truy cập và chuẩn hóa kênh phân phối

Một Nexus được quản trị tốt có thể quy định ai được đọc, ai được publish, repository nào dành cho thử nghiệm và repository nào dành cho bản phát hành chính thức. Ví dụ:

- Runner CI của nhóm A được phép publish vào hosted repository của nhóm A.
- Job triển khai production chỉ được quyền đọc artifact đã phê duyệt.
- Tài khoản người dùng thông thường không có quyền xóa hoặc ghi đè release.
- Các secret đăng nhập được cấp qua secret manager hoặc biến bí mật của CI, có vòng đời và phạm vi tối thiểu.

Dùng TLS, tài khoản dịch vụ riêng và quyền tối thiểu giúp giảm rủi ro lộ thông tin hoặc thay đổi artifact trái phép. Những tính năng như SSO, đánh giá lỗ hổng, kiểm soát thành phần nâng cao hay tích hợp chính sách **phải được kiểm tra theo phiên bản, edition, giấy phép và sản phẩm Sonatype liên quan**; không nên mặc định rằng cài Nexus Repository là tự động có đầy đủ các khả năng bảo mật chuỗi cung ứng.

### 2.5. Hỗ trợ môi trường mạng có kiểm soát

Ở mạng doanh nghiệp hạn chế truy cập Internet, Nexus có thể là nơi tập trung chính sách truy cập nguồn artifact. Máy build chỉ giao tiếp với một số endpoint đã phê duyệt, trong khi quản trị viên kiểm soát proxy upstream và artifact nội bộ.

Với môi trường **cô lập hoàn toàn (air-gapped)**, proxy không thể tự tải gói mới qua mạng không tồn tại. Cần có quy trình đưa artifact đã kiểm tra vào vùng mạng đó, cùng bước xác minh checksum, nguồn gốc và phiên bản.

### 2.6. Quan sát và quản trị vòng đời artifact

Một đầu mối quản lý giúp các nhóm thống nhất cách đặt tên, phân chia repository, thời gian giữ bản snapshot, quyền xóa, chính sách lưu trữ và cảnh báo dung lượng. Khi artifact được lưu có quy tắc, doanh nghiệp có thể điều tra lỗi phát hành hoặc khôi phục một phiên bản cũ nhanh hơn.

Tuy nhiên, **xóa logic artifact không nhất thiết thu hồi ngay dung lượng vật lý**: tùy kiểu repository, blob store và phiên bản Nexus, quá trình dọn dẹp hoặc compact có thể cần tác vụ vận hành riêng. Phải xác minh mức sử dụng đĩa thực tế sau khi áp dụng retention.

## 3. Chi phí sở hữu và vận hành (TCO)

Việc quyết định có triển khai Nexus nên dựa trên **tổng chi phí sở hữu (Total Cost of Ownership, TCO)**, không chỉ giá máy chủ hoặc phí phần mềm. Có thể chia thành chi phí một lần, chi phí định kỳ và chi phí rủi ro.

| Nhóm chi phí | Điều cần tính | Khi nào tăng đáng kể? |
| --- | --- | --- |
| Phần mềm và giấy phép | Edition sử dụng, hỗ trợ kỹ thuật, tính năng hoặc sản phẩm bổ sung | Cần khả năng chỉ có trong gói trả phí, hỗ trợ doanh nghiệp |
| Hạ tầng tính toán | CPU, RAM, máy ảo/container, môi trường thử nghiệm và production | Concurrent build lớn, nhiều định dạng hoặc yêu cầu sẵn sàng cao |
| Lưu trữ chính | Artifact/layer, blob store, metadata, log, dữ liệu tạm và khoảng trống dự phòng | Image lớn, snapshot dày, không có retention phù hợp |
| Sao lưu và khôi phục | Bản backup nhất quán, lưu tại vị trí độc lập, kiểm thử restore | RPO/RTO chặt, dữ liệu quan trọng, nhiều bản sao |
| Mạng | Truyền dữ liệu giữa CI, Nexus, upstream và nơi triển khai; chi phí egress nếu có | Runner phân tán khu vực, tải image lớn, lưu trữ trên cloud |
| Nhân lực vận hành | Cài đặt, nâng cấp, phân quyền, monitoring, xử lý sự cố, rà soát dọn dẹp | Ít người chuyên trách, nhu cầu tuân thủ, nhiều nhóm sử dụng |
| Tích hợp và chuyển đổi | Đổi URL repository, cấu hình Maven/npm/Docker, chuyển artifact, huấn luyện đội ngũ | Hệ thống cũ có nhiều script, dependency và kho khác nhau |
| Rủi ro gián đoạn | Thời gian pipeline ngừng, phát hành trễ, sự cố dung lượng, sai cấu hình hoặc mất dữ liệu | Nexus là endpoint duy nhất cho mọi pipeline |

Một phép tính thực dụng:

```text
TCO năm đầu
  = Chi phí triển khai ban đầu
  + 12 × (hạ tầng + lưu trữ + sao lưu + mạng
          + giám sát + nhân công + giấy phép/hỗ trợ định kỳ)
  + Chi phí sự cố và dự phòng ước tính
```

Nếu cần triển khai nhiều node, đồng bộ hoặc dự phòng thảm họa, phải tính thêm chi phí kiến trúc và vận hành tương ứng. Không giả định rằng chỉ tăng số replica của container là đã đạt tính sẵn sàng cao; cần kiểm tra kiến trúc lưu trữ, cơ sở dữ liệu và khả năng HA được hỗ trợ ở phiên bản/edition sử dụng.

### 3.1. Dự báo dung lượng từ tốc độ sinh artifact

Dung lượng cần thiết phụ thuộc mạnh vào **tốc độ phát sinh dữ liệu mới thực**, **số ngày giữ lại** và **tỷ lệ dùng lại nội dung**. Một ước tính ban đầu:

```text
Dung lượng dữ liệu giữ lại
  ≈ Số artifact mới/ngày × Dung lượng mới trung bình/artifact
    × Số ngày retention
```

Giả sử doanh nghiệp tạo **20 Docker image/ngày** và mỗi image làm tăng thực sự **250 MB** dữ liệu lưu trữ, giữ lại 30 ngày:

- Dữ liệu mới mỗi ngày: 20 × 250 MB = **5 GB**.
- Dữ liệu giữ lại sau 30 ngày ở trạng thái ổn định: 5 × 30 = **150 GB**.
- Nếu dự trù thêm 50% headroom cho dao động, metadata, tác vụ vận hành và tăng trưởng ngắn hạn, bước khảo sát ban đầu là khoảng **225 GB lưu trữ chính**.
- **Backup nằm ngoài 225 GB này** và phải được định cỡ theo chính sách bản sao, retention backup và khả năng phục hồi.

Đây là ví dụ tính toán, không phải thông số khuyến nghị của Sonatype. Docker layer có thể được chia sẻ giữa image, nên tổng kích thước image mà client hiển thị khác với phần dữ liệu vật lý tăng thêm. Ngược lại, metadata, tệp tạm, log, artifact Maven/npm và quá trình dọn dẹp chưa thu hồi đĩa có thể làm mức sử dụng thực lớn hơn ước tính.

Cách dự báo đáng tin cậy hơn là đo mức sử dụng thực sau 1–2 chu kỳ build/phát hành, tách dữ liệu theo repository và điều chỉnh retention trước khi đĩa gần đầy.

### 3.2. Ví dụ ngân sách minh họa

Giả sử một môi trường Nexus quy mô nhỏ đã có phương án backup và chịu chi phí mỗi tháng như sau. **Các mức tiền chỉ là giả định để luyện cách tính, không phải báo giá thị trường.**

| Khoản mục | Giả định | Chi phí/tháng |
| --- | --- | ---: |
| Máy chủ hoặc compute | Khoản ngân sách quy đổi | 120 USD |
| Lưu trữ chính | Khoản ngân sách quy đổi | 50 USD |
| Lưu trữ backup | Khoản ngân sách quy đổi | 15 USD |
| Mạng | Băng thông/egress được tính phí | 20 USD |
| Nhân lực | 6 giờ/tháng × 40 USD/giờ | 240 USD |
| Giám sát | Khoản ngân sách quy đổi | 15 USD |
| **Tổng định kỳ minh họa** | **Chưa tính license và chi phí một lần** | **460 USD** |

Tổng định kỳ theo giả định là **5.520 USD/năm**. Đây mới là một phần TCO: chưa gồm công tích hợp ban đầu, giấy phép có thể phát sinh, hạ tầng dự phòng, chi phí tăng trưởng hoặc tác động khi bị gián đoạn.

**Cách đánh giá giá trị:** thay vì so “460 USD với 0 USD”, hãy so với chi phí của lựa chọn thay thế, bao gồm thời gian xử lý dependency lỗi, băng thông tải lặp, vận hành các kho rời rạc và thời gian điều tra/khôi phục artifact. Nếu doanh nghiệp đã có registry được quản lý nằm trong nền tảng CI/cloud, phần chi phí bổ sung của lựa chọn đó có thể thấp hơn tự vận hành Nexus.

### 3.3. Chi phí và lợi ích dễ bị đếm sai

- **Cache hit không đồng nghĩa tiết kiệm bằng đúng số byte cache nhân giá Internet.** Chi phí lưu lượng phụ thuộc vị trí runner, upstream và quy tắc tính phí mạng; truy cập nội bộ vẫn có tải mạng và chi phí hệ thống.
- **Có Nexus không làm mọi build tái lập được.** Build tái lập còn cần khóa phiên bản dependency, kiểm soát image nền, cấu hình toolchain và lưu metadata.
- **Retention quá ngắn có thể hạ chi phí đĩa nhưng khiến rollback thất bại.** Cần giữ các artifact vẫn đang chạy ở production hoặc còn nằm trong cửa sổ khôi phục.
- **Backup chưa được restore thử không chứng minh khả năng khôi phục.** Cần xác minh có thể khôi phục nhất quán cả nội dung artifact và metadata/cơ sở dữ liệu liên quan.
- **Một endpoint tập trung giảm công cấu hình client nhưng tăng mức độ phụ thuộc vào dịch vụ chung.** Tính cả monitoring, khôi phục và quy trình vận hành khi Nexus lỗi.

## 4. Khi nào nên sử dụng Nexus?

### 4.1. Phù hợp rõ rệt

| Trường hợp | Giá trị chính | Điều kiện cần kiểm chứng |
| --- | --- | --- |
| Nhiều nhóm cùng dùng thư viện Maven hoặc npm nội bộ | Hosted repository quản lý phiên bản và quyền publish thống nhất | Quy ước tên, quyền sở hữu, chính sách release/snapshot |
| Nhiều pipeline cần dependency công khai giống nhau | Proxy/cache giảm tải upstream và chuẩn hóa endpoint | Tỷ lệ cache hit thực tế, chính sách refresh, khả năng upstream |
| CI xây dựng và phân phối Docker image cho nhiều môi trường | Một nguồn artifact đã build, phân phối theo tag/digest | Tương thích registry/client, TLS, network/port, retention |
| Doanh nghiệp dùng đồng thời Maven, npm, Docker | Quản trị tập trung nhiều hệ sinh thái | Từng định dạng có repository và quy trình riêng |
| Mạng nội bộ hạn chế egress | Kiểm soát tập trung nguồn tải và artifact được cho phép | Quy trình nhập gói, chính sách bảo mật, xử lý cache miss |
| Cần truy xuất và rollback chính xác | Giữ artifact theo phiên bản đã kiểm thử | Thời gian lưu đủ dài, liên kết CI run với triển khai, restore |

Ở những trường hợp này, Nexus phát huy tác dụng khi **được dùng như một phần chuẩn của pipeline**, có quy tắc publish, pull, retention và phân quyền chung. Một server Nexus được cài lên nhưng các pipeline vẫn tiếp tục tải từ nhiều nguồn tự phát sẽ không đạt phần lớn lợi ích mong đợi.

### 4.2. Chưa chắc cần tự vận hành Nexus

- **Một ứng dụng nhỏ trên một nền tảng cloud duy nhất:** registry/package service được nền tảng quản lý có thể đơn giản hơn, nhất là khi tích hợp sẵn IAM, CI/CD và backup.
- **Nhóm chỉ publish rất ít artifact, ít dùng lại:** chi phí quản trị một dịch vụ riêng có thể vượt lợi ích trước mắt.
- **Doanh nghiệp yêu cầu nền tảng hoàn toàn managed, ít nhân sự vận hành:** cần so sánh dịch vụ đăng ký sẵn với phương án thuê ngoài vận hành, thay vì mặc định phải tự dựng server.
- **Chỉ cần lưu tệp lớn như dữ liệu thô hoặc tài sản media:** object storage có thể phù hợp hơn; artifact repository giải quyết thêm metadata, dependency và giao thức gói, không phải kho chứa mọi loại dữ liệu.
- **Chỉ cần quét lỗ hổng phần mềm:** Nexus Repository riêng lẻ không thay thế công cụ SCA, quét image, quản lý SBOM hoặc kiểm tra chữ ký. Cần chọn công cụ bảo mật tương ứng.

Các dịch vụ như registry đi kèm GitHub/GitLab hoặc cloud artifact registry cũng là phương án cần đánh giá. So sánh theo hệ sinh thái được hỗ trợ, tính năng, kiểm soát truy cập, vị trí dữ liệu, độ sẵn sàng, chi phí mạng và công vận hành; không dựa duy nhất vào số lượng loại package.

### 4.3. Tình huống ra quyết định

**Tình huống A — nhóm nhỏ, hạ tầng đơn giản.** Một nhóm xây một ứng dụng container, CI/CD và production cùng nằm trong một dịch vụ cloud; chỉ cần private image registry. Nếu dịch vụ cloud đã có registry với quyền truy cập và chính sách lưu giữ đáp ứng yêu cầu, có thể **chưa cần Nexus riêng**. Khi xuất hiện nhiều nguồn Maven/npm hoặc yêu cầu mạng/phân quyền riêng, đánh giá lại.

**Tình huống B — nhiều sản phẩm, nhiều ngôn ngữ.** Mười nhóm có hàng chục pipeline Maven, npm và Docker, cùng phát hành thư viện nội bộ. Nexus đáng đưa vào thử nghiệm vì chuẩn hóa publish/pull, kiểm soát retention, giảm endpoint và hỗ trợ truy xuất phiên bản giữa các nhóm. Hiệu quả phải được xác minh bằng thời gian build, tỷ lệ lỗi tải package và thời gian khôi phục bản phát hành.

**Tình huống C — mạng kiểm soát chặt.** Các runner không được phép trực tiếp ra Internet. Nexus có thể tạo một điểm truy cập artifact qua proxy và hosted repository cho phép quản trị mạng dễ hơn. Nếu hệ thống không có Internet hoàn toàn, cần thêm bước nhập artifact ngoài băng và xác minh tính toàn vẹn; không mong proxy tự hoạt động offline ngay từ đầu.

**Tình huống D — kho artifact hiện có gây rủi ro.** Release JAR đang lưu trên máy Jenkins và image chỉ có trên runner. Khi runner bị xóa, nhóm không tái triển khai được phiên bản cũ. Hosted repository với retention, phân quyền, backup và thông tin build liên kết giúp giải quyết vấn đề cụ thể này. Trước khi chuyển, phải xác định cách di chuyển artifact cũ và quy trình rollback.

## 5. Bộ tiêu chí lựa chọn và thử nghiệm

Không có ngưỡng “trên N developer thì bắt buộc dùng Nexus”. Nên chấm **mức độ cần thiết** và **khả năng vận hành** bằng câu hỏi cụ thể:

| Câu hỏi | Dấu hiệu nghiêng về Nexus | Dấu hiệu nghiêng về giải pháp managed/sẵn có |
| --- | --- | --- |
| Có bao nhiêu hệ sinh thái package cần quản lý? | Maven, npm và Docker cùng được dùng ở nhiều nhóm | Chỉ một loại artifact, registry cloud đang đáp ứng đủ |
| Artifact nội bộ có được dùng lại rộng rãi? | Nhiều dự án phụ thuộc vào package do nhóm khác publish | Chủ yếu triển khai một ứng dụng độc lập |
| Cần kiểm soát nguồn phụ thuộc và egress đến mức nào? | Nhiều máy build bị giới hạn mạng hoặc cần endpoint tập trung | Truy cập upstream thông suốt, không có yêu cầu trung gian |
| Có thể vận hành một dịch vụ nền tảng không? | Có chủ sở hữu, monitoring, sao lưu và năng lực restore | Không có người trực hoặc không muốn gánh hạ tầng |
| Nếu Nexus dừng 1 giờ, điều gì xảy ra? | Có SLO, kế hoạch khôi phục và kiến trúc phù hợp | Không có năng lực duy trì dịch vụ tập trung quan trọng |
| Dữ liệu artifact cần được giữ bao lâu? | Có cửa sổ rollback, retention và nhu cầu kiểm toán rõ ràng | Nhu cầu ngắn hạn đã được dịch vụ hiện tại hỗ trợ |

Một **pilot hữu ích** chọn ít nhất một luồng tiêu biểu, ví dụ Maven dependency qua proxy, một thư viện nội bộ publish vào hosted và một Docker image được triển khai từ registry. Định nghĩa chỉ số trước và sau:

1. **Thành công build:** tỷ lệ pipeline lỗi vì dependency/artifact không truy cập được, không gộp với lỗi unit test.
2. **Độ trễ tải artifact:** thời gian tải package/image từ runner điển hình và mức thay đổi khi có cache.
3. **Tính truy xuất:** từ deployment có xác định được artifact version/digest, build run và commit tương ứng không?
4. **Chi phí thực:** tăng trưởng lưu trữ mỗi ngày, lượng truyền mạng và số giờ bảo trì.
5. **Khả năng khôi phục:** thực hiện một lần restore có kiểm chứng trên môi trường cách ly, ghi lại thời gian và dữ liệu phục hồi được.
6. **Kiểm soát quyền:** xác nhận job chỉ đọc không thể publish; job publish không có quyền quản trị/xóa ngoài phạm vi.

Sau pilot, chọn kiến trúc và chính sách theo kết quả đo được. Nếu số giờ vận hành và rủi ro dịch vụ tập trung cao hơn giá trị mang lại, có thể chọn giải pháp registry managed hoặc thu hẹp phạm vi Nexus.

## 6. Những yêu cầu vận hành cần dự toán ngay từ đầu

### 6.1. Cấu trúc repository và quyền

Tách repository theo định dạng và mục đích. Với Maven, thường phân biệt release và snapshot; với Docker, xem xét tách kho phát hành và thử nghiệm tùy chính sách. Dùng group để đơn giản hóa đường đọc khi cơ chế định dạng hỗ trợ, trong khi job publish trỏ đúng hosted repository được cấp quyền.

Không để CI dùng tài khoản quản trị. Secret nằm trong hệ thống quản lý bí mật; thiết lập quy trình xoay vòng, vô hiệu hóa và kiểm tra quyền định kỳ.

### 6.2. Retention và chính sách dọn dẹp

Quy định thời hạn giữ cho snapshot, bản thử nghiệm, release và image còn được triển khai. **Không xóa artifact chỉ vì nó cũ** nếu production vẫn cần rollback hoặc quy định lưu trữ yêu cầu giữ. Theo dõi hiệu quả sau cleanup bằng dung lượng đĩa và dung lượng blob thực; kiểm tra tác động của tác vụ compact/dọn rác theo phiên bản Nexus.

### 6.3. Sao lưu, phục hồi và nâng cấp

Xác định **RPO** (mức dữ liệu có thể chấp nhận mất) và **RTO** (thời gian khôi phục mục tiêu) theo mức quan trọng của pipeline. Sao lưu phải bao gồm các thành phần cần để khôi phục nhất quán: blob/data và metadata hoặc cơ sở dữ liệu liên quan, theo phương án được hỗ trợ ở phiên bản triển khai. Cất bản sao tại vị trí có rủi ro độc lập với hệ thống chính và thử restore theo định kỳ.

Kiểm tra khả năng tương thích của phiên bản trước nâng cấp; dự kiến cửa sổ bảo trì và phương án rollback phù hợp. Nếu có yêu cầu HA, xem kỹ hỗ trợ và điều kiện vận hành của phiên bản/edition thay vì giả định một node là đủ cho production.

### 6.4. Giám sát và xử lý sự cố

Các tín hiệu nên có: tình trạng truy cập endpoint, lỗi 4xx/5xx theo ngữ cảnh, độ trễ tải artifact, dung lượng/IO đĩa, khả năng truy cập upstream, lỗi tác vụ cleanup/backup và thời hạn chứng chỉ TLS. Cần có runbook cho ít nhất ba sự cố thường gặp:

- **Build không kéo được dependency:** kiểm tra quyền, URL/group, kết nối upstream, tình trạng cache, DNS/TLS và log liên quan.
- **Đĩa sắp đầy:** xác định repository tăng trưởng nhanh, xem chính sách retention, kiểm tra tác vụ dọn dẹp và tăng dung lượng an toàn trước khi dữ liệu hỏng hoặc dịch vụ dừng.
- **Không tìm thấy release cần rollback:** kiểm tra version/digest, quyền, retention và bản backup; nếu không có artifact đã lưu hoặc bản sao phục hồi được, Nexus không thể tái tạo đầu ra chỉ từ tên phiên bản.

## 7. Sai lầm cần tránh

| Nhận định dễ nhầm | Cách hiểu đúng |
| --- | --- |
| “Cài Nexus là dependency tự an toàn.” | Nexus là thành phần lưu trữ/phân phối. Vẫn cần quản lý nguồn đáng tin cậy, cập nhật lỗ hổng, quét và chính sách phát hành phù hợp. |
| “Dùng proxy là không phụ thuộc Internet nữa.” | Proxy chỉ đáp ứng offline với dữ liệu còn dùng được trong cache; dependency mới hoặc metadata cần làm mới có thể cần upstream. |
| “Tag Docker đảm bảo đã triển khai đúng binary.” | Tag có thể trỏ sang nội dung khác; digest giúp định danh image cụ thể. |
| “Artifact đã vào Nexus thì luôn khôi phục được.” | Retention, tính toàn vẹn dữ liệu, backup và thử restore quyết định khả năng khôi phục. |
| “Xóa artifact sẽ giảm dung lượng đĩa ngay lập tức.” | Có thể cần dọn blob, compact hoặc quy trình khác để thu hồi dung lượng vật lý. |
| “Một Nexus luôn rẻ hơn registry managed.” | Cần so đủ compute, storage, license, nhân công, backup, mạng và rủi ro gián đoạn. |

## 8. Bài tập áp dụng

**Bài tập 1 — Đề xuất kiến trúc.** Một công ty có 12 nhóm, 100 pipeline CI mỗi ngày, dùng Maven và Docker. Phần lớn pipeline tải cùng 30 thư viện công khai; 4 nhóm còn phát hành thư viện nội bộ. Hãy phác thảo các hosted/proxy/group repository cần khảo sát, chọn quyền cho job đọc và job publish, và nêu ít nhất ba chỉ số để đo giá trị pilot.

*Gợi ý:* proxy Maven cho dependency bên ngoài, hosted Maven cho thư viện nội bộ, repository Docker phù hợp cho image công ty; quyền đọc/publish tách biệt. Kiểm tra nhu cầu Docker proxy/group riêng và cách cấu hình endpoint theo phiên bản. Đo lỗi download, độ trễ, dung lượng tăng và khả năng truy xuất artifact.

**Bài tập 2 — Tính chi phí và rủi ro.** Với mức chi phí minh họa 460 USD/tháng ở phần 3.2, giả sử phương án managed phù hợp có chi phí trọn gói 320 USD/tháng trong cùng phạm vi chức năng. Tính chênh lệch theo năm, sau đó liệt kê những điều cần xác minh trước khi kết luận phương án nào kinh tế hơn.

*Lời giải tham khảo:* chênh lệch định kỳ là (460 − 320) × 12 = **1.680 USD/năm**, chưa tính tích hợp ban đầu, chi phí phát sinh theo lưu lượng/lưu trữ, khả năng HA, bảo mật, thời gian hỗ trợ và chi phí di chuyển. Số chênh lệch đơn thuần chưa chứng minh giải pháp managed đáp ứng mọi yêu cầu về giao thức, dữ liệu hoặc mạng nội bộ.

**Bài tập 3 — Lập tiêu chí quyết định.** Nhóm triển khai một dịch vụ nhỏ chỉ cần Docker registry trên cùng cloud với CI. Hãy viết ba điều kiện khiến bạn chọn registry managed trước; viết thêm hai thay đổi về nhu cầu có thể khiến nhóm cần đánh giá Nexus ở giai đoạn sau.

*Gợi ý:* registry managed đã tích hợp IAM/CI, có backup/availability phù hợp, giảm công vận hành. Nhu cầu thay đổi có thể gồm mở rộng sang Maven/npm nội bộ hoặc yêu cầu proxy, phân phối artifact qua nhiều mạng/hệ thống.

## 9. Kết luận

**Nexus Repository tạo giá trị mạnh nhất khi artifact là tài sản dùng chung của nhiều pipeline và cần được quản lý nhất quán từ build đến phát hành.** Hosted giải quyết xuất bản nội bộ; proxy hỗ trợ truy cập dependency có cache; group giảm độ phức tạp đường đọc. Giá trị đó đi kèm chi phí hạ tầng, lưu trữ, sao lưu, nâng cấp, bảo mật và nhân sự vận hành.

Quyết định triển khai nên bắt đầu từ **bài toán có thể đo**, chính sách lưu giữ và rollback, nhu cầu mạng, phương án thay thế hiện có và năng lực vận hành. Chạy pilot với workload thật, đo cả lợi ích lẫn TCO, sau đó mới mở rộng Nexus thành dịch vụ nền tảng cho CI/CD.
