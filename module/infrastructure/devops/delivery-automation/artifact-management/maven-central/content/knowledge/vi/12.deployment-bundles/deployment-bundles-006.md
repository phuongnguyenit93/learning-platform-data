# Phát hiện thiếu chữ ký, checksum sai và tệp ngoài dự kiến

## 1. Vì sao cần kiểm tra deployment bundle trước khi upload?

Một bản phát hành thư viện JVM thường gồm nhiều tệp: JAR chính, POM, sources JAR, Javadoc JAR, chữ ký OpenPGP và checksum. Những tệp này phải khớp với nhau và nằm đúng vị trí theo Maven Repository Layout. Chỉ cần thiếu chữ ký của POM, checksum không khớp với JAR, hoặc một file build tạm bị đưa nhầm vào ZIP, deployment có thể bị Central Portal từ chối hoặc phát hành nội dung không đúng dự kiến.

Trong module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, deployment bundle là gói chứa một hoặc nhiều component cùng metadata và các tệp kiểm chứng để gửi lên Central Publisher Portal. Bài học này tập trung vào bước rà soát bundle trước khi upload: phát hiện **thiếu chữ ký**, **checksum sai hoặc thiếu**, và **tệp ngoài dự kiến**.

Sau bài học, bạn có thể:

- Xác định bộ tệp cần có cho một component Maven thông thường và phân biệt ngoại lệ của artifact có packaging là `pom`.
- Đối chiếu từng artifact/POM với chữ ký `.asc` và checksum sidecar tương ứng.
- Tính lại checksum để phát hiện tệp bị thay đổi hoặc hỏng trong quá trình đóng gói.
- Kiểm tra chữ ký trên đúng file và đối chiếu fingerprint của khóa phát hành.
- Kiểm tra cấu trúc ZIP/TAR, đường dẫn GAV và phát hiện file thừa, file trùng hoặc file build tạm.
- Dùng log và kết quả validation của Central Portal để xác định nguyên nhân, sửa bundle và chạy lại kiểm tra.

## 2. Deployment bundle chứa những gì?

Một deployment bundle là archive chứa các tệp theo cấu trúc Maven repository. Với tọa độ minh họa:

```text
groupId:    com.example.platform
artifactId: report-core
version:    1.2.0
packaging:  jar
```

đường dẫn trong archive bắt đầu từ namespace đã chuyển dấu chấm của `groupId` thành thư mục:

```text
com/example/platform/report-core/1.2.0/
```

Ví dụ cây thư mục của một release JAR:

```text
com/
└── example/
    └── platform/
        └── report-core/
            └── 1.2.0/
                ├── report-core-1.2.0.pom
                ├── report-core-1.2.0.pom.asc
                ├── report-core-1.2.0.pom.md5
                ├── report-core-1.2.0.pom.sha1
                ├── report-core-1.2.0.jar
                ├── report-core-1.2.0.jar.asc
                ├── report-core-1.2.0.jar.md5
                ├── report-core-1.2.0.jar.sha1
                ├── report-core-1.2.0-sources.jar
                ├── report-core-1.2.0-sources.jar.asc
                ├── report-core-1.2.0-sources.jar.md5
                ├── report-core-1.2.0-sources.jar.sha1
                ├── report-core-1.2.0-javadoc.jar
                ├── report-core-1.2.0-javadoc.jar.asc
                ├── report-core-1.2.0-javadoc.jar.md5
                └── report-core-1.2.0-javadoc.jar.sha1
```

Đây là ví dụ cấu trúc, không phải danh sách duy nhất cho mọi dự án. Có thể có thêm classifier hoặc nhiều component trong cùng archive; mỗi artifact bổ sung phải có sidecar cần thiết và phải thực sự thuộc release.

### 2.1. Phân biệt artifact, chữ ký và checksum

| Nhóm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Artifact và metadata | `.jar`, `.pom`, `-sources.jar`, `-javadoc.jar` | Nội dung thực sự được phân phối hoặc metadata mô tả component |
| Chữ ký | `.jar.asc`, `.pom.asc` | Chữ ký OpenPGP của đúng tệp đứng trước hậu tố `.asc` |
| Checksum | `.jar.md5`, `.jar.sha1`, `.jar.sha256`, `.jar.sha512` | Giá trị băm để so sánh byte của tệp gốc |

Một chữ ký hoặc checksum sidecar không phải một JAR độc lập. Ví dụ, `report-core-1.2.0.jar.asc` ký `report-core-1.2.0.jar`; nó không ký POM hay sources JAR.

### 2.2. Những tệp nào được yêu cầu?

Theo yêu cầu công bố hiện hành của Sonatype:

- Mỗi tệp được triển khai phải có checksum `.md5` và `.sha1` hợp lệ.
- `.sha256` và `.sha512` được hỗ trợ, nhưng không bắt buộc theo trang requirements.
- Mỗi tệp được triển khai phải có chữ ký GPG/PGP `.asc` tương ứng.
- Tệp chữ ký `.asc` không cần checksum sidecar; tệp checksum không cần chữ ký `.asc`.
- Component có packaging khác `pom` phải cung cấp sources JAR và Javadoc JAR tương ứng với JAR chính. Artifact packaging là `pom`, chẳng hạn BOM hoặc parent POM, thuộc ngoại lệ này.

Với artifact có classifier, ví dụ `report-core-1.2.0-tests.jar`, hãy xem nó như một artifact riêng trong bundle: nếu được triển khai thì cần chữ ký và checksum tương ứng. Không giả định chữ ký của JAR chính cũng bao phủ classifier.

Tham khảo danh sách yêu cầu chi tiết tại [Sonatype Central — Publishing Requirements](https://central.sonatype.org/publish/requirements/).

## 3. Ma trận đối chiếu file và sidecar

Khi audit bundle, hãy bắt đầu từ **từng tệp payload** dự kiến được phát hành. Đối với mỗi payload, xác định sidecar bắt buộc và sidecar tùy chọn:

| Payload | `.asc` | `.md5` | `.sha1` | `.sha256` / `.sha512` |
| --- | --- | --- | --- | --- |
| POM | Bắt buộc | Bắt buộc | Bắt buộc | Tùy chọn, được hỗ trợ |
| JAR chính | Bắt buộc | Bắt buộc | Bắt buộc | Tùy chọn, được hỗ trợ |
| Sources JAR | Bắt buộc | Bắt buộc | Bắt buộc | Tùy chọn, được hỗ trợ |
| Javadoc JAR | Bắt buộc | Bắt buộc | Bắt buộc | Tùy chọn, được hỗ trợ |
| JAR có classifier được triển khai | Bắt buộc | Bắt buộc | Bắt buộc | Tùy chọn, được hỗ trợ |
| File checksum sidecar | Không cần | Không áp dụng | Không áp dụng | Không áp dụng |
| File chữ ký `.asc` | Không cần checksum | Không áp dụng | Không áp dụng | Không áp dụng |

Ví dụ: nếu bundle có bốn payload là POM, JAR chính, sources JAR và Javadoc JAR thì tối thiểu cần bốn chữ ký `.asc`, bốn tệp `.md5` và bốn tệp `.sha1`. Nếu có thêm classifier JAR, cần bổ sung chữ ký và checksum cho classifier đó.

Không kiểm tra bằng cách chỉ đếm số file. Một bundle có đủ 16 file vẫn có thể sai nếu chữ ký bị đặt nhầm tên, checksum tính từ phiên bản JAR khác, hoặc một file phụ bị lặp.

## 4. Phát hiện thiếu chữ ký

### 4.1. Dấu hiệu thiếu chữ ký

Với mỗi payload, phải tìm sidecar cùng tên và hậu tố `.asc`. Các tình huống thường gặp:

- Có `report-core-1.2.0.jar` nhưng không có `report-core-1.2.0.jar.asc`.
- Có chữ ký của JAR chính nhưng thiếu chữ ký POM hoặc sources JAR.
- Tên chữ ký không khớp chính xác với tên payload, ví dụ ký `report-core-1.2.0.jar` nhưng file lại được đặt là `report-core-1.2.0-sources.jar.asc`.
- File `.asc` rỗng, bị cắt cụt hoặc không phải chữ ký OpenPGP hợp lệ.
- Bundle có chữ ký nhưng chữ ký được tạo trước khi JAR/POM bị chỉnh sửa.

Tên file là một phần của phép đối chiếu. Không đổi tên file `.asc` để làm cho nó “có vẻ khớp” với payload; phải tạo lại chữ ký trên đúng nội dung.

### 4.2. Liệt kê file và kiểm tra cặp chữ ký

Trên Linux/macOS, trước hết liệt kê nội dung đã giải nén:

```bash
find bundle -type f | sort
```

Sau đó kiểm tra các payload có sidecar chữ ký:

```bash
find bundle -type f \
  ! -name '*.asc' \
  ! -name '*.md5' \
  ! -name '*.sha1' \
  ! -name '*.sha256' \
  ! -name '*.sha512' \
  -print |
while IFS= read -r file; do
  if [ ! -f "$file.asc" ]; then
    printf 'MISSING SIGNATURE: %s.asc\n' "$file"
  fi
done
```

Đoạn lệnh này chỉ kiểm tra sự hiện diện của file sidecar. Nó không xác minh nội dung chữ ký, fingerprint hoặc checksum. Hãy chạy trong thư mục đã giải nén bundle và kiểm tra danh sách payload để tránh coi file ngoài dự kiến là artifact hợp lệ.

### 4.3. Xác minh chữ ký trên từng payload

Với GnuPG, dùng cả hai đường dẫn: chữ ký trước, nội dung được ký sau:

```bash
gpg --verify \
  bundle/com/example/platform/report-core/1.2.0/report-core-1.2.0.jar.asc \
  bundle/com/example/platform/report-core/1.2.0/report-core-1.2.0.jar
```

Lặp lại với POM, sources JAR, Javadoc JAR và mọi classifier. Kết quả `Good signature` cho biết chữ ký mật mã hợp lệ với khóa công khai đang có. Nó chưa tự chứng minh khóa đó thuộc publisher mong đợi; phải đối chiếu toàn bộ fingerprint với nguồn chính thức độc lập.

Nếu GPG báo `No public key`, lấy khóa công khai từ nguồn được publisher công bố, rồi xác minh fingerprint trước khi kết luận. Nếu báo `BAD signature`, dừng phát hành và kiểm tra đúng cặp file, nội dung payload và thời điểm tạo chữ ký.

### 4.4. Chữ ký thiếu hoặc sai phải sửa ở bước nào?

Quy trình khắc phục:

1. Xác định payload cuối cùng sẽ đưa vào bundle.
2. Kiểm tra GAV, version, classifier và kích thước file.
3. Nếu file đã bị thay đổi sau khi ký, chạy lại bước ký trên payload cuối cùng.
4. Xác minh chữ ký bằng public key và fingerprint dự kiến.
5. Đưa đúng `.asc` vào cùng thư mục với payload trong Maven layout.
6. Chạy lại audit toàn bộ bundle, không chỉ file vừa sửa.

Không sửa hoặc tạo chữ ký mới bằng một khóa khác mà không thông báo thay đổi fingerprint theo quy trình phát hành của dự án.

## 5. Phát hiện checksum thiếu hoặc sai

### 5.1. Checksum giúp phát hiện điều gì?

Checksum là giá trị băm của byte trong file. Nếu file bị thay đổi trong lúc build, sao chép, nén, tải lên hoặc lưu trữ, giá trị tính lại có thể khác với sidecar.

Ví dụ:

```text
report-core-1.2.0.jar.sha256
8f...<64 ký tự hex>...
```

Đây chỉ là hình thức minh họa, không phải checksum thật. Khi kiểm tra, không được tự đoán hoặc điền hash giả.

Checksum có ích cho việc phát hiện lỗi truyền tải và thay đổi byte, nhưng bản thân một file `.sha256` không chứng minh publisher. Nếu attacker có thể thay cả JAR và sidecar trên cùng nguồn không được bảo vệ, hai file vẫn có thể khớp nhau. Chữ ký số và fingerprint đã xác minh cung cấp lớp tin cậy bổ sung.

### 5.2. Phát hiện checksum bị thiếu

Với mỗi payload đã triển khai, kiểm tra hai sidecar bắt buộc:

```text
report-core-1.2.0.jar.md5
report-core-1.2.0.jar.sha1
```

Nếu có cấu hình tạo SHA-256/SHA-512, kiểm tra chúng cũng được tạo đầy đủ cho các payload tương ứng. Không yêu cầu checksum của file `.asc`; Central không yêu cầu sidecar checksum cho chữ ký.

Một lỗi phổ biến là checksum chỉ được tạo cho JAR chính, trong khi POM, sources JAR hoặc Javadoc JAR không có đủ sidecar. Hãy lập inventory từ toàn bộ payload, không chỉ từ tên artifact chính.

### 5.3. Tính lại SHA-256 trên Linux/macOS

Nếu sidecar chứa trực tiếp giá trị hash, có thể so sánh như sau:

```bash
file="report-core-1.2.0.jar"
expected="$(awk '{print $1; exit}' "$file.sha256" | tr 'A-F' 'a-f')"
actual="$(sha256sum "$file" | awk '{print $1}' | tr 'A-F' 'a-f')"

if [ "$expected" = "$actual" ]; then
  echo "SHA-256 OK: $file"
else
  echo "SHA-256 MISMATCH: $file"
  exit 1
fi
```

Nếu hệ điều hành không có `sha256sum`, dùng công cụ SHA-256 tương đương. Hãy đọc đúng định dạng sidecar do công cụ build tạo; ví dụ trên lấy token đầu tiên của dòng.

### 5.4. Tính lại SHA-256 bằng PowerShell

Trên Windows:

```powershell
$file = "report-core-1.2.0.jar"
$expected = ((Get-Content -Raw -LiteralPath "$file.sha256").Trim() -split '\s+')[0].ToLowerInvariant()
$actual = (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash.ToLowerInvariant()

if ($expected -eq $actual) {
    Write-Host "SHA-256 OK: $file"
} else {
    throw "SHA-256 MISMATCH: $file"
}
```

Đoạn lệnh giả định sidecar có hash ở token đầu tiên. Nếu sidecar của pipeline có định dạng khác, điều chỉnh bước đọc theo định dạng thực tế và xác minh không có ký tự thừa.

### 5.5. Diễn giải kết quả checksum

| Kết quả | Ý nghĩa có thể có | Hành động |
| --- | --- | --- |
| Sidecar không tồn tại | Bước tạo checksum bị bỏ qua hoặc file chưa được đưa vào bundle | Tạo lại sidecar theo đúng payload, rồi kiểm tra toàn bộ bundle |
| Sidecar rỗng hoặc sai định dạng | File tạo lỗi, bị cắt hoặc công cụ sinh metadata không đúng | Tạo lại checksum và xác nhận định dạng hex |
| Hash tính lại khác sidecar | Payload bị thay đổi, sidecar cũ, nhầm version hoặc nhầm classifier | Không publish; xác định đúng file nguồn và sinh lại checksum |
| MD5/SHA-1 khớp nhưng SHA-256 sai | Payload hoặc một sidecar không nhất quán; hoặc nhầm file | Kiểm tra byte thực tế, không bỏ qua SHA-256 mismatch |
| SHA-256 khớp | Byte hiện tại khớp với giá trị sidecar | Tiếp tục xác minh chữ ký và nguồn của checksum |

Không tự động ghi đè checksum cũ ngay khi thấy mismatch. Trước tiên xác định file nào là bản phát hành cuối và sidecar được tạo từ bản nào. Nếu chỉ cập nhật sidecar theo một payload đã bị thay ngoài ý muốn, bạn có thể che mất lỗi thay đổi artifact.

## 6. Phát hiện tệp ngoài dự kiến

### 6.1. Tại sao file thừa nguy hiểm?

Bundle là nội dung sẽ được gửi tới repository công khai. File ngoài dự kiến có thể:

- Là log, báo cáo test, file tạm hoặc cache không dành cho consumer.
- Là bản JAR cũ hoặc POM cũ bị đóng gói cùng release mới.
- Là artifact có classifier chưa được review.
- Là file chứa cấu hình nội bộ, thông tin máy build hoặc dữ liệu bí mật.
- Là file cùng tên nhưng nằm ở GAV/version khác với release dự kiến.
- Là chữ ký hoặc checksum của một file không còn trong bundle.

Một file thừa không nhất thiết luôn làm validation thất bại, nhưng nó có thể bị công bố như một thành phần tải được. Vì thế, audit phải so sánh **danh sách thực tế** với **danh sách được phê duyệt**.

### 6.2. Ví dụ file nên điều tra

| File hoặc thư mục | Vì sao cần kiểm tra |
| --- | --- |
| `.DS_Store`, `Thumbs.db`, `__MACOSX/` | File hệ điều hành hoặc metadata khi nén, không phải artifact Maven |
| `.git/`, `.svn/` | Dữ liệu quản lý mã nguồn, không thuộc deployment |
| `target/surefire-reports/`, `*.log` | Báo cáo kiểm thử hoặc log build |
| `*.tmp`, `*.bak`, `*.orig` | File tạm hoặc bản sao lưu |
| JAR có version khác release dự kiến | Có thể là artifact cũ bị đóng gói nhầm |
| POM thứ hai cùng GAV/version nhưng nội dung khác | Có nguy cơ metadata không nhất quán |
| `*.asc.asc` hoặc chữ ký tên không khớp | Có thể đã ký nhầm chữ ký hoặc đổi tên nhiều lần |
| Checksum của file không tồn tại | Sidecar cũ còn sót lại |
| `*-sources.jar` hoặc `*-javadoc.jar` trùng lặp | Có thể là classifier lặp hoặc bundle được ghép từ nhiều lần build |
| `build/`, `dist/`, `reports/` ở cấp ngoài Maven layout | Có thể là thư mục wrapper bị nén nhầm |

Một số classifier JAR hoặc artifact bổ sung là hợp lệ nếu dự án chủ ý phát hành chúng. Không xóa chỉ vì tên file khác JAR chính; hãy kiểm tra publication configuration, tài liệu release và consumer thực sự cần gì.

### 6.3. Kiểm tra cấu trúc archive

Với ZIP:

```bash
unzip -t central-bundle.zip
unzip -l central-bundle.zip
```

Giải nén vào thư mục tạm để kiểm tra cấu trúc:

```bash
mkdir -p bundle-check
unzip -q central-bundle.zip -d bundle-check
find bundle-check -type f | sort
```

Với TAR.GZ:

```bash
tar -tzf central-bundle.tar.gz
tar -xzf central-bundle.tar.gz -C bundle-check
find bundle-check -type f | sort
```

Trong archive, đường dẫn nên bắt đầu bằng path namespace, ví dụ `com/example/platform/...`. Tránh đóng gói thêm thư mục wrapper như `release-output/com/...` nếu nó làm sai vị trí gốc của Maven repository layout. Kiểm tra cả tên thư mục và tên file: thư mục version phải khớp với version trong POM và tên artifact.

Central Publisher Portal hỗ trợ các archive phổ biến như ZIP và TAR.GZ; tài liệu upload hiện nêu giới hạn dung lượng archive tối đa 1 GB. Một publishing request chỉ upload một ZIP, nhưng archive có thể chứa nhiều component. Hãy xác nhận giới hạn và định dạng hiện hành trước khi chạy release lớn.

### 6.4. Kiểm tra file ngoài dự kiến bằng PowerShell

Sau khi giải nén bundle vào thư mục `bundle-check`, có thể liệt kê tất cả file:

```powershell
$root = (Resolve-Path -LiteralPath ".\bundle-check").Path
Get-ChildItem -LiteralPath $root -File -Recurse |
    ForEach-Object {
        $_.FullName.Substring($root.Length).TrimStart('\')
    } |
    Sort-Object
```

Tìm các tên thường không thuộc bundle:

```powershell
Get-ChildItem -LiteralPath ".\bundle-check" -Force -Recurse |
    Where-Object {
        $_.Name -in @(".DS_Store", "Thumbs.db", ".git", ".svn", "__MACOSX") -or
        $_.Name -like "*.tmp" -or
        $_.Name -like "*.bak" -or
        $_.Name -like "*.log"
    } |
    Select-Object -ExpandProperty FullName
```

Đây là bộ lọc gợi ý, không phải danh sách cấm tuyệt đối. Một file có tên lạ phải được đối chiếu với manifest release; một file có tên bình thường vẫn có thể sai nội dung.

## 7. Lập manifest dự kiến để đối chiếu

Trước khi tạo archive, pipeline nên có danh sách file được phép phát hành. Manifest có thể là artifact của job CI hoặc danh sách trong release review. Với một component JAR đơn giản, bảng inventory có thể như sau:

| Đường dẫn tương đối trong bundle | Loại | Bắt buộc? | Trạng thái kiểm tra |
| --- | --- | --- | --- |
| `com/example/platform/report-core/1.2.0/report-core-1.2.0.pom` | POM | Có | Chờ kiểm tra |
| `.../report-core-1.2.0.jar` | JAR chính | Có | Chờ kiểm tra |
| `.../report-core-1.2.0-sources.jar` | Sources | Có với packaging khác `pom` | Chờ kiểm tra |
| `.../report-core-1.2.0-javadoc.jar` | Javadoc | Có với packaging khác `pom` | Chờ kiểm tra |
| `.../report-core-1.2.0.pom.asc` | Chữ ký POM | Có | Chờ kiểm tra |
| `.../report-core-1.2.0.jar.asc` | Chữ ký JAR | Có | Chờ kiểm tra |
| `.../report-core-1.2.0.pom.md5` và `.sha1` | Checksum POM | Có | Chờ kiểm tra |
| `.../report-core-1.2.0.jar.md5` và `.sha1` | Checksum JAR | Có | Chờ kiểm tra |

Trong thực tế, mở rộng manifest cho sources, Javadoc, classifier, các chữ ký và checksum tương ứng. Không dùng dấu `...` trong file manifest máy đọc; bảng trên chỉ rút gọn để dễ đọc.

Một quy tắc đơn giản:

```text
EXPECTED   = RELEASE PAYLOADS + REQUIRED SIGNATURES + REQUIRED CHECKSUMS
ACTUAL     = ALL FILES EXTRACTED FROM THE DEPLOYMENT ARCHIVE

MISSING    = EXPECTED - ACTUAL
UNEXPECTED = ACTUAL - EXPECTED
```

Ngoài việc so tên, phải xác minh nội dung của từng payload, chữ ký và checksum. Manifest giúp phát hiện thiếu/thừa file nhưng không tự chứng minh file đúng.

## 8. Quy trình audit bundle từ đầu đến cuối

Thực hiện theo thứ tự dưới đây để tìm lỗi ở lớp phù hợp:

1. **Xác nhận release identity:** GAV, packaging, classifier và danh sách component được duyệt.
2. **Tạo inventory:** xác định payload nào sẽ phát hành; với packaging khác `pom`, kiểm tra sources và Javadoc.
3. **Kiểm tra archive:** ZIP/TAR đọc được, không hỏng, dung lượng trong giới hạn và đường dẫn gốc đúng Maven layout.
4. **So file list:** so sánh file thực tế với manifest; điều tra file thiếu, trùng và file ngoài dự kiến.
5. **Kiểm tra sidecar:** mỗi payload có `.asc`, `.md5`, `.sha1`; các SHA-256/SHA-512 tùy chọn nếu pipeline dự kiến tạo.
6. **Tính lại checksum:** so hash của từng payload với sidecar, ưu tiên thêm SHA-256/SHA-512.
7. **Xác minh chữ ký:** chạy GPG trên từng payload và đối chiếu fingerprint của khóa ký.
8. **Kiểm tra POM:** GAV, metadata, dependencies, license, SCM và version phải khớp release.
9. **Kiểm tra lần cuối sau khi đóng ZIP:** file list trong archive phải đúng với thư mục staging; không chỉ kiểm tra thư mục trước khi nén.
10. **Upload và đọc validation:** xử lý lỗi Central Portal trước khi publish; sau khi publish, tải artifact công khai để kiểm tra consumer-side.

```mermaid
flowchart TD
    A["Release GAV và manifest được duyệt"] --> B["Tạo staging directory"]
    B --> C["Đóng gói JAR/POM/sources/Javadoc"]
    C --> D["Tạo checksum và chữ ký"]
    D --> E["Đóng ZIP/TAR theo Maven layout"]
    E --> F["Kiểm tra archive và inventory"]
    F --> G{"Thiếu/thừa file?"}
    G -->|"Có"| H["Sửa staging và tạo lại bundle"]
    H --> E
    G -->|"Không"| I["Kiểm tra checksum và chữ ký"]
    I --> J{"Mọi phép kiểm tra PASS?"}
    J -->|"Không"| H
    J -->|"Có"| K["Upload Central Portal"]
    K --> L["Validation Results"]
    L --> M{"Validation thành công?"}
    M -->|"Không"| H
    M -->|"Có"| N["Publish và xác minh từ consumer"]
```

## 9. Ví dụ kiểm tra một component trước khi upload

Giả sử staging directory có:

```text
staging/
└── com/example/platform/report-core/1.2.0/
    ├── report-core-1.2.0.pom
    ├── report-core-1.2.0.pom.asc
    ├── report-core-1.2.0.pom.md5
    ├── report-core-1.2.0.pom.sha1
    ├── report-core-1.2.0.jar
    ├── report-core-1.2.0.jar.asc
    ├── report-core-1.2.0.jar.md5
    ├── report-core-1.2.0.jar.sha1
    ├── report-core-1.2.0-sources.jar
    ├── report-core-1.2.0-sources.jar.asc
    ├── report-core-1.2.0-sources.jar.md5
    ├── report-core-1.2.0-sources.jar.sha1
    ├── report-core-1.2.0-javadoc.jar
    ├── report-core-1.2.0-javadoc.jar.asc
    ├── report-core-1.2.0-javadoc.jar.md5
    └── report-core-1.2.0-javadoc.jar.sha1
```

Một kiểm tra thủ công có thể lần lượt:

```bash
cd staging/com/example/platform/report-core/1.2.0

# Xác minh chữ ký của các payload
gpg --verify report-core-1.2.0.pom.asc report-core-1.2.0.pom
gpg --verify report-core-1.2.0.jar.asc report-core-1.2.0.jar
gpg --verify report-core-1.2.0-sources.jar.asc report-core-1.2.0-sources.jar
gpg --verify report-core-1.2.0-javadoc.jar.asc report-core-1.2.0-javadoc.jar

# Tính lại SHA-1 và SHA-256 để so với sidecar nếu có
sha1sum report-core-1.2.0.jar
sha256sum report-core-1.2.0.jar
```

Lặp việc so checksum cho POM, sources và Javadoc. Không dùng checksum của JAR chính để xác nhận các file còn lại.

Trước khi nén, xem danh sách:

```bash
find com -type f | sort
zip -r central-bundle.zip com
unzip -t central-bundle.zip
```

Chạy lệnh `zip` từ thư mục staging đã xác nhận để archive có `com/` làm thư mục gốc. Sau khi nén, luôn chạy `unzip -l central-bundle.zip` và so sánh với manifest.

## 10. Tích hợp kiểm tra vào Maven và CI/CD

### 10.1. Central Publishing Maven Plugin tạo gì?

`central-publishing-maven-plugin` có thể tạo bundle gửi tới Central Publisher Portal và sinh checksum cho các file trong bundle. Theo tài liệu hiện hành, mặc định plugin tạo các checksum MD5, SHA-1, SHA-256 và SHA-512; tùy chọn `checksums` có thể điều chỉnh phạm vi.

Tuy nhiên, plugin không tự tạo mọi điều kiện tiên quyết cho bundle hợp lệ. Publisher vẫn phải cấu hình tạo sources JAR, Javadoc JAR, chữ ký GPG/PGP và bảo đảm metadata POM đầy đủ. Do đó, task upload thành công không thay thế việc audit file list và chữ ký.

Tham khảo [Sonatype — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/).

### 10.2. Kiểm tra trước khi upload

Pipeline nên có các bước riêng:

- Build artifact và tạo source/Javadoc archive.
- Ký payload và POM.
- Tạo checksum.
- Đóng bundle.
- Giải nén vào thư mục kiểm tra tạm và xác nhận archive đọc được.
- So sánh file list với manifest.
- Kiểm tra sidecar bắt buộc và tính lại checksum.
- Xác minh chữ ký, fingerprint.
- Chỉ khi mọi bước đạt mới upload Central Portal.

Giữ lại file list, log xác minh và fingerprint trong build artifact hoặc release record để có thể điều tra sau này. Không lưu khóa bí mật, passphrase hoặc token Central trong log.

### 10.3. Lưu ý với Gradle và checksum của chữ ký

Một số cấu hình Gradle publishing có thể tạo thêm checksum cho chính file `.asc`. Sonatype nêu rằng những checksum này nhìn chung không cần thiết cho Maven Central và có thể làm tăng số lượng file. Khi audit thấy các file như `.jar.asc.sha256`, hãy kiểm tra plugin nào sinh ra, chính sách dự án và yêu cầu Central hiện hành; đừng nhầm chúng với checksum bắt buộc của JAR.

Không xóa các classifier artifact hợp lệ chỉ để giảm file count. Trước tiên xác định file có được người tiêu dùng sử dụng và có nằm trong release manifest không.

## 11. Đọc Validation Results của Central Portal

Sau khi upload, Central Publisher Portal chạy validation để kiểm tra các yêu cầu của repository. Nếu bundle có lỗi, phần Validation Results trên deployment sẽ hiển thị các mục thất bại. Các tình huống thường gặp:

| Kết quả validation hoặc biểu hiện | Kiểm tra tại local |
| --- | --- |
| Thiếu chữ ký | Tìm `.asc` cho POM/JAR/sources/Javadoc/classifier |
| Chữ ký không hợp lệ | Xác minh đúng file, khóa ký, fingerprint và trạng thái khóa |
| Thiếu checksum | Tìm `.md5` và `.sha1` của từng payload |
| Checksum không hợp lệ | Tính lại hash trên đúng payload và so sidecar |
| POM không đạt yêu cầu | Kiểm tra GAV, `name`, `description`, `url`, license và metadata liên quan |
| Không tìm thấy component hoặc cấu trúc sai | Kiểm tra Maven repository layout và thư mục gốc archive |
| Upload lỗi trước khi tạo deployment | Kiểm tra archive mở được, định dạng được hỗ trợ và kích thước |

Nếu validation thất bại, sửa staging/bundle tại local rồi tạo một deployment mới. Không nên sửa ngẫu nhiên file sau khi upload mà không tái tạo và audit archive. Sau khi publish lên Central, component được quản lý theo chính sách bất biến; không dựa vào khả năng ghi đè hoặc xóa release đã phát hành.

Hướng dẫn upload bundle và giao diện Portal được mô tả tại [Sonatype — Publishing by Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/). Quy trình validation và trạng thái deployment được trình bày trong [Central Publisher Portal Guide](https://central.sonatype.org/publish-ea/publish-ea-guide/).

## 12. Lỗi thường gặp và cách xử lý

| Lỗi | Nguyên nhân thường gặp | Cách khắc phục |
| --- | --- | --- |
| Chỉ JAR chính có `.asc` | Script ký chỉ chạy trên artifact chính | Ký POM và mọi artifact đính kèm/classifier |
| Checksum của POM thiếu | Plugin hoặc script chỉ duyệt file JAR | Duyệt toàn bộ payload trong bundle |
| SHA-256 mismatch | Payload bị thay sau khi checksum được tạo hoặc sidecar cũ | Xác định bản payload cuối, tạo lại checksum và chữ ký |
| Chữ ký mismatch | File bị sửa sau ký hoặc `.asc` ghép nhầm | Ký lại đúng file cuối và xác minh cặp |
| Bundle chứa `target/` hoặc `.git/` | Nén toàn bộ workspace thay vì thư mục staging | Tạo staging riêng chỉ chứa Maven repository layout |
| Có hai version trong cùng path component | Ghép output từ nhiều lần release | Tách version, kiểm tra GAV và tạo bundle mới |
| Có file checksum không có payload | File sidecar cũ còn sót | Xác định nguồn, xóa khỏi staging nếu không thuộc manifest và tạo lại archive |
| Có `.asc.sha256` không dự kiến | Plugin Gradle hoặc công cụ checksum tạo sidecar cho chữ ký | Kiểm tra chính sách và cấu hình tạo file; loại bỏ file không cần thiết theo quy trình đã review |
| ZIP có thêm thư mục wrapper | Nén từ thư mục cha không đúng | Nén từ thư mục chứa trực tiếp namespace path |
| Upload vượt giới hạn kích thước | Archive chứa nhiều file hoặc dữ liệu không cần thiết | Loại bỏ file ngoài dự kiến, tối ưu nội dung và kiểm tra giới hạn hiện hành |

## 13. Bài tập thực hành

### Bài 1. Tìm chữ ký còn thiếu

Một thư mục version chứa:

```text
widget-2.0.0.pom
widget-2.0.0.pom.asc
widget-2.0.0.pom.md5
widget-2.0.0.pom.sha1
widget-2.0.0.jar
widget-2.0.0.jar.asc
widget-2.0.0.jar.md5
widget-2.0.0.jar.sha1
widget-2.0.0-sources.jar
widget-2.0.0-sources.jar.md5
widget-2.0.0-sources.jar.sha1
widget-2.0.0-javadoc.jar
widget-2.0.0-javadoc.jar.asc
widget-2.0.0-javadoc.jar.md5
widget-2.0.0-javadoc.jar.sha1
```

Hỏi: file nào thiếu chữ ký? Còn thiếu file nào theo yêu cầu checksum/chữ ký?

**Gợi ý:** sources JAR thiếu `.asc`; Javadoc và các file còn lại có chữ ký. Nếu packaging là `jar`, bộ tệp sources/Javadoc đã có; các sidecar `.md5` và `.sha1` đều có mặt trong ví dụ.

### Bài 2. Tìm checksum sai

Sau khi tính lại SHA-256 của `widget-2.0.0.jar`, kết quả không khớp file `.sha256`. Bạn có nên ghi đè sidecar ngay không?

**Gợi ý:** Không. Xác định JAR là bản build cuối chưa, có bị thay đổi sau khi checksum được tạo hay không, sidecar có thuộc version/classifier khác không. Chỉ sau khi xác định payload chuẩn mới tạo lại checksum và chữ ký, rồi kiểm tra toàn bộ bundle.

### Bài 3. Phân loại file ngoài dự kiến

Archive có các file:

```text
com/example/widget/2.0.0/widget-2.0.0.jar
com/example/widget/2.0.0/widget-2.0.0.jar.asc
com/example/widget/2.0.0/widget-2.0.0.jar.md5
com/example/widget/2.0.0/widget-2.0.0.jar.sha1
com/example/widget/2.0.0/.DS_Store
com/example/widget/2.0.0/build.log
com/example/widget/2.0.0/widget-1.9.0.jar
```

Hỏi: ba file cuối có nên nằm trong bundle release `2.0.0` không?

**Gợi ý:** `.DS_Store` và `build.log` là file ngoài dự kiến; `widget-1.9.0.jar` là version khác và cần điều tra. Không đưa chúng vào bundle `2.0.0` trừ khi có lý do phát hành được duyệt và cấu trúc GAV riêng phù hợp.

### Bài 4. Phân biệt file bắt buộc và tùy chọn

Một BOM có packaging `pom`, kèm POM và các sidecar. Có cần sources JAR và Javadoc JAR không? Có cần chữ ký và checksum cho POM không?

**Gợi ý:** Packaging `pom` thuộc ngoại lệ yêu cầu sources/Javadoc JAR. POM vẫn là payload được triển khai nên cần `.asc`, `.md5` và `.sha1` theo yêu cầu Central.

### Bài 5. Audit sau khi đóng ZIP

Pipeline đã kiểm tra thư mục staging và mọi phép kiểm tra đều PASS. Sau khi nén, ZIP lại chứa thư mục `release-output/` ở cấp gốc. Tại sao vẫn cần kiểm tra archive?

**Gợi ý:** File list và cấu trúc trong archive có thể khác staging do lệnh nén, working directory hoặc glob. Central đọc archive; vì thế phải kiểm tra đúng ZIP/TAR cuối cùng, không chỉ thư mục trước khi nén.

## 14. Checklist trước khi gửi deployment

```text
[ ] GAV, version, packaging và classifier đã được duyệt.
[ ] Mỗi component nằm đúng Maven Repository Layout.
[ ] POM có đúng GAV và metadata cần thiết.
[ ] Với packaging khác pom, có sources JAR và Javadoc JAR.
[ ] Mỗi payload có chữ ký .asc đúng tên.
[ ] Fingerprint khóa ký đã được đối chiếu với nguồn tin cậy.
[ ] Mỗi payload có .md5 và .sha1.
[ ] Checksum sidecar khớp với byte của payload.
[ ] SHA-256/SHA-512 được kiểm tra nếu pipeline tạo.
[ ] Không có chữ ký/checksum mồ côi hoặc file phụ ngoài manifest.
[ ] Không có .git, log, temp, .DS_Store, Thumbs.db hoặc file version khác.
[ ] ZIP/TAR mở được và có namespace path ở cấp gốc.
[ ] Đã kiểm tra file list sau khi đóng archive.
[ ] Bundle nằm trong giới hạn upload hiện hành.
[ ] Log audit không chứa private key, passphrase hoặc token.
[ ] Có thể xác minh lại bundle từ một thư mục sạch.
```

## 15. Tài liệu tham khảo chính thức

- [Sonatype Central — Publishing Requirements](https://central.sonatype.org/publish/requirements/): danh sách yêu cầu POM, sources/Javadoc, checksum và chữ ký.
- [Sonatype Central — Publishing by Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/): định dạng archive, Maven repository layout, cách upload và giới hạn dung lượng.
- [Sonatype Central — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): tạo bundle, cấu hình checksum và các prerequisite plugin không tự tạo.
- [Sonatype Central — Reducing Publishing Usage](https://central.sonatype.org/publish/reducing-publishing-usage/): rà soát file không cần thiết, classifier trùng và checksum thừa của chữ ký.
- [Sonatype Central — Central Publisher Portal Guide](https://central.sonatype.org/publish-ea/publish-ea-guide/): validation results, publish và chính sách sau khi release.
- [GnuPG — Operational GPG Commands](https://gnupg.org/documentation/manuals/gnupg/Operational-GPG-Commands.html): lệnh xác minh chữ ký tách rời.

Trước khi upload, hãy kiểm tra bundle theo ba chiều: **đủ file**, **đúng nội dung**, và **không có file ngoài dự kiến**. Manifest xác nhận inventory; checksum phát hiện sai khác byte; chữ ký cùng fingerprint giúp kiểm tra nguồn ký. Cuối cùng, audit lại chính archive sẽ upload và dùng Validation Results của Central Portal để xử lý lỗi trước khi publish.
