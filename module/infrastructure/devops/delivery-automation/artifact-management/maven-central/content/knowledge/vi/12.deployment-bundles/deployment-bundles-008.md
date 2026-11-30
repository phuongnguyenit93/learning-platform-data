# Đối chiếu giới hạn định dạng và dung lượng trước khi tải lên

## 1. Vì sao phải kiểm tra bundle trước khi upload?

Khi phát hành thư viện JVM lên Maven Central qua **Central Publisher Portal**, người phát hành gửi một deployment bundle để Portal kiểm tra. Bundle là archive chứa các component và file đi kèm theo **Maven Repository Layout**. Portal không nhận một thư mục build tùy ý rồi tự đoán file nào cần công bố.

Trước khi tải lên, cần trả lời ba câu hỏi:

1. **Định dạng archive có được Portal hỗ trợ không?** Tài liệu upload hiện hành nêu các định dạng phổ biến như ZIP và TAR.GZ.
2. **Kích thước archive có nằm trong giới hạn không?** Portal cho phép upload archive tối đa 1 GB; nếu gặp lỗi upload, Sonatype hướng dẫn kiểm tra archive có nhỏ hơn 1 GB và có giải nén được bằng công cụ cục bộ hay không.
3. **Nội dung bên trong có đúng cấu trúc và đủ file bắt buộc không?** Một archive nhỏ và đúng định dạng vẫn có thể bị validation từ chối nếu sai đường dẫn GAV, thiếu POM, chữ ký, checksum, sources hoặc Javadoc.

Các giới hạn trên là một phần của quy trình phát hành thư viện JVM có nguồn gốc rõ ràng: định danh GAV, xác minh namespace, chuẩn bị POM, ký artifact, đóng gói và kiểm chứng release.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện định dạng archive được Central Publisher Portal hỗ trợ.
2. Áp dụng giới hạn dung lượng upload 1 GB và phân biệt giới hạn này với hạn mức xuất bản theo tháng.
3. Kiểm tra kích thước, khả năng giải nén và cấu trúc archive trước khi upload.
4. Giảm dung lượng và số file mà không loại bỏ thành phần bắt buộc.
5. Phân tích lỗi do định dạng, dung lượng, multipart request hoặc nội dung bundle.
6. Xác định khi nào cần tối ưu bundle, chia release thành các deployment độc lập hoặc liên hệ Central Support.

## 2. Định dạng archive được hỗ trợ

Central Publisher Portal hỗ trợ các **định dạng archive phổ biến**, ví dụ:

| Định dạng | Tên file thường gặp | Ghi chú |
| --- | --- | --- |
| ZIP | `telemetry-release-1.5.0.zip` | Phổ biến trong hướng dẫn Portal và ví dụ API |
| TAR.GZ | `telemetry-release-1.5.0.tar.gz` | Archive TAR được nén bằng gzip |

Tài liệu Sonatype nêu ví dụ các định dạng phổ biến như `zip` và `tar.gz`. Không nên suy ra rằng mọi định dạng nén đều được chấp nhận. Nếu định dạng khác không được tài liệu hiện hành liệt kê, hãy xác nhận với Sonatype trước khi xây dựng pipeline phụ thuộc vào nó.

### Một archive cho mỗi yêu cầu upload

Mỗi yêu cầu publishing upload gửi **một archive**. Với giao diện Portal, tài liệu mô tả thao tác chọn một file upload cho mỗi publishing request. Archive đó có thể chứa **nhiều component/GAV**.

Ví dụ một release gồm thư viện lõi, exporter và BOM có thể đặt cả ba component trong cùng một archive:

~~~text
telemetry-suite-1.5.0.zip
└── com/example/
    ├── telemetry-core/1.5.0/...
    ├── telemetry-exporter/1.5.0/...
    └── telemetry-bom/1.5.0/...
~~~

Không cần tạo một request cho từng JAR nếu chúng thuộc cùng bundle. Hãy tổ chức các component theo đúng thư mục GAV bên trong archive.

### Không upload trực tiếp một JAR đơn lẻ

JAR là artifact được phân phối; Portal upload theo quy trình bundle. Ví dụ, chỉ chọn `telemetry-core-1.5.0.jar` không thay thế được archive chứa cấu trúc Maven repository cùng POM, chữ ký và checksum cần thiết.

## 3. Giới hạn dung lượng archive: tối đa 1 GB

Tài liệu upload của Sonatype hiện ghi rõ: **archive upload có thể có dung lượng tối đa 1 GB**. Khi upload lỗi hoặc Portal không tạo deployment, bước kiểm tra đầu tiên là bảo đảm file nhỏ hơn 1 GB và có thể giải nén bằng công cụ archive cục bộ.

Để giảm nguy cơ thất bại tại ranh giới, pipeline nên đặt ngưỡng nội bộ thấp hơn giới hạn công bố, thay vì tạo archive đúng sát 1 GB. Khoảng dự phòng giúp tránh sai số khi đo, thay đổi thành phần giữa các lần build và khác biệt cách hiển thị đơn vị dung lượng.

### Phân biệt kích thước archive và kích thước file thành phần

- **Kích thước archive** là dung lượng file ZIP hoặc TAR.GZ được gửi trong request upload.
- **Kích thước component** là dung lượng từng JAR, POM, sources, Javadoc và file liên quan sau khi giải nén.
- **Dung lượng giải nén** là tổng dung lượng các file bên trong archive sau khi bung nén.

Giới hạn 1 GB được tài liệu upload nêu cho **archive được tải lên**. Không nên tự suy ra một giới hạn riêng cho từng JAR hoặc một ngưỡng dung lượng giải nén khác nếu tài liệu không nêu. Bundle vẫn phải có thể giải nén và đáp ứng các yêu cầu nội dung.

### Ví dụ đánh giá kích thước

Giả sử staging directory có:

| Thành phần | Kích thước sau build (minh họa) |
| --- | ---: |
| JAR chính | 85 MB |
| Sources JAR | 40 MB |
| Javadoc JAR | 65 MB |
| POM, chữ ký và checksum | 2 MB |
| Tổng file trước nén | 192 MB |

Kích thước ZIP cuối cùng có thể nhỏ hơn tổng trên do nén, nhưng mức giảm phụ thuộc nội dung. JAR vốn đã là ZIP archive; nén lại có thể không giảm nhiều. Hãy đo **file archive cuối cùng**, không dựa vào tổng kích thước ước tính hoặc tỷ lệ nén kỳ vọng.

## 4. Đừng nhầm giới hạn một lần upload với hạn mức xuất bản theo tháng

Maven Central theo dõi các chỉ số xuất bản ở **cấp organization**. Tài liệu Publishing Limits nêu ba chỉ số chính:

- **File count:** tổng số file được publish.
- **Release size:** tổng dung lượng các release.
- **Release count:** số release được publish.

Các chỉ số này được tính theo kỳ tháng và có thể bao gồm nhiều namespace thuộc cùng organization. Ngưỡng hiện hành có thể được điều chỉnh; **Usage Center là nơi tra cứu số liệu, cảnh báo và ngưỡng đang áp dụng cho organization**.

| Giới hạn | Phạm vi | Câu hỏi cần trả lời |
| --- | --- | --- |
| Archive tối đa 1 GB | Một file archive của một publishing request | File ZIP/TAR.GZ này có đủ nhỏ để upload không? |
| File count | Hoạt động publish của organization trong tháng | Tổng số file publish có gần ngưỡng không? |
| Release size | Tổng dung lượng release của organization trong tháng | Các release đã publish cộng lại chiếm bao nhiêu dung lượng? |
| Release count | Số release của organization trong tháng | Tần suất phát hành có vượt ngưỡng không? |

Do đó, một archive 100 MB có thể upload được về mặt kích thước riêng lẻ nhưng vẫn đóng góp vào release size theo tháng. Ngược lại, organization còn nhiều hạn mức theo tháng cũng không thể upload một archive vượt giới hạn 1 GB.

Không dùng bảng percentile trong tài liệu giới hạn để coi đó là quota cố định cho mọi tài khoản. Hãy mở **Usage Center** của organization để xem ngưỡng và mức sử dụng thực tế. Chính sách dành cho artifact có tính chất thương mại cũng là một điều kiện riêng, không được suy ra từ giới hạn kích thước archive.

## 5. Archive phải chứa gì sau khi giải nén?

Định dạng và dung lượng đạt yêu cầu chỉ là bước đầu. Nội dung archive phải tuân theo Maven repository layout.

Ví dụ GAV:

~~~text
groupId    = com.example
artifactId = telemetry-core
version    = 1.5.0
~~~

Đường dẫn thư mục version:

~~~text
com/example/telemetry-core/1.5.0/
~~~

Một cấu trúc rút gọn:

~~~text
telemetry-release-1.5.0.zip
└── com/
    └── example/
        └── telemetry-core/
            └── 1.5.0/
                ├── telemetry-core-1.5.0.pom
                ├── telemetry-core-1.5.0.pom.asc
                ├── telemetry-core-1.5.0.pom.md5
                ├── telemetry-core-1.5.0.pom.sha1
                ├── telemetry-core-1.5.0.jar
                ├── telemetry-core-1.5.0.jar.asc
                ├── telemetry-core-1.5.0.jar.md5
                ├── telemetry-core-1.5.0.jar.sha1
                ├── telemetry-core-1.5.0-sources.jar
                ├── telemetry-core-1.5.0-sources.jar.asc
                ├── telemetry-core-1.5.0-javadoc.jar
                └── telemetry-core-1.5.0-javadoc.jar.asc
~~~

Đây là ví dụ minh họa, không phải danh sách hoàn chỉnh mọi checksum. Các file checksum phải có cho từng file được deploy; chữ ký phải tương ứng với đúng file.

### Những thành phần cần nhớ

| File | Vai trò |
| --- | --- |
| `.pom` | Metadata GAV, dependency và thông tin dự án |
| `.jar` | Artifact chính chứa class/resource |
| `-sources.jar` | Mã nguồn để IDE và người dùng tra cứu |
| `-javadoc.jar` | Tài liệu API |
| `.asc` | Chữ ký detached OpenPGP/PGP của file tương ứng |
| `.md5`, `.sha1` | Checksum bắt buộc theo yêu cầu hiện hành |
| `.sha256`, `.sha512` | Checksum được hỗ trợ, không bắt buộc theo trang Requirements |

Với project packaging `pom`, yêu cầu JAR sources/Javadoc áp dụng khác với project có packaging khác `pom`. Cần đối chiếu loại component và yêu cầu hiện hành, không tạo JAR rỗng một cách tùy tiện.

## 6. Tối ưu bundle mà không bỏ sót file bắt buộc

Khi archive gần hoặc vượt 1 GB, hãy kiểm tra các thành phần trước khi thay đổi cấu trúc:

1. Loại bỏ thư mục build, cache, log, test report, file tạm và source archive không thuộc Maven repository layout.
2. Chỉ đưa các GAV và classifier thực sự cần phát hành vào bundle.
3. Giữ POM, JAR, sources/Javadoc và file chữ ký/checksum bắt buộc theo loại component.
4. Không đóng gói nhiều bản build hoặc version cũ của cùng component trong một release.
5. Không thêm file nhị phân trùng lặp chỉ để lưu bản backup.
6. Kiểm tra Javadoc và sources JAR có được tạo đúng, tránh đóng gói nhầm thư mục source hoặc tài liệu HTML chưa đóng JAR.
7. Nếu có nhiều module, xác định module nào thuộc cùng release và module nào có thể phát hành độc lập.

### Không cắt bỏ các file xác thực để giảm dung lượng

Không giảm kích thước bằng cách xóa `.asc`, `.md5` hoặc `.sha1`. Đây là các file phục vụ xác thực và tính toàn vẹn theo yêu cầu Portal. Cũng không bỏ sources/Javadoc đối với component cần cung cấp chúng chỉ để làm ZIP nhỏ hơn.

Tài liệu Requirements hiện hành quy định:

- Mỗi file được deploy phải có checksum hợp lệ; `.md5` và `.sha1` là bắt buộc.
- Mỗi file được deploy phải có chữ ký GPG/PGP tương ứng.
- File `.asc` không cần checksum; file checksum không cần chữ ký `.asc`.
- Component có packaging khác `pom` phải cung cấp JAR sources và Javadoc tương ứng.

Vì vậy, tối ưu nên tập trung vào file ngoài phạm vi, component dư thừa, và cách tổ chức release.

## 7. Đo kích thước và kiểm tra archive trên máy phát triển

Thực hiện kiểm tra sau khi bundle đã được tạo hoàn chỉnh.

### Trên Windows PowerShell

Xem kích thước file:

~~~powershell
$bundle = Get-Item -LiteralPath ".\telemetry-release-1.5.0.zip"
$bundle | Select-Object Name, Length
~~~

Trường `Length` là số byte. Có thể so sánh với ngưỡng nội bộ đặt thấp hơn 1 GB:

~~~powershell
$maxBytes = 900MB
if ($bundle.Length -ge $maxBytes) {
    throw "Bundle is at or above the internal upload threshold."
}
~~~

`900MB` ở đây là ngưỡng nội bộ minh họa theo đơn vị kích thước của PowerShell, được đặt thấp hơn giới hạn công bố để tạo khoảng dự phòng. Tổ chức có thể chọn ngưỡng an toàn khác; không nên hiểu đây là giới hạn chính thức do Sonatype quy định.

Kiểm tra ZIP:

~~~powershell
tar -tf .\telemetry-release-1.5.0.zip
~~~

Trên Windows có `tar.exe` đi kèm hệ thống hiện đại, lệnh trên có thể liệt kê archive ZIP. Nếu công cụ tar tại máy không hỗ trợ ZIP, dùng `7z l` hoặc công cụ archive đã được tổ chức phê duyệt.

### Trên Linux/macOS

Xem kích thước:

~~~bash
ls -lh telemetry-release-1.5.0.zip
wc -c < telemetry-release-1.5.0.zip
~~~

Kiểm tra tính toàn vẹn ZIP:

~~~bash
unzip -t telemetry-release-1.5.0.zip
unzip -l telemetry-release-1.5.0.zip
~~~

Với TAR.GZ:

~~~bash
gzip -t telemetry-release-1.5.0.tar.gz
tar -tzf telemetry-release-1.5.0.tar.gz
~~~

Lệnh kiểm tra archive giúp phát hiện file nén hỏng hoặc không đọc được trước khi gửi qua mạng. Kết quả liệt kê còn giúp xác nhận groupId path nằm ở gốc archive.

## 8. Kiểm tra đường dẫn và tên file trong archive

Một archive có thể nhỏ hơn 1 GB và giải nén thành công nhưng vẫn bị từ chối do cấu trúc sai.

### Tránh thư mục bao ngoài

Đúng:

~~~text
telemetry-release.zip
└── com/
    └── example/
        └── telemetry-core/
            └── 1.5.0/
                └── telemetry-core-1.5.0.pom
~~~

Sai:

~~~text
telemetry-release.zip
└── release-output/
    └── com/
        └── example/
            └── telemetry-core/
                └── 1.5.0/
                    └── telemetry-core-1.5.0.pom
~~~

Trong trường hợp sai, Portal có thể không tìm thấy repository layout ngay từ root archive. Khi tạo ZIP, hãy nén **nội dung** của staging directory, không nén cả thư mục cha.

### Kiểm tra GAV và classifier

Tên file cần khớp:

~~~text
artifactId-version[-classifier].extension
~~~

Ví dụ:

~~~text
telemetry-core-1.5.0.pom
telemetry-core-1.5.0.jar
telemetry-core-1.5.0-sources.jar
telemetry-core-1.5.0-javadoc.jar
~~~

Đối chiếu tên file với thư mục version và tọa độ trong POM. Không đặt JAR của `1.4.0` vào thư mục `1.5.0` hoặc ký file sau đó đổi tên/tái tạo nội dung.

## 9. Upload qua giao diện và Publisher API

### Giao diện Central Publisher Portal

Sau khi namespace được xác minh:

1. Mở Central Publisher Portal và vào khu vực Publish/Deployments.
2. Chọn **Publish Component**.
3. Nhập Deployment Name để nhận diện lần phát hành; có thể dùng GAV hoặc tên release.
4. Chọn file archive phù hợp đã kiểm tra.
5. Bắt đầu upload và theo dõi deployment được tạo.

Tên deployment chỉ giúp nhận diện lần gửi; nó không thay thế GAV trong POM và đường dẫn Maven repository layout.

### Publisher API

Publisher API nhận một request `POST` đến:

~~~text
https://central.sonatype.com/api/v1/publisher/upload
~~~

Request sử dụng `multipart/form-data` với **một part**:

- Part name: `bundle`.
- Content type của part: `application/octet-stream`.
- Có filename được xác định.
- Nội dung part là archive deployment bundle.

Ví dụ:

~~~bash
curl --request POST \
  --header "Authorization: Bearer <BASE64_USERNAME_COLON_PASSWORD>" \
  --form "bundle=@telemetry-release-1.5.0.zip" \
  "https://central.sonatype.com/api/v1/publisher/upload"
~~~

Header minh họa dùng Portal user token; không đưa token thật vào script hoặc log. API có tham số tùy chọn để đặt tên deployment và kiểu publishing. Dù dùng giao diện hay API, giới hạn và yêu cầu nội dung archive vẫn phải được đáp ứng.

### Một request không có nghĩa chỉ được chứa một component

Part `bundle` là một archive. Bên trong archive có thể chứa nhiều component, mỗi component có GAV và đường dẫn riêng. Không gửi từng JAR, POM, chữ ký thành các multipart part độc lập thay cho bundle.

## 10. Khi bundle vượt 1 GB hoặc upload thất bại

Thực hiện theo thứ tự:

1. **Đo lại file archive cuối cùng.** Không dùng kích thước staging directory trước khi nén.
2. **Kiểm tra định dạng.** Dùng công cụ phù hợp để liệt kê và giải nén thử.
3. **Kiểm tra root layout.** Đảm bảo groupId path nằm ngay dưới root archive.
4. **Loại bỏ file ngoài phạm vi.** Xóa log, cache, backup, file build thừa và module không thuộc release.
5. **Kiểm tra số component và classifier.** Chỉ giữ những artifact cần công bố; không bỏ file bắt buộc.
6. **Tạo archive mới và chạy lại kiểm tra.** Chữ ký và checksum phải khớp với nội dung file cuối cùng.
7. **Thử upload lại.** Ghi nhận thời điểm, deployment name, kết quả và thông báo lỗi.

Nếu archive hợp lệ, nhỏ hơn giới hạn mà vẫn không upload được hoặc không tạo deployment, tài liệu Sonatype hướng dẫn liên hệ **Central Support** tại `central-support@sonatype.com` và cung cấp thông tin hỗ trợ như screenshot, log và các bước tái hiện.

### Có nên chia bundle thành nhiều lần upload?

Chỉ nên tách khi các nhóm component có thể được phát hành độc lập và nhóm đã xác định rõ thứ tự phụ thuộc. Mỗi archive upload sẽ tạo một deployment riêng; do đó có thể phát sinh trạng thái một phần nếu một deployment publish thành công còn deployment khác thất bại.

Nếu các module phụ thuộc lẫn nhau hoặc phải được tiêu thụ như một release đồng bộ, ưu tiên giữ chúng trong cùng bundle nếu dung lượng cho phép. Nếu vẫn vượt giới hạn, lập kế hoạch phát hành theo thứ tự dependency, xác minh parent/BOM và kiểm thử consumer sau từng deployment. Không chia archive tùy tiện chỉ để qua giới hạn kích thước.

## 11. Giới hạn xuất bản theo tháng và cách theo dõi

Ngoài kích thước một archive, tổ chức cần theo dõi lượng publish trong tháng. Central Publisher Portal cung cấp **Usage Center** để xem hoạt động của organization và namespace:

~~~text
https://central.sonatype.com/publishing/usage
~~~

Các chỉ số chính gồm:

- Tổng số file được publish.
- Tổng release size.
- Tổng số release.

Ngưỡng và mức sử dụng có thể thay đổi theo chính sách Sonatype. Usage Center là nguồn kiểm tra số liệu hiện tại; không sao chép một con số từ bài viết cũ thành quota cố định cho mọi organization.

### Giảm usage mà vẫn giữ chất lượng release

Khi organization gần ngưỡng, xem metric nào đang tăng:

| Metric tăng | Hành động có thể xem xét |
| --- | --- |
| File count | Loại artifact phụ không cần thiết, không publish nhiều bản trùng lặp, xem lại số module/classifier |
| Release size | Giảm file ngoài phạm vi, tối ưu sources/Javadoc hợp lý, loại bỏ nội dung thừa |
| Release count | Gộp thay đổi theo lịch phát hành phù hợp, tránh publish version chỉ để thử nghiệm |

Không loại bỏ POM, chữ ký, checksum hoặc sources/Javadoc bắt buộc để giảm số file. Không dùng Maven Central làm nơi lưu build snapshot hoặc file nội bộ chưa phải release.

## 12. Chẩn đoán lỗi theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| Portal báo định dạng không hỗ trợ | Archive dùng extension hoặc format không được hỗ trợ | Dùng định dạng phổ biến như ZIP/TAR.GZ theo tài liệu |
| Upload lỗi trước khi có deployment ID | File vượt 1 GB, request lỗi hoặc archive không đọc được | Đo kích thước archive và kiểm tra khả năng giải nén |
| Archive tải lên được nhưng validation fail | Nội dung bên trong sai layout hoặc thiếu file | Xem Validation Results và đối chiếu Maven repository layout |
| Portal không tìm thấy component | Có thư mục bao ngoài hoặc GAV path sai | Liệt kê ZIP và kiểm tra groupId/artifactId/version |
| Thiếu sources/Javadoc | Chưa tạo artifact tương ứng | Kiểm tra file classifier và packaging |
| Chữ ký hoặc checksum không hợp lệ | File thay đổi sau khi ký/hash hoặc file phụ không khớp | Tạo lại signature/checksum sau khi artifact hoàn tất |
| Upload qua API báo lỗi request | Multipart part sai tên hoặc thiếu filename/content type | Đảm bảo part tên `bundle`, `application/octet-stream` và filename rõ |
| Upload nhỏ hơn 1 GB vẫn thất bại | Lỗi mạng, Portal, request hoặc archive | Kiểm tra log, thử giải nén cục bộ; liên hệ Central Support nếu tái hiện được |
| Upload được nhưng không thấy release công khai | Deployment chưa validation/publish xong | Theo dõi trạng thái deployment tới `PUBLISHED` |
| Archive riêng lẻ hợp lệ nhưng organization bị cảnh báo usage | Hạn mức theo tháng ở cấp organization | Kiểm tra Usage Center và metric đang tiến gần ngưỡng |

## 13. Bài tập tự kiểm tra

**Câu 1.** Portal hỗ trợ những định dạng archive phổ biến nào được tài liệu upload nêu ví dụ?

*Đáp án:* ZIP và TAR.GZ.

**Câu 2.** Một publishing request có thể gửi nhiều file JAR dưới dạng nhiều multipart part riêng không?

*Đáp án:* Không. Request gửi một archive bundle; archive đó có thể chứa nhiều component/GAV.

**Câu 3.** Giới hạn kích thước archive được tài liệu Sonatype công bố là bao nhiêu?

*Đáp án:* Tối đa 1 GB cho archive upload. Nên để khoảng dự phòng dưới ngưỡng này và kiểm tra file cuối cùng sau nén.

**Câu 4.** Một ZIP 200 MB giải nén thành công nhưng Portal không tìm thấy POM. Nên kiểm tra gì?

*Đáp án:* Kiểm tra root archive có thư mục groupId ngay ở cấp đầu tiên hay bị bọc bởi thư mục dự án; đối chiếu đường dẫn GAV và tên POM.

**Câu 5.** Tổ chức còn dư hạn mức xuất bản theo tháng, có thể upload một archive 1,2 GB không?

*Đáp án:* Không. Hạn mức theo tháng và giới hạn archive cho một request là hai giới hạn riêng.

**Câu 6.** Có thể bỏ file `.asc` và `.sha1` để giảm dung lượng bundle không?

*Đáp án:* Không. Chữ ký và checksum là thành phần bắt buộc theo yêu cầu hiện hành; hãy tối ưu file thừa thay vì bỏ kiểm soát.

**Câu 7.** Archive nhỏ hơn 1 GB, đúng định dạng và giải nén được nhưng upload vẫn không tạo deployment. Cần làm gì?

*Đáp án:* Kiểm tra request, log và bước tái hiện; nếu archive hợp lệ mà vẫn thất bại, liên hệ Central Support và cung cấp screenshot/log/steps.

### Bài thực hành tổng hợp

Một release có ba component `telemetry-core`, `telemetry-exporter` và `telemetry-bom`. Hãy chuẩn bị một bundle và lập bảng preflight:

| Kiểm tra | Kết quả cần ghi |
| --- | --- |
| Định dạng archive | ZIP hoặc TAR.GZ |
| Kích thước archive | Số byte và xác nhận dưới 1 GB |
| Khả năng giải nén | Lệnh kiểm tra và kết quả |
| Root layout | GroupId path nằm ở gốc |
| GAV | Ba tọa độ khớp POM và thư mục |
| File bắt buộc | POM, artifact phù hợp, sources/Javadoc, signatures, checksums |
| Secret | Không có token, private key hoặc settings chứa credentials |
| Upload | Một archive trong một request |
| Deployment | Ghi deployment ID và validation state |
| Publish | Xác nhận trạng thái cuối và kiểm thử consumer |

## 14. Tài liệu tham khảo chính thức

- Sonatype Central — Publishing by Uploading a Bundle: https://central.sonatype.org/publish/publish-portal-upload/
- Sonatype Central — Publishing Requirements: https://central.sonatype.org/publish/requirements/
- Sonatype Central — Portal Publisher API: https://central.sonatype.org/publish/publish-portal-api/
- Sonatype Central — Maven Central Publishing Limits: https://central.sonatype.org/publish/maven-central-publishing-limits/
- Sonatype Central — Usage Center: https://central.sonatype.org/publish/publish-portal-usage-center/
- Apache Maven — Maven Repository Layout: https://maven.apache.org/repositories/layout.html

**Điều cần ghi nhớ:** Trước khi tải lên, xác nhận archive dùng định dạng phổ biến được Portal hỗ trợ, có kích thước tối đa 1 GB, giải nén được và tuân theo Maven repository layout. Một request gửi một archive nhưng archive có thể chứa nhiều component. Giới hạn archive là giới hạn theo lần upload; file count, release size và release count là các chỉ số xuất bản theo tháng ở cấp organization. Hãy kiểm tra cả hai nhóm giới hạn, đồng thời giữ đủ POM, artifact, sources/Javadoc, chữ ký và checksum bắt buộc.
