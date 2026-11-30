# Đánh giá mức phù hợp của thư viện: có mặt trên Maven Central không đồng nghĩa với chất lượng

Maven Central là kho phân phối thư viện phổ biến trong hệ sinh thái JVM. Việc một artifact có thể tìm thấy và tải được từ Central giúp người dùng xác định tọa độ `groupId:artifactId:version` (GAV), xem POM và tích hợp qua Maven hoặc Gradle. Nhưng **khả năng xuất bản và truy xuất không phải là chứng nhận rằng thư viện an toàn, được bảo trì tốt, có giấy phép phù hợp, hoặc giải quyết đúng bài toán của dự án**.

Trong chương **Tra cứu artifact** của module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, người học đã có bối cảnh về GAV, namespace, POM, chữ ký artifact và phát hành qua Maven, Gradle, CI/CD. Bài này tiếp nối ở góc nhìn **người tiêu thụ thư viện**: chọn phiên bản nào, có nên đưa thư viện vào hệ thống không, và cần lưu những bằng chứng gì để quyết định có thể được kiểm tra lại.

## 1. Central xác nhận điều gì, và không xác nhận điều gì?

Khi một phiên bản xuất hiện trên Central, người dùng thường có thể tra cứu các tệp đã được phát hành và metadata liên quan; nhà phát hành phải đi qua cơ chế tài khoản, namespace và quy trình xuất bản mà hệ thống áp dụng. Từ đó, ta có **điểm khởi đầu cho việc kiểm tra nguồn gốc**. Chỉ riêng sự hiện diện của artifact chưa thể thay thế đánh giá kỹ thuật, bảo mật, giấy phép hoặc vận hành.

| Tín hiệu quan sát được | Có thể kết luận hợp lý | Chưa thể kết luận |
| --- | --- | --- |
| Tìm thấy GAV trên Central | Một phiên bản có tọa độ đó đã được xuất bản lên kho | Thư viện hoạt động đúng hoặc không chứa mã độc |
| POM có tên dự án, URL, SCM, license | Nhà phát hành khai báo metadata để nhận diện và sử dụng | Các URL, quyền tác giả và điều kiện license đã được kiểm chứng độc lập |
| Có sources JAR/Javadoc JAR | Có thêm tài liệu và nguồn để đọc/đối chiếu | Binary chắc chắn được tạo từ đúng nguồn đó hoặc tài liệu đầy đủ, chính xác |
| Có chữ ký `.asc` | Có vật liệu để kiểm tra chữ ký của tệp tương ứng | Khóa ký đã được liên kết đáng tin cậy với đúng người phát hành, hay thư viện không có lỗ hổng |
| Tải được dependency bằng Maven/Gradle | Artifact có thể được phân giải trong môi trường đang thử | Nó tương thích với toàn bộ ứng dụng, mọi môi trường hoặc tải sản xuất |
| Có nhiều bản phát hành/lượt tải | Có dấu hiệu sử dụng hoặc hoạt động xuất bản | Không còn lỗi bảo mật; phổ biến đồng nghĩa với chất lượng |

**Namespace có thể giúp giảm rủi ro mạo danh, nhưng quyền xuất bản dưới một namespace không phải là kiểm định độc lập về chất lượng mã.** Tên artifact giống một thư viện nổi tiếng cũng chưa đủ để xác nhận tác giả: cần đối chiếu nguồn chính thức, đường dẫn repository mã nguồn, tài liệu và thông tin bản phát hành.

Một thư viện tốt trong dự án A có thể không phù hợp dự án B. Chẳng hạn thư viện hỗ trợ Java 17, dùng JNI hoặc kéo theo framework lớn có thể hợp lý ở máy chủ, nhưng không phù hợp ứng dụng Android hay hệ thống giới hạn dung lượng và JDK.

## 2. Bắt đầu bằng yêu cầu của dự án

Trước khi so sánh các artifact, xác định các tiêu chí chấp nhận bằng ngôn ngữ kiểm chứng được:

- **Nhu cầu chức năng:** API nào cần dùng, dữ liệu đầu vào/đầu ra, trường hợp biên, tính năng bắt buộc và không cần thiết.
- **Môi trường:** Java/JDK tối thiểu, Android hay server JVM, Kotlin/Scala, hệ điều hành, CPU, native dependencies, môi trường mạng và cơ chế đóng gói.
- **Thuộc tính phi chức năng:** giới hạn độ trễ, thông lượng, bộ nhớ, kích thước JAR, tính đồng thời, xử lý lỗi và yêu cầu bảo mật.
- **Ràng buộc tổ chức:** giấy phép được phép dùng, khả năng truy vết bản phát hành, chính sách cập nhật, hạn chế dữ liệu, nhu cầu hỗ trợ dài hạn.
- **Khả năng vận hành:** có cần logging/metrics, cấu hình proxy, chạy offline, cách xử lý lỗi thời, chính sách đổi phiên bản và mức độ phụ thuộc vào nhà cung cấp.

Ví dụ: một dịch vụ Java 17 cần đọc JSON từ đối tác, kích thước payload tối đa vài MB, không cho phép thực thi script, chạy trên Linux không có thư viện native và yêu cầu license được pháp chế chấp nhận. Với trường hợp này, việc một codec đọc JSON rất nhanh trong benchmark của nhà phát hành chỉ là **một** tín hiệu; API an toàn, phiên bản JDK, hành vi xử lý đầu vào xấu, bộ nhớ và license mới quyết định có thể sử dụng hay không.

Có thể ghi điều kiện tiên quyết thành danh sách **đạt/không đạt** trước khi cho điểm. Một ứng viên không đáp ứng điều kiện bắt buộc phải bị loại hoặc được đánh dấu cần xử lý, dù điểm tổng thể cao.

## 3. Xác minh đúng artifact và đúng nguồn phát hành

### 3.1. Tìm đúng tọa độ, phiên bản và biến thể

Khi tra cứu trên giao diện Maven Central (chẳng hạn <https://central.sonatype.com/>), ghi lại tối thiểu `groupId`, `artifactId`, phiên bản dự định dùng và loại artifact (`jar`, `pom`, `aar` hoặc biến thể khác). Đối chiếu:

1. **Tên nguồn chính thức:** trang chủ, repository mã nguồn hoặc tài liệu nhà phát triển có công bố đúng GAV đó không?
2. **Thông tin trong POM:** `groupId`, `artifactId`, `version`, `name`, `description`, `url`, `licenses`, `developers`, `scm` có nhất quán và có thể kiểm tra lại không?
3. **Phiên bản:** đó là bản stable, preview, milestone hay release candidate? Có thông báo lỗi hoặc hướng dẫn migration không?
4. **Artifact thực tế:** JAR chính, POM, nguồn và Javadoc có đủ cho nhu cầu? Có classifier hoặc artifact theo nền tảng cần tải riêng không?
5. **Dấu hiệu giả mạo:** tọa độ khác vài ký tự, namespace lạ, đường dẫn SCM trỏ tới repository không có lịch sử liên quan, tài liệu và release note không thống nhất.

Đừng chỉ tìm bằng `artifactId`: hai nhóm khác nhau có thể xuất bản cùng một tên. Với môi trường JVM, cần kiểm tra **đúng cặp GAV và phiên bản** mà build sử dụng, vì phiên bản mới hơn có thể thay API, behavior hoặc rủi ro phụ thuộc.

Ví dụ giả định xuyên suốt: đội kỹ thuật cân nhắc thư viện **minh họa** `org.example:sample-codec:1.4.0`. Đây là tọa độ dùng để trình bày cách làm, **không phải khẳng định artifact có thật trên Maven Central**.

### 3.2. Phân biệt metadata tự khai báo với bằng chứng độc lập

POM và README là đầu mối tốt để tìm bằng chứng, nhưng phần lớn nội dung do bên xuất bản cung cấp. Khi quyết định quan trọng, cần kiểm chứng chéo với:

| Nội dung cần xác minh | Bằng chứng nên tìm |
| --- | --- |
| Quyền sở hữu và nguồn gốc | Đường dẫn chính thức từ website/repository dự án tới GAV; lịch sử tag, release, tác giả và nhóm bảo trì |
| Phiên bản được phát hành từ mã nguồn nào | Tag hoặc commit tương ứng, release note, quy trình build, provenance/attestation nếu có |
| Tính nguyên vẹn của tệp | Chữ ký hoặc checksum đã đối chiếu với nguồn đáng tin cậy; cơ chế xác minh dependency của build |
| Giấy phép | Tệp LICENSE và các thành phần phân phối, nội dung POM, điều khoản từ upstream; rà soát cả dependency bắc cầu |
| Tình trạng bảo trì | Issue, pull request, lịch sử sửa lỗi, chính sách hỗ trợ, thông tin CVE/advisory của phiên bản liên quan |

**Checksum và chữ ký có phạm vi khác nhau.** Checksum giúp phát hiện tệp thay đổi so với một giá trị đối chiếu; nếu cả tệp lẫn checksum đều lấy từ cùng nguồn không đáng tin, checksum chưa xác lập tác giả. Chữ ký mật mã chỉ tăng độ tin cậy về người ký khi khóa công khai và quan hệ giữa khóa với nhà phát hành đã được xác minh. Một chữ ký hợp lệ không đảm bảo mã không độc hại.

## 4. Đánh giá mức phù hợp về kỹ thuật bằng thử nghiệm

Đọc danh sách tính năng chưa đủ: lựa chọn thư viện đưa vào production cần một phép thử với yêu cầu thực tế.

### 4.1. Khả năng tương thích

Kiểm tra các điểm sau bằng tài liệu và chạy thử:

- **JDK và bytecode:** phiên bản Java yêu cầu, thử biên dịch và chạy trên đúng runtime triển khai; tránh suy ra hỗ trợ chỉ từ ngôn ngữ của ví dụ.
- **API và binary compatibility:** có phá vỡ public API hoặc ABI so với phiên bản đang dùng không? Với Kotlin, kiểm tra metadata, coroutine và khả năng liên thông Java/Kotlin.
- **Dependency graph:** có xung đột phiên bản của thư viện chung, framework, logging, JSON hay bytecode không?
- **Nền tảng:** Android API level, GraalVM native image, OSGi/JPMS, native/JNI, CPU architecture hoặc proxy nếu liên quan.
- **Tài nguyên và vận hành:** tốc độ khởi động, chiếm RAM, thread, file descriptor, timeout, xử lý input lỗi, khả năng đóng tài nguyên và logging.

Một POC nhỏ nên có cả đường đi thành công, đầu vào xấu, tình huống biên và tình huống lỗi. Đừng dựa hoàn toàn vào benchmark của tác giả: tải thử nghiệm, JVM flags, kích thước dữ liệu và mẫu gọi API phải gần với ứng dụng thật.

### 4.2. Bài thử tối thiểu

Giả sử ứng dụng cần parse JSON theo schema đã biết:

1. Tích hợp ứng viên vào module thử nghiệm riêng với **phiên bản cố định**.
2. Chạy bộ dữ liệu hợp lệ, thiếu trường, dữ liệu sai kiểu, payload quá lớn, chuỗi Unicode, đầu vào không hợp lệ.
3. Kiểm tra lỗi trả về: có rõ ràng, nhất quán, không để lộ dữ liệu nhạy cảm và có thể xử lý được không?
4. Đo thời gian, bộ nhớ và mức phân bổ object trên cùng môi trường cho các ứng viên.
5. Thử cập nhật từ phiên bản hiện có hoặc từ phiên bản trước của thư viện; ghi các thay đổi API và bước migration.

Kết quả nên gồm **điều kiện thử, phiên bản, dữ liệu kiểm thử và số liệu đo**, để tránh kết luận chung chung kiểu “thư viện A nhanh hơn”. Khi benchmark có nhiễu, cần lặp lại phép đo và xem sai khác có đủ quan trọng với ứng dụng không.

## 5. Phụ thuộc bắc cầu, bảo mật và giấy phép

Một dependency có thể kéo theo hàng chục thư viện khác. Đánh giá chỉ JAR chính sẽ bỏ sót một phần lớn diện tích tấn công và chi phí bảo trì.

### 5.1. Kiểm tra dependency graph với Maven

Ví dụ thêm dependency minh họa vào `pom.xml` của ứng dụng thử nghiệm:

~~~xml
<dependency>
  <groupId>org.example</groupId>
  <artifactId>sample-codec</artifactId>
  <version>1.4.0</version>
</dependency>
~~~

Sau khi thay bằng **GAV có thật đã xác minh**, chạy trong module ứng dụng:

~~~bash
mvn dependency:tree
mvn dependency:tree -Dincludes=org.example:sample-codec
~~~

Bảng phụ thuộc được giải quyết cho biết phiên bản nào thực sự có trên classpath, thông tin scope và quan hệ bắc cầu. Lọc theo một `groupId:artifactId` giúp tìm đường đi gây xung đột; muốn xem toàn cảnh, cần chạy lệnh không lọc. Kết quả còn phụ thuộc dependency management, profiles và phiên bản Maven/plugin hiện hành.

Một phụ thuộc được khai báo là `1.4.0` chưa chắc giải thích đầy đủ runtime nếu BOM hoặc dependency management, exclusions, version mediation và các module khác tác động đến phiên bản cuối cùng. Cần đánh giá **đồ thị đã resolve**, không chỉ đoạn XML vừa thêm.

### 5.2. Kiểm tra với Gradle

Ví dụ `build.gradle.kts`:

~~~kotlin
dependencies {
    implementation("org.example:sample-codec:1.4.0")
}
~~~

Với một ứng dụng JVM dùng cấu hình `runtimeClasspath`:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency sample-codec --configuration runtimeClasspath
~~~

Trên Windows có thể dùng `gradlew.bat`. Kết quả `dependencies` cho biết graph theo configuration; `dependencyInsight` giúp xác định vì sao một phiên bản được chọn. Với dự án Android hoặc plugin Gradle khác, tên configuration có thể khác; hãy kiểm tra đúng configuration được dùng khi build/chạy.

Khi cần tái lập build, ưu tiên phiên bản cố định, dependency locking và Gradle dependency verification (hoặc cơ chế xác minh tương đương phù hợp môi trường). Một bản phát hành có thể được tải từ mirror hoặc cache, nên cần biết repository thực tế và quy tắc thứ tự repository.

### 5.3. Đánh giá bảo mật đúng mức

Các thông tin cần khảo sát gồm:

- Advisory và lỗ hổng được công bố cho **đúng phiên bản** và đúng thành phần bắc cầu (CVE, GHSA, nguồn dữ liệu lỗ hổng hoặc công cụ SCA được tổ chức chấp nhận).
- Mức độ ảnh hưởng thực tế: có dùng đoạn mã dễ bị khai thác hay không, input có do đối tượng không tin cậy kiểm soát không, có biện pháp giảm thiểu không?
- Khả năng cập nhật: có bản vá và thời gian phản hồi sự cố? Có cách nâng cấp mà không phá vỡ ứng dụng?
- Rủi ro supply chain: nguồn mã, người bảo trì, bản phát hành bất thường, script/plugin chạy trong build, native code và quyền truy cập môi trường CI.

**Không tìm thấy CVE không chứng minh thư viện an toàn.** Dữ liệu lỗ hổng có thể chưa đầy đủ, sai cách ánh xạ tên gói hoặc chưa có báo cáo. Ngược lại, một CVE xuất hiện trong dependency graph cần được đánh giá về tính áp dụng, phạm vi sử dụng và mức độ phơi nhiễm trước khi quyết định xử lý. Công cụ quét chỉ tạo tín hiệu phục vụ điều tra.

Với artifact quan trọng, cân nhắc SBOM, bằng chứng build/provenance, đối chiếu mã nguồn và kiểm tra chữ ký. Đây là các biện pháp giảm rủi ro bổ sung; không thay thế review và chạy thử. Trong CI/CD, không ghi mật khẩu/khóa ký vào file commit công khai, và không cho phép phụ thuộc được cập nhật tự động ngoài kiểm soát.

### 5.4. Giấy phép và chi phí tuân thủ

Kiểm tra đồng thời giấy phép của artifact chính và dependency bắc cầu. Cần trả lời thư viện có phù hợp mô hình phân phối của sản phẩm hay không: ứng dụng nội bộ, dịch vụ SaaS, phần mềm nhúng, sản phẩm bán cho khách hàng, mã nguồn mở hay đóng. Một số giấy phép có nghĩa vụ cung cấp notice, giữ nguyên bản quyền, công bố sửa đổi hoặc điều kiện khi phân phối.

Nếu POM chỉ khai báo tên license nhưng thiếu tệp LICENSE, có nhiều license không rõ cách lựa chọn, hoặc nguồn gốc thành phần mâu thuẫn, hãy đánh dấu **cần xác minh**. Đây là vấn đề cần người có trách nhiệm về pháp lý/phần mềm nguồn mở rà soát theo chính sách tổ chức; không suy ra “dùng tự do” chỉ vì JAR tải được miễn phí.

## 6. Sức khỏe dự án và chi phí bảo trì dài hạn

Tình trạng dự án giúp dự báo chi phí sở hữu sau khi đưa dependency vào hệ thống. Các tín hiệu nên xem theo **chuỗi thời gian và ngữ cảnh**, tránh dùng một con số đơn lẻ:

| Khía cạnh | Câu hỏi cần trả lời | Điểm cần lưu ý |
| --- | --- | --- |
| Lịch sử phát hành | Có release note, tag, sửa lỗi tương ứng với bản phát hành không? | Không phát hành thường xuyên vẫn có thể hợp lý với thư viện ổn định, ít thay đổi |
| Bảo trì | Lỗi quan trọng có được phản hồi và giải quyết không? | Số lượng issue mở hoặc số sao không đủ để kết luận |
| Khả năng nâng cấp | Có semantic versioning rõ ràng, tài liệu migration, chính sách EOL không? | Bản `1.0` hoặc `2.0` tự nó không cam kết tương thích tuyệt đối |
| Quản trị | Ai sở hữu repository, ai review và có cơ chế công bố sự cố không? | Dự án chỉ có một maintainer có thể tạo rủi ro khi người đó ngừng hoạt động |
| Tài liệu | Có ví dụ dùng, API docs, FAQ, phạm vi hỗ trợ không? | Demo chạy được không chứng minh hành vi trong production |
| Hệ sinh thái | Có khả năng tích hợp với framework/JDK dự án đang dùng? | Nhiều lượt tải có thể đến từ dependency bắc cầu, không phản ánh mức phù hợp |

Khi thư viện đã có trong production, không nên diễn giải “đã lâu chưa release” như lỗi chắc chắn. Nếu thư viện nhỏ, ít thay đổi, có test tốt và không có vấn đề an ninh đã biết, lịch phát hành chậm có thể chấp nhận. Nhưng nếu dự án cần sửa một lỗi nghiêm trọng mà không có khả năng nhận bản vá, rủi ro duy trì sẽ tăng.

Đối với dependency có vai trò nền tảng, hãy tính cả phương án thay thế, chi phí migrate và mức độ khóa vào API độc quyền.

## 7. Bảng đánh giá có thể kiểm chứng

Sau khi loại những ứng viên vi phạm yêu cầu bắt buộc, có thể dùng ma trận trọng số để so sánh **các lựa chọn phù hợp cùng một bài toán**. Ví dụ dành cho dịch vụ JVM chạy production:

| Tiêu chí | Trọng số | Bằng chứng tối thiểu |
| --- | ---: | --- |
| Đáp ứng chức năng và API | 25% | POC, bộ test chức năng và trường hợp biên |
| Tương thích kỹ thuật | 20% | Chạy thử trên JDK/runtime mục tiêu, kiểm tra graph và hiệu năng |
| Bảo mật và chuỗi cung ứng | 20% | Quét và đánh giá advisory, nguồn phát hành, cập nhật và xác minh artifact |
| Bảo trì và nâng cấp | 15% | Lịch sử phát hành, release note, phản hồi lỗi, migration |
| License và tuân thủ | 10% | Kiểm tra license của bản chính và dependency bắc cầu |
| Vận hành và tài liệu | 10% | Hướng dẫn, khả năng quan sát, xử lý lỗi và quy trình hỗ trợ |
| **Tổng** | **100%** | |

Chấm mỗi tiêu chí từ `0` (không đáp ứng) đến `5` (đáp ứng rất tốt). Điểm quy đổi theo công thức:

~~~text
Điểm tổng (0..100) = Σ [trọng số (%) × điểm tiêu chí / 5]
~~~

Ví dụ giả định với hai thư viện A và B (số liệu **chỉ minh họa**, không phản ánh sản phẩm thật):

| Tiêu chí | Trọng số | A (0–5) | B (0–5) |
| --- | ---: | ---: | ---: |
| Đáp ứng chức năng/API | 25% | 4 | 5 |
| Tương thích kỹ thuật | 20% | 5 | 3 |
| Bảo mật/chuỗi cung ứng | 20% | 4 | 2 |
| Bảo trì/nâng cấp | 15% | 3 | 5 |
| License/tuân thủ | 10% | 5 | 4 |
| Vận hành/tài liệu | 10% | 4 | 4 |
| **Điểm tổng minh họa** | **100%** | **83** | **76** |

Với trọng số đã chọn, A có điểm cao hơn vì tương thích và các bằng chứng supply chain tốt hơn dù B có API và hoạt động bảo trì hấp dẫn. **Điểm không thay thế điều kiện bắt buộc**: nếu license của A thực ra không được phép dùng, A vẫn không đủ điều kiện cho dù đạt 83 điểm. Nếu B có lỗ hổng chưa được khắc phục với tác động không chấp nhận được, cần loại hoặc tìm phương án giảm thiểu rõ ràng trước khi dùng.

Trọng số phải gắn với bối cảnh: công cụ nội bộ thử nghiệm, thư viện mã hóa, SDK trên thiết bị nhúng và hạ tầng ngân hàng sẽ đặt ưu tiên khác nhau. Để tránh cảm tính, lưu liên kết bằng chứng và ghi rõ người ra quyết định, phiên bản, ngày kiểm tra, điều kiện áp dụng.

## 8. Quy trình quyết định từ tìm kiếm đến sử dụng trong CI/CD

Quy trình minh họa:

~~~mermaid
flowchart TD
    A["Xác định yêu cầu và tiêu chí bắt buộc"] --> B["Tìm ứng viên theo tên, GAV và nguồn chính thức"]
    B --> C["Đối chiếu POM, repository, release và phiên bản"]
    C --> D{"Nguồn gốc và điều kiện bắt buộc đạt?"}
    D -- "Không" --> X["Loại ứng viên hoặc yêu cầu làm rõ"]
    D -- "Có" --> E["Kiểm tra phụ thuộc, license, advisory và nguồn gốc build"]
    E --> F["Thử API, tương thích, hiệu năng và xử lý lỗi"]
    F --> G{"Có rủi ro không chấp nhận được?"}
    G -- "Có" --> X
    G -- "Không" --> H["So sánh bằng chứng và chốt phiên bản"]
    H --> I["Khóa phiên bản, kiểm chứng build trong CI"]
    I --> J["Theo dõi advisory, cập nhật và đánh giá định kỳ"]
~~~

Một bản ghi quyết định ngắn nên trả lời được:

- **Bối cảnh:** bài toán nào cần thư viện, yêu cầu JDK/runtime và điều kiện bắt buộc.
- **Ứng viên:** GAV đầy đủ, phiên bản, kho tải, nguồn mã và tài liệu đã đối chiếu.
- **Bằng chứng:** kết quả POC, dependency graph, giấy phép, advisory, chữ ký/nguồn gốc khi có.
- **Quyết định:** chọn hoặc loại, lý do, rủi ro chấp nhận, phương án dự phòng và người chịu trách nhiệm.
- **Theo dõi:** thời điểm kiểm tra lại khi có advisory, EOL, nâng JDK, thay đổi dependency hoặc yêu cầu dự án.

Khi đưa vào CI/CD, lưu danh sách dependency/version được duyệt, dùng repository rõ ràng, bật cơ chế kiểm tra độ toàn vẹn phù hợp và chạy các kiểm tra license, dependency hoặc security theo chính sách dự án. Cần có quy trình rà soát khi cập nhật để tránh việc phiên bản mới tự đi vào production chưa qua kiểm tra. Lỗi build do phiên bản bị yanked hoặc repository tạm thời không hoạt động cũng là vấn đề vận hành cần phương án cache/mirror hợp lệ.

## 9. Những kết luận sai thường gặp

| Kết luận vội vàng | Vì sao không đủ | Hành động thay thế |
| --- | --- | --- |
| “Có trên Central là an toàn” | Có thể tồn tại lỗi logic, lỗ hổng chưa công bố hoặc rủi ro supply chain | Xác minh nguồn gốc, phân tích advisory và thử với threat model của ứng dụng |
| “Có chữ ký thì đáng tin tuyệt đối” | Phải kiểm tra khóa ký, người sở hữu khóa và mức độ tin cậy vào quy trình phát hành | Xác thực khóa và chuỗi phát hành theo tiêu chuẩn tổ chức |
| “Thư viện có nhiều lượt tải nên phù hợp” | Lượt tải không đo được tính tương thích với yêu cầu cụ thể | Chạy POC và benchmark theo workload thật |
| “Phiên bản mới nhất luôn là tốt nhất” | Có thể có breaking change hoặc chưa tương thích JDK/framework | Chọn release đáp ứng điều kiện và kế hoạch nâng cấp |
| “Không có CVE nên không có rủi ro” | Lỗ hổng mới/chưa báo cáo và thiếu coverage vẫn tồn tại | Kết hợp quét, review, test và theo dõi thông tin mới |
| “POM khai báo license là đủ” | Metadata có thể thiếu hoặc không khớp với phân phối và dependency | Kiểm tra license files và nghĩa vụ của cả graph |
| “Build thành công là xong” | Chưa kiểm chứng hành vi production, vận hành hay rủi ro bảo trì | Kiểm tra chức năng, môi trường chạy, lỗi và quá trình theo dõi |

## 10. Bài tập thực hành và câu hỏi tự kiểm tra

**Bài tập.** Chọn hai thư viện JVM đang cân nhắc cho cùng một chức năng trong dự án của bạn. Với mỗi ứng viên, ghi GAV và phiên bản cụ thể, đối chiếu URL dự án chính thức, đọc POM, kiểm tra giấy phép và dependency graph đã resolve. Dựng một POC nhỏ trên đúng JDK của sản phẩm, ghi kết quả test chức năng, xử lý input xấu, các advisory liên quan và tính tương thích. Dùng ma trận ở mục 7, điều chỉnh trọng số theo yêu cầu rồi viết quyết định ngắn gồm bằng chứng và rủi ro còn lại.

**Câu hỏi 1.** Hai artifact đều tải được từ Central, nhưng một bản chỉ có POM và không có JAR chính. Có nên coi đây là bản phát hành lỗi?

**Gợi ý đáp án:** Không tự động. Artifact có packaging `pom` có thể là BOM hoặc parent POM, và không cần JAR chính. Cần xác minh mục đích, loại dependency cần tiêu thụ và tài liệu dự án trước khi kết luận.

**Câu hỏi 2.** Một thư viện không có CVE được báo cáo nhưng đã nhiều năm không có bản cập nhật. Có thể loại ngay không?

**Gợi ý đáp án:** Chưa đủ thông tin. Cần kiểm tra dự án có còn được hỗ trợ, phạm vi sử dụng, có lỗi cần sửa, lịch sử bảo trì, rủi ro phát sinh và có phương án thay thế. Không có CVE là tín hiệu hạn chế, không là bảo đảm an toàn.

**Câu hỏi 3.** Một thư viện có giấy phép được duyệt nhưng kéo theo dependency bắc cầu chưa rõ giấy phép. Có thể quyết định dựa trên giấy phép JAR chính không?

**Gợi ý đáp án:** Không. Cần xem toàn bộ dependency graph có trong sản phẩm cuối, kiểm tra điều kiện sử dụng/phân phối và làm rõ nghĩa vụ của từng thành phần liên quan.

**Câu hỏi 4.** Thư viện A đạt 90/100 điểm trong ma trận nhưng chỉ hỗ trợ Java 21, còn sản phẩm phải chạy trên Java 17. Có nên chọn A?

**Gợi ý đáp án:** Không với điều kiện hiện tại, nếu nhà phát hành không cung cấp phiên bản tương thích phù hợp. Hỗ trợ JDK là điều kiện bắt buộc nên điểm tổng không thể bù đắp.

**Câu hỏi 5.** Chữ ký GPG hợp lệ cho một JAR đã đủ để tin cậy nguồn gốc và mức độ an toàn chưa?

**Gợi ý đáp án:** Chưa. Phải kiểm tra khóa ký thực sự thuộc nhà phát hành tin cậy; chữ ký không chứng minh không có mã độc, lỗ hổng hay lỗi chức năng. Tiếp tục xem provenance, nguồn, phụ thuộc và kết quả kiểm thử.

---

**Điểm cần áp dụng:** Khi chọn dependency từ Maven Central, hãy coi việc “tìm thấy GAV” là bước tra cứu, rồi quyết định trên **bằng chứng về đúng nguồn gốc, mức phù hợp kỹ thuật, rủi ro bảo mật, license, khả năng duy trì và khả năng tái lập build**. Mọi kết luận phải gắn với phiên bản và bối cảnh sử dụng cụ thể.

