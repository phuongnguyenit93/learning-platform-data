# Giới hạn dữ liệu khôi phục vào vùng làm việc của job đặc quyền

Pipeline CI/CD thường lưu cache và chuyển file giữa các job để giảm thời gian build. Một job kiểm thử có thể tạo cache dependency, một job build tạo package trung gian, rồi job phát hành hoặc triển khai khôi phục dữ liệu đó để tiếp tục công việc. Khi job nhận dữ liệu có quyền cao hơn, dữ liệu được khôi phục trở thành một ranh giới tin cậy quan trọng: file có thể chứa script, cấu hình, binary, symlink, Git hook hoặc nội dung được thiết kế để thay đổi hành vi của job nhận.

Job đặc quyền là job có khả năng tạo tác động lớn, chẳng hạn nhận credential production, ký artifact, ghi registry phát hành, cập nhật hạ tầng hoặc triển khai ứng dụng. Nếu job này khôi phục cache hay workspace do job không tin cậy ghi ra rồi thực thi nội dung bên trong, quyền cao của job nhận có thể biến dữ liệu bị đầu độc thành hành động đặc quyền. Vì vậy, cache và workspace phải được xem là dữ liệu đầu vào cần xác minh. Chỉ khôi phục đúng phần dữ liệu cần thiết, từ producer được phép, vào vùng staging riêng; xác minh nguồn, cấu trúc và nội dung trước khi đưa file được duyệt vào workspace.

## 1. Vì sao dữ liệu khôi phục có thể làm job đặc quyền bị chiếm quyền

Cache và workspace thường được xem là cơ chế tối ưu hiệu năng. Tuy nhiên, chúng có thể mang theo nội dung có ảnh hưởng trực tiếp đến lệnh được thực thi. Một cache package có thể chứa executable hoặc hook; workspace được đóng gói có thể chứa script build đã bị sửa; file cấu hình có thể thay đổi registry, endpoint hoặc lệnh triển khai; `.git` có thể chứa hook và cấu hình repository; symlink có thể khiến thao tác đọc/ghi đi ra ngoài thư mục dự kiến.

Một chuỗi tấn công điển hình:

1. Job kiểm tra pull request chạy mã do contributor kiểm soát.
2. Job đó ghi nội dung vào cache hoặc thư mục được chia sẻ, với key có thể được job phát hành khôi phục.
3. Job release/deploy có quyền cao khôi phục cache hoặc workspace mà không xác minh producer và nội dung.
4. Job đặc quyền chạy script, plugin, binary hoặc hook được lấy từ dữ liệu khôi phục.
5. Mã bị đầu độc sử dụng credential, token ký hoặc quyền triển khai của job nhận.

Không cần có lỗ hổng trong cache service để xảy ra tình huống này. Một hệ thống cache hoạt động đúng theo thiết kế vẫn có thể lưu nội dung do job không tin cậy ghi vào. Vấn đề nằm ở việc job đặc quyền tin dữ liệu chỉ vì nó đến từ cache nội bộ hoặc có key trùng khớp.

Các dạng dữ liệu cần xem xét:

- Script, executable, plugin, compiler wrapper và binary được khôi phục.
- Package manager cache, package archive, hook và metadata cài đặt.
- File cấu hình build, deploy, cloud CLI, Git hoặc công cụ ký.
- Thư mục `.git`, hook, config, credential helper và submodule metadata.
- Symlink, hardlink, file đặc biệt, quyền setuid/setgid và tên file bất thường.
- Build output, manifest, file môi trường, log, report và file tạm.
- Cache key metadata, restore prefix và thông tin xác định producer.

## 2. Xác định job nào được xem là job đặc quyền

Không chỉ job có tên `deploy` mới là job đặc quyền. Một job cần được xếp vào nhóm này nếu nó có quyền mà mã từ pull request hoặc nhánh chưa tin cậy không được phép sử dụng.

Ví dụ:

| Loại job | Quyền hoặc khả năng nhạy cảm | Rủi ro khi nhận dữ liệu bị đầu độc |
|---|---|---|
| Release/publish | Ghi package hoặc container image phát hành | Đưa binary giả hoặc tag sai vào registry |
| Deploy | Credential cloud, Kubernetes hoặc production environment | Thực thi mã trái phép trong môi trường production |
| Signing/attestation | Quyền yêu cầu KMS/HSM hoặc dịch vụ ký | Ký artifact độc hại bằng danh tính hợp lệ |
| Infrastructure change | Quyền cập nhật Terraform state, cloud resource hoặc cấu hình cluster | Thay đổi hạ tầng hoặc đọc state nhạy cảm |
| Package promotion | Quyền quảng bá artifact giữa registry hoặc môi trường | Thay nội dung đã kiểm tra bằng nội dung khác |
| Release approval automation | Token ghi release, thay đổi trạng thái hoặc điều phối workflow | Bỏ qua gate hoặc thay đổi đối tượng được phê duyệt |

Job có quyền đọc secret nội bộ hoặc truy cập mạng quản trị cũng cần được xem xét như job đặc quyền, kể cả khi nó không trực tiếp triển khai. Hãy phân loại theo quyền thực tế và tài nguyên có thể tác động, không dựa vào tên job hoặc vị trí của nó trong workflow.

## 3. Phân biệt cache, workspace và artifact

Ba cơ chế này có thể cùng chứa file nhưng có mục đích và đặc tính tin cậy khác nhau.

| Cơ chế | Mục đích | Đặc tính thường gặp | Cách dùng trong job đặc quyền |
|---|---|---|---|
| Cache | Tăng tốc bằng cách tái sử dụng dữ liệu có thể tái tạo | Có thể mutable, được chia sẻ theo key, có thể có restore prefix hoặc eviction | Chỉ dùng dữ liệu cần thiết, phân vùng theo trust domain, xác minh và có thể tái tạo khi nghi ngờ |
| Workspace | Thư mục file của một lần chạy hoặc một job | Có thể chứa source, script, file tạm và trạng thái từ bước trước | Tạo mới cho job đặc quyền; không tái sử dụng workspace ghi được từ job không tin cậy |
| Artifact | Đầu ra được lưu để truyền, kiểm tra hoặc phát hành | Có định danh, digest và vòng đời rõ hơn cache nếu được thiết kế đúng | Nhận theo ID/digest từ producer được xác minh, kiểm tra provenance và policy trước khi sử dụng |

Cache không phải nguồn sự thật về nội dung build. Cache hit chỉ cho biết dữ liệu khớp điều kiện tìm kiếm của cache service, không chứng minh dữ liệu được tạo bởi workflow đáng tin cậy. Artifact cũng không tự động an toàn: artifact cần producer, run, commit, digest và provenance được xác minh. Workspace là vùng thực thi; dữ liệu từ nguồn khác đưa vào workspace phải được coi là đầu vào.

## 4. Nguyên tắc: dữ liệu khôi phục mặc định là không tin cậy

Job đặc quyền không nên tin một file chỉ vì file được khôi phục thành công, được lưu trong hệ thống nội bộ hoặc mang tên quen thuộc. Hãy bắt đầu với giả định dữ liệu có thể bị thay đổi, bị đầu độc hoặc không còn khớp với lần build đã được kiểm tra.

Trước khi sử dụng dữ liệu khôi phục, xác định:

1. **Producer:** job/workflow nào đã tạo dữ liệu, từ repository, ref và commit nào?
2. **Trust level:** producer có xử lý mã từ pull request, fork hoặc nguồn ngoài không?
3. **Object identity:** cache key, artifact ID, digest hoặc manifest nào định danh dữ liệu?
4. **Integrity:** digest/chữ ký có được xác minh bằng nguồn tin cậy không?
5. **Content type:** dữ liệu là package, file tĩnh, script, binary hay cấu hình?
6. **Destination:** file sẽ được đặt ở đâu và job có thực thi hoặc nạp file đó không?
7. **Policy:** dữ liệu có được phép đi qua ranh giới tin cậy này không?

Nếu thiếu thông tin producer hoặc không thể xác minh tính toàn vẹn, không dùng dữ liệu đó trong bước có quyền cao. Với dữ liệu có thể tái tạo, tải hoặc tạo lại từ nguồn đã xác minh thường an toàn hơn việc cố phục hồi một cache không rõ nguồn.

## 5. Phân vùng cache theo ranh giới tin cậy

Cache cần được phân vùng sao cho job không tin cậy không thể ghi dữ liệu mà job đặc quyền sẽ khôi phục. Chỉ đưa trust label vào tên key không đủ nếu cache backend không áp dụng quyền đọc/ghi tương ứng.

Các miền cache có thể gồm:

- Cache cho pull request ngoài hoặc fork.
- Cache cho nhánh phát triển nội bộ.
- Cache cho build trên nhánh được bảo vệ.
- Cache dành riêng cho release/signing/deploy nếu thật sự cần.
- Cache công cụ hoặc dependency được quản trị tập trung.

Quy tắc cần áp dụng:

- Không chia sẻ cache ghi được giữa job không tin cậy và job đặc quyền.
- Dùng quyền ghi cache theo workflow/repository/trust domain; job chỉ được ghi vào namespace của nó.
- Không để job pull request tự chọn cache key thuộc namespace release.
- Không cho job đặc quyền đọc cache từ fork hoặc nhánh không được bảo vệ chỉ vì key trùng.
- Giới hạn thời hạn lưu và quyền truy cập; xóa hoặc vô hiệu hóa cache sau sự cố đầu độc.
- Không dùng cache làm kênh truyền credential hoặc trạng thái phê duyệt.

Cache có thể được chia sẻ để tối ưu dependency công khai nếu nội dung được xác minh theo digest và package manager xử lý an toàn. Tuy nhiên, cache dùng chung vẫn cần được phân quyền và kiểm tra; không nên mở quyền ghi cho mọi job chỉ để tăng cache hit rate.

## 6. Thiết kế cache key và restore key an toàn

Cache key xác định nhóm dữ liệu mà job có thể khôi phục. Key thường bao gồm hệ điều hành, kiến trúc, phiên bản runtime, lockfile hash và loại cache. Với job đặc quyền, key còn cần phản ánh trust domain và nguồn producer. Tuy nhiên, key chỉ là bộ chọn dữ liệu, không phải cơ chế xác thực hay phân quyền.

Một key có thể bao gồm:

- Repository hoặc project ID.
- Trust domain (untrusted, protected, release).
- Hệ điều hành và kiến trúc runner.
- Phiên bản toolchain hoặc runtime.
- Hash của lockfile hoặc manifest đã được review.
- Phiên bản schema của dữ liệu cache.
- Build mode hoặc loại package cache.

Ví dụ key khái quát:

```text
cache-v3/protected/repo-42/linux-x64/node-22/<lockfile-digest>
```

Đây là định dạng minh họa. Không đưa secret, token hoặc dữ liệu riêng tư vào cache key vì key có thể xuất hiện trong log và metadata. Hash lockfile giúp thay đổi dependency tạo key mới, nhưng không chứng minh cache cũ có nguồn đáng tin.

Đặc biệt cẩn trọng với restore prefix hoặc fallback key. Một job đặc quyền có thể không tìm thấy exact key rồi khôi phục cache gần nhất từ prefix rộng, vô tình nhận dữ liệu do nhánh hoặc workflow khác ghi. Đối với cache ảnh hưởng đến thực thi hoặc build release, nên yêu cầu exact key trong trust domain phù hợp hoặc bỏ qua cache khi không có hit đáng tin cậy. Không dùng fallback sang cache untrusted để tránh tải lại dependency.

## 7. Quyền ghi cache phải gắn với producer đáng tin cậy

Việc một job được quyền đọc cache không có nghĩa nó được quyền ghi cache vào cùng namespace. Quyền ghi là điểm quan trọng vì producer có thể đầu độc dữ liệu mà consumer dùng sau này.

Thiết kế quyền nên bảo đảm:

- Job untrusted chỉ ghi cache trong namespace untrusted.
- Job protected build ghi cache riêng sau khi commit và workflow đã qua điều kiện bảo vệ.
- Job release/deploy không ghi ngược dữ liệu vào cache dùng cho lần chạy đặc quyền sau, trừ khi có quy trình rõ ràng.
- Cache namespace quan trọng chỉ được cập nhật bởi workflow có quyền sở hữu và review phù hợp.
- Cache backend kiểm tra quyền ở phía server; không dựa vào client tự đặt tên key.
- Có audit cho writer, key, thời gian và run ID khi nền tảng hỗ trợ.

Nếu cache service không hỗ trợ ACL đủ chi tiết, tách cache backend, bucket, project hoặc storage credential theo trust domain. Một tiền tố key có thể hỗ trợ tổ chức dữ liệu nhưng không ngăn client có quyền ghi tùy ý vào tiền tố khác nếu backend không enforce.

## 8. Không phục hồi workspace của job không tin cậy vào job đặc quyền

Workspace thường chứa nhiều hơn output cần truyền: source tree, `.git`, script, file cấu hình, package cache, file tạm và trạng thái tiến trình. Đóng gói toàn bộ workspace rồi khôi phục vào job đặc quyền có thể đưa theo những thành phần không được dự định sử dụng.

Các quy tắc:

- Tạo workspace mới cho job đặc quyền; checkout lại commit đã xác minh nếu cần source.
- Không dùng chung thư mục làm việc hoặc volume có thể ghi giữa job không tin cậy và job đặc quyền.
- Không restore nguyên thư mục repository từ job untrusted vào release job.
- Chỉ chuyển các file đầu ra được xác định rõ qua artifact store.
- Loại `.git`, hook, credential, file môi trường, cache và file tạm khỏi gói chuyển giao trừ khi có nhu cầu đã được review.
- Không thực thi script từ workspace đã được ghi bởi job khác nếu chưa xác minh producer và digest.

Nếu workflow cần giữ file build giữa các job, hãy tạo artifact có allowlist và manifest thay vì archive toàn bộ workspace. Job consumer tải artifact vào staging mới, xác minh và chỉ copy các file cần thiết vào vị trí dự kiến.

## 9. Tách dữ liệu khỏi mã thực thi

Một nguyên tắc quan trọng là chỉ chuyển dữ liệu đã xác minh qua ranh giới job. Nếu consumer cần script hoặc executable, hãy lấy chúng từ commit/workflow được bảo vệ hoặc package có chữ ký và provenance; không lấy từ cache do job untrusted ghi.

Ví dụ:

| Dữ liệu khôi phục | Có thể xử lý như dữ liệu? | Điều kiện trước khi job đặc quyền sử dụng |
|---|---|---|
| Object file hoặc package binary | Có, nhưng có thể chứa mã thực thi | Xác minh producer, digest, provenance, scanner và nguồn build |
| Test report dạng JSON/XML | Thường có thể đọc như dữ liệu | Giới hạn parser, kích thước, schema và đường dẫn; không thực thi nội dung |
| Cache package manager | Có thể chứa archive, script cài đặt hoặc metadata | Dùng nguồn được phép, checksum, lockfile và cài đặt trong môi trường cô lập |
| Script shell hoặc PowerShell | Là mã thực thi | Chỉ lấy từ revision được bảo vệ hoặc nguồn đã ký và review |
| File cấu hình deploy | Có thể thay đổi endpoint, target và hành vi | Kiểm tra schema, allowlist, owner và policy; không nhận giá trị quyền từ producer untrusted |
| Git repository/worktree | Chứa mã và metadata điều khiển hành vi | Checkout lại commit tin cậy; không dùng nguyên `.git` từ workspace ngoài |
| Compiler/build cache | Có thể ảnh hưởng kết quả build hoặc chứa executable | Phân vùng trust, xác minh content, dùng cache có thể tái tạo và kiểm tra output |

Ngay cả file “dữ liệu” cũng có thể kích hoạt parser vulnerability hoặc làm thay đổi quyết định. Vì vậy, parser cần giới hạn kích thước, schema, nesting và thời gian xử lý; dữ liệu không được phép chọn tùy ý command, plugin, path hoặc môi trường triển khai.

## 10. Khôi phục vào staging riêng trước khi đưa vào workspace

Không giải nén trực tiếp cache hoặc artifact vào workspace mà job đặc quyền sẽ thực thi. Tạo staging directory mới, có quyền hạn chế, sau đó xác minh toàn bộ nội dung. Chỉ chuyển các file đã được duyệt vào workspace sau khi các kiểm tra hoàn tất.

Luồng tham khảo:

```mermaid
flowchart TD
    A[Job đặc quyền cần dữ liệu] --> B[Chọn artifact/cache theo trust policy]
    B --> C[Download vào staging mới]
    C --> D[Xác minh producer, run, commit và digest]
    D --> E{Nguồn và integrity hợp lệ?}
    E -- Không --> X[Từ chối và ghi nhận finding]
    E -- Có --> F[Kiểm tra archive, path, file type và manifest]
    F --> G{Nội dung nằm trong allowlist?}
    G -- Không --> X
    G -- Có --> H[Quét và kiểm tra schema/policy]
    H --> I{Đạt policy?}
    I -- Không --> X
    I -- Có --> J[Copy file được duyệt vào workspace mới]
    J --> K[Thực thi đúng bước đã review]
```

Staging phải nằm trong filesystem riêng hoặc thư mục được kiểm soát; không được là symlink đến host path. Job không tin cậy không được ghi vào staging của job đặc quyền. Nếu kiểm tra thất bại, loại bỏ staging và dừng bước sử dụng dữ liệu; không cố sửa nội dung rồi tiếp tục như thể đã xác minh.

## 11. Kiểm tra nguồn gốc và tính toàn vẹn của dữ liệu

Digest xác định nội dung nhưng không tự chứng minh ai đã tạo nội dung đó. Chữ ký có thể chứng minh nội dung được ký bởi một khóa, nhưng consumer vẫn cần xác minh khóa thuộc producer được phép và chữ ký gắn với đúng artifact. Provenance giúp liên kết artifact với repository, commit, workflow và builder.

Trước khi khôi phục vào job đặc quyền, kiểm tra:

- Artifact/cache ID và digest khớp với metadata được lấy từ control plane tin cậy.
- Producer repository và workflow nằm trong allowlist.
- Run ID, attempt, event và commit SHA đáp ứng chính sách.
- Workflow revision đã được review và chạy trên ref được bảo vệ.
- Security gate và approval bắt buộc đã đạt.
- Chữ ký/attestation hợp lệ và signer identity được tin cậy.
- Provenance mô tả đúng builder, source revision và quy trình build.
- Digest được xác minh lại sau khi tải xuống và trước khi sử dụng.

Không lấy thông tin producer từ chính archive mà không xác minh. Một file `manifest.json` bên trong artifact có thể bị sửa cùng artifact. Hãy đối chiếu manifest với metadata hoặc attestation được lưu độc lập và ký bởi danh tính tin cậy.

## 12. Bảo vệ khỏi path traversal, symlink và file đặc biệt

Archive cache hoặc artifact có thể chứa tên file do producer kiểm soát. Nếu giải nén trực tiếp, entry như `../../path` có thể ghi ra ngoài staging. Symlink có thể trỏ ra ngoài thư mục, hardlink có thể tham chiếu file khác, còn file đặc biệt có thể tạo hành vi ngoài dự kiến.

Trước khi giải nén:

- Từ chối đường dẫn tuyệt đối, drive prefix, UNC path và thành phần `..`.
- Chuẩn hóa dấu phân cách và xác minh đường dẫn sau phân giải vẫn nằm trong staging root.
- Từ chối symlink, hardlink, device node, FIFO và socket trừ khi có nhu cầu rõ ràng đã được phê duyệt.
- Không theo symlink khi tạo hoặc ghi file; dùng API filesystem an toàn theo directory handle khi có rủi ro race condition.
- Giới hạn số entry, kích thước mỗi file, tổng dung lượng giải nén, độ sâu thư mục và độ dài tên.
- Phát hiện tên trùng sau chuẩn hóa Unicode hoặc quy tắc case-insensitive của hệ điều hành đích.
- Không cho archive ghi đè file cấu hình hoặc script đã tồn tại trong workspace.

Kiểm tra chuỗi tên file đơn thuần không đủ nếu filesystem có symlink hoặc khác biệt giữa Windows và POSIX. Dùng thư viện giải nén có cơ chế bảo vệ đã được kiểm chứng và xác minh inventory sau khi giải nén.

## 13. Chuẩn hóa owner, mode và quyền thực thi

Archive có thể mang metadata về owner, group, permission bit hoặc executable flag. Không để dữ liệu do producer không tin cậy quyết định quyền file trong workspace đặc quyền.

Sau khi xác minh nội dung:

- Gán owner/group theo user job đặc quyền hoặc user không đặc quyền được chỉ định.
- Loại setuid, setgid và sticky bit nếu không có yêu cầu được phê duyệt.
- Mặc định file dữ liệu không executable; chỉ bật executable cho file trong allowlist và có nguồn tin cậy.
- Giới hạn mode thư mục và file theo nguyên tắc least privilege.
- Không giữ owner ID tùy ý hoặc ACL từ archive nếu chúng không thuộc policy.
- Kiểm tra file capability và extended attributes nếu nền tảng/định dạng có thể bảo toàn chúng.
- Không để file khôi phục thay đổi quyền truy cập của file khác qua hardlink hoặc symlink.

Việc đặt lại mode không làm script trở nên đáng tin cậy. Script vẫn phải đến từ source revision hoặc package đã xác minh. Quyền thực thi chỉ là một thuộc tính filesystem, không phải bằng chứng về nguồn gốc hay tính an toàn.

## 14. Loại bỏ các thư mục và file điều khiển không cần thiết

Một số đường dẫn trong workspace có thể làm thay đổi cách công cụ hoạt động. Đặc biệt, `.git` có thể chứa hook path, config, alternate object database, remote URL hoặc credential helper. Các file môi trường có thể thay đổi biến mà job đọc; cấu hình cloud/Git có thể chuyển hướng request; thư mục cache có thể chứa executable hoặc plugin.

Không khôi phục các vị trí sau từ producer không tin cậy vào job đặc quyền:

- `.git/hooks`, `.git/config`, `.git/objects/info/alternates` và toàn bộ `.git` nếu không cần.
- `.ssh`, `.aws`, `.azure`, `.kube`, `.config` và credential store.
- `.env`, file secret, token, private key và file chứng thư có private key.
- File cấu hình runner/agent, shell profile, startup script và systemd/service config.
- `PATH` wrapper, compiler wrapper, plugin directory hoặc script khởi động không được kiểm soát.
- Cache của package manager hoặc build tool nếu nguồn/namespace không đáng tin.
- File tạm, crash dump, log debug hoặc report có thể chứa credential.

Nếu cần source code, job đặc quyền nên checkout lại commit đã xác minh bằng cơ chế SCM của chính job. Nếu cần output, chỉ lấy những file được khai báo trong manifest và đã qua kiểm tra. Không dùng một archive workspace đầy đủ làm phương tiện chuyển giao mặc định.

## 15. Quản lý package manager cache và script cài đặt

Package manager cache thường được dùng để tránh tải lại dependency. Nhưng package archive có thể chứa script cài đặt, plugin, metadata và binary. Một cache được ghi bởi job untrusted có thể làm job đặc quyền cài package giả hoặc thực thi hook khi restore/install.

Biện pháp:

- Tách cache theo hệ sinh thái, repository, trust domain, OS/architecture và lockfile hash.
- Chỉ khôi phục từ namespace mà job đặc quyền được phép đọc.
- Xác minh package integrity/checksum theo lockfile và registry tin cậy.
- Dùng chế độ frozen/locked để package manager không tự giải quyết dependency mới ngoài lockfile.
- Tránh chạy install script từ package không được review trong job có secret hoặc quyền deploy.
- Nếu cần cài dependency, thực hiện trong job build cô lập trước; job đặc quyền chỉ nhận artifact cuối đã xác minh.
- Không cache file cấu hình chứa token registry hoặc credential helper.
- Xóa cache khi phát hiện package bị thu hồi, bị đầu độc hoặc nguồn registry bị xâm nhập.

Một số package manager có cache content-addressed hoặc xác minh integrity; đây là lớp bảo vệ hữu ích nhưng không thay thế trust boundary. Nếu một package hợp lệ có script cài đặt độc hại hoặc phiên bản bị xâm nhập, checksum từ lockfile chỉ chứng minh tải đúng package đã khóa, không chứng minh package an toàn.

## 16. Compiler cache và build cache có thể ảnh hưởng kết quả

Compiler cache và build cache không chỉ là dữ liệu tải xuống. Chúng có thể cung cấp object file, output trung gian hoặc kết quả của bước build trước. Nếu cache được chia sẻ giữa trust domain, job đặc quyền có thể nhận output đã bị thay đổi mà không thực hiện lại toàn bộ quá trình build.

Hãy cân nhắc:

- Phân vùng cache theo compiler version, flags, target, source identity và trust domain.
- Không import cache được ghi bởi pull request hoặc fork vào release build.
- Xác minh checksum và định danh cache entry nếu công cụ hỗ trợ.
- Không dùng cache làm nguồn duy nhất của binary phát hành; có thể rebuild khi cần đảm bảo tính toàn vẹn.
- Ghi lại cache hit/miss và cache namespace trong build provenance khi phù hợp.
- Xóa cache sau khi compiler/toolchain hoặc build policy thay đổi.
- Không để job untrusted ghi cache dùng chung mà job đặc quyền đọc.

Với build yêu cầu mức bảo đảm cao, cân nhắc build lại từ source đã xác minh trong môi trường sạch và so sánh digest hoặc kết quả tái lập. Cache có thể vẫn được dùng để tăng tốc các bước không ảnh hưởng đến tính toàn vẹn, nhưng cần chứng minh cách cache tham gia vào build và cách xác minh output.

## 17. Không đưa secret vào cache hoặc dữ liệu khôi phục

Cache có thể giữ biến môi trường, file cấu hình package manager, credential helper hoặc file tạm được tạo trong lúc job chạy. Nếu cache được chia sẻ, secret có thể đi từ job có quyền cao sang job khác hoặc ngược lại.

Quy tắc:

- Không cache thư mục home hoặc workspace toàn phần nếu chúng có thể chứa secret.
- Không đưa token, password, private key hoặc file `.env` vào cache key, payload hay metadata.
- Không lưu file cấu hình đã ghi credential dạng plaintext.
- Dùng secret manager/federation để mỗi job tự nhận credential; không truyền qua cache hoặc artifact.
- Kiểm tra cache content trước khi lưu và trước khi khôi phục trong job nhạy cảm.
- Dùng cache namespace riêng cho job có quyền cao và hạn chế thời hạn lưu.
- Khi phát hiện secret trong cache, thu hồi credential trước, sau đó xử lý mọi bản sao.

Masking log không ngăn secret được lưu trong cache. Nếu một công cụ cần credential để tải package, hãy cấu hình cơ chế secret tạm thời hoặc credential helper chỉ tồn tại trong process/job và bảo đảm cache chỉ chứa package data cần thiết.

## 18. Ví dụ workflow tách cache untrusted và cache protected

Ví dụ dưới đây là pseudocode, không phải cú pháp của một CI provider cụ thể. Mục đích là thể hiện hai miền cache và cách job release không đọc cache do pull request tạo.

```yaml
jobs:
  validate_pr:
    trust_domain: untrusted
    cache:
      read: pr-cache
      write: pr-cache
    permissions:
      source: read
      release_registry: none
    steps:
      - restore_cache: pr-cache
      - run_tests
      - save_cache: pr-cache

  protected_build:
    trust_domain: protected
    if: verified_protected_commit
    cache:
      read: protected-build-cache
      write: protected-build-cache
    permissions:
      source: read
      build_artifact: write_scoped
    steps:
      - restore_cache: protected-build-cache
      - checkout_verified_commit
      - build_and_test
      - publish_artifact_with_digest_and_provenance

  release:
    trust_domain: release
    if: approved_release
    cache:
      read: none
      write: none
    permissions:
      artifact: read_verified
      signing: scoped
      production: environment_scoped
    steps:
      - download_artifact_by_id
      - verify_producer_digest_and_provenance
      - inspect_staged_files
      - sign_or_deploy_exact_digest
```

Trong ví dụ, job release bỏ qua cache và nhận artifact bất biến từ producer được xác minh. Nếu cần cache để tăng tốc, phải có cache namespace riêng, producer đáng tin và kiểm tra integrity; không được fallback sang cache untrusted. Quyền `read_verified` và `environment_scoped` là nhãn mô tả, cần ánh xạ thành quyền thật của nền tảng.

## 19. Ví dụ quy trình khôi phục artifact vào staging

Pseudocode sau minh họa trình tự xử lý. Tên hàm không phải API cụ thể.

```text
create_new_staging_directory(owner=job_user, mode=0700)

artifact = download_by_immutable_id(artifact_id)
verify_digest(artifact, expected_digest_from_trusted_metadata)
verify_attestation(
    artifact,
    approved_repository,
    approved_workflow,
    protected_commit,
    required_policy_version
)

entries = inspect_archive_without_extracting(artifact)
reject_absolute_or_traversal_paths(entries)
reject_symlinks_hardlinks_and_special_files(entries)
enforce_entry_count_and_size_limits(entries)
require_manifest_allowlist(entries)

extract_safely(entries, staging_directory)
normalize_owner_and_permissions(staging_directory)
scan_files_and_validate_schema(staging_directory)
verify_expected_inventory(staging_directory, signed_manifest)

copy_only_approved_files(staging_directory, fresh_job_workspace)
record_digest_producer_and_validation_result()
```

Điểm quan trọng là kiểm tra digest và attestation trước khi tin producer, kiểm tra archive trước khi giải nén, sau đó xác minh inventory thực tế. Nếu manifest nằm trong artifact, phải xác minh chữ ký hoặc đối chiếu với metadata độc lập; không để producer không tin cậy tự khai báo file nào được phép. Việc chuẩn hóa permission không thay thế kiểm tra nội dung và nguồn.

## 20. Quy tắc đối với cache fallback và cache miss

Cache fallback có thể cải thiện tốc độ nhưng làm phức tạp trust boundary. Ví dụ, job release yêu cầu key theo lockfile mới nhưng không có exact hit; hệ thống tự khôi phục key prefix cũ. Nếu prefix đó được ghi bởi job khác hoặc nhánh khác, job có thể nhận dữ liệu ngoài dự kiến.

Đối với job đặc quyền:

- Exact key phải thuộc đúng trust domain và được ghi bởi producer được phép.
- Không fallback sang key từ pull request, fork hoặc nhánh chưa bảo vệ.
- Nếu cache miss, tải dependency từ registry được phê duyệt và xác minh integrity, hoặc rebuild trong môi trường sạch.
- Ghi nhận cache miss và nguồn thay thế để có thể truy nguyên.
- Không dùng cache stale nếu policy yêu cầu dữ liệu advisory, toolchain hoặc package mới hơn.
- Khi cache backend không thể chứng minh nguồn ghi, bỏ qua cache trong bước nhạy cảm.

Cache miss là tình huống bình thường. Job đặc quyền nên có đường xử lý an toàn khi cache không tồn tại, thay vì nới rộng restore prefix hoặc dùng cache bất kỳ để giữ tốc độ.

## 21. Quản lý cache poisoning và sự cố workspace contamination

Cache poisoning xảy ra khi dữ liệu được lưu vào cache có thể khiến consumer sử dụng nội dung không đúng dự kiến. Workspace contamination xảy ra khi file hoặc trạng thái từ job trước còn tồn tại và ảnh hưởng đến job sau. Hai tình huống có thể xảy ra cùng lúc trên runner persistent.

Khi phát hiện dấu hiệu:

1. Dừng job đặc quyền đang dùng cache/workspace liên quan.
2. Ghi lại cache key, namespace, writer run ID, artifact ID, digest và runner ID.
3. Vô hiệu hóa cache key hoặc namespace bị ảnh hưởng; không chỉ xóa local cache của một runner.
4. Cô lập runner nếu workspace hoặc filesystem có thể đã bị sửa.
5. Kiểm tra producer, workflow, event và commit đã ghi dữ liệu.
6. Xác định job đặc quyền nào đã khôi phục và thực thi file từ dữ liệu đó.
7. Thu hồi credential nếu mã bị đầu độc có thể đã chạy trong job có quyền cao.
8. Quarantine artifact được tạo trong khoảng thời gian nghi ngờ và xác minh provenance.
9. Tạo workspace/runner sạch, khôi phục từ producer tin cậy và chạy lại gate.
10. Sửa ACL, cache key, restore prefix, workspace lifecycle và quy trình xác minh.

Nếu cache poisoning có thể làm thay đổi binary phát hành, không chỉ xóa cache rồi tiếp tục deploy. Xác định artifact nào được tạo từ cache bị ảnh hưởng, đánh giá digest và build provenance, rồi rebuild/release lại nếu cần.

## 22. Thiết kế workspace sạch cho job đặc quyền

Job đặc quyền nên bắt đầu với workspace mới, có cấu trúc xác định và quyền filesystem tối thiểu. Không tái sử dụng thư mục từ job khác nếu không có lý do rõ ràng. Việc tạo workspace sạch giúp giảm ảnh hưởng của file ẩn, symlink, hook, biến môi trường và output còn sót.

Một cấu trúc tham khảo:

```text
privileged-job-<run-id>/
  source/       # Checkout lại commit đã xác minh
  staging/      # Artifact/cache tải về để kiểm tra
  approved/     # Chỉ file đã qua kiểm tra được copy vào đây
  output/       # Kết quả của job đặc quyền
  tmp/          # File tạm, không được đưa vào artifact
```

Thư mục phải được tạo bởi hệ thống runner hoặc job bootstrap tin cậy; không lấy tên đường dẫn từ payload không tin cậy. `source` được checkout từ commit đã xác minh; `staging` không được thực thi; `approved` chỉ nhận file allowlist; `output` là đầu ra mới. Khi job kết thúc, xóa workspace hoặc hủy runner theo vòng đời, sau khi lưu bằng chứng cần thiết.

## 23. Không để dữ liệu khôi phục quyết định lệnh hoặc mục tiêu triển khai

Một manifest có thể mô tả file artifact và digest, nhưng không nên được phép tự chọn command, plugin, runner pool, cloud account hoặc environment. Nếu job đặc quyền đọc file cấu hình từ artifact rồi thực thi trực tiếp, producer có thể điều khiển hành vi của job.

Hãy giới hạn manifest theo schema và allowlist:

- Cho phép định danh artifact, digest, version và danh sách file dự kiến.
- Không cho phép trường `command`, `shell`, `script`, `preDeployHook` hoặc plugin tùy ý.
- Môi trường đích và cloud account do workflow tin cậy quyết định.
- Runner pool và danh tính triển khai không được chọn từ dữ liệu producer.
- Các trường ảnh hưởng quyền phải được lấy từ metadata đã xác thực hoặc policy control plane.
- Từ chối trường không biết hoặc kiểu dữ liệu không đúng nếu schema yêu cầu strict validation.

Nếu sản phẩm có nhu cầu hook/plugin, hãy coi chúng là mã thực thi: review nguồn, ghim revision, xác minh chữ ký và chỉ cho phép danh sách đã được phê duyệt. Không đưa hook vào artifact từ job không tin cậy rồi chạy trong job deploy.

## 24. Bảo vệ cache và workspace trên runner persistent

Runner persistent có thể giữ cache giữa nhiều job. Nếu các job khác trust domain chạy trên cùng host, cần bảo đảm chúng không đọc hoặc ghi vào cùng thư mục cache, workspace, process hay socket. Việc chỉ xóa workspace ở cuối job có thể không đủ nếu job bị kill đột ngột hoặc script độc hại thay đổi cleanup.

Các biện pháp:

- Tách user hệ điều hành và thư mục theo runner/job; quyền truy cập không cho user khác đọc/ghi.
- Dùng volume hoặc filesystem riêng cho job có mức tin cậy khác nhau.
- Xóa workspace trước khi cấp job mới; xác minh cleanup thành công.
- Không dùng chung package cache có thể chứa executable hoặc hook giữa untrusted và privileged jobs.
- Giới hạn quyền của runner agent; job không được truy cập file cấu hình hoặc process agent.
- Cân nhắc runner ephemeral cho job xử lý mã ngoài hoặc có credential production.
- Theo dõi dung lượng, file lạ, symlink và permission bất thường trong thư mục cache.

Nếu không thể chứng minh cleanup hoặc phân vùng filesystem, không chạy job đặc quyền trên runner đã chạy mã không tin cậy. Hủy và tạo runner mới từ image sạch thường là cách khôi phục đáng tin cậy hơn.

## 25. Checklist trước khi job đặc quyền khôi phục dữ liệu

Trước khi một job có quyền ký, publish, deploy hoặc truy cập tài nguyên nhạy cảm khôi phục cache/artifact/workspace, hãy xác nhận:

- [ ] Producer, repository, workflow, event, ref, commit và run ID được xác minh từ metadata tin cậy.
- [ ] Cache namespace hoặc artifact ID thuộc trust domain mà job được phép đọc.
- [ ] Job không tin cậy không có quyền ghi vào cache namespace được job đặc quyền sử dụng.
- [ ] Restore key và fallback prefix không thể đưa dữ liệu từ fork/PR/unprotected branch vào job đặc quyền.
- [ ] Cache không được dùng làm nguồn sự thật cho binary hoặc quyết định phê duyệt.
- [ ] Workspace của job đặc quyền được tạo mới; không tái sử dụng thư mục ghi được từ job trước.
- [ ] Dữ liệu được tải vào staging riêng, không giải nén trực tiếp vào workspace thực thi.
- [ ] Digest, chữ ký, provenance và policy gate được xác minh trước khi sử dụng.
- [ ] Archive được kiểm tra path traversal, symlink, hardlink, file đặc biệt và giới hạn tài nguyên.
- [ ] Owner, mode, executable bit và extended attributes được chuẩn hóa theo policy.
- [ ] `.git`, hook, credential, file môi trường, startup script và cấu hình host bị loại trừ nếu không được phép.
- [ ] Manifest dùng schema strict; dữ liệu không thể tự chọn command, runner, identity hoặc môi trường đích.
- [ ] Chỉ file allowlist đã qua scan/validation được copy vào workspace.
- [ ] Cache miss có đường xử lý an toàn; không fallback sang namespace kém tin cậy.
- [ ] Có audit cho producer, cache key/artifact digest, validation result và job consumer.
- [ ] Có quy trình vô hiệu hóa cache, cô lập runner và thu hồi credential khi phát hiện poisoning.

## 26. Nguyên tắc áp dụng

Job đặc quyền không được xem cache hoặc workspace khôi phục là đáng tin chỉ vì dữ liệu đến từ hệ thống nội bộ. Phân vùng cache theo trust domain và enforce quyền ghi ở backend; không cho job untrusted ghi namespace mà release/deploy có thể đọc. Tránh restore prefix rộng, không truyền nguyên workspace giữa các job và không để cache quyết định nội dung artifact phát hành.

Hãy tạo workspace mới cho job đặc quyền, tải dữ liệu vào staging, xác minh producer, run, commit, digest, chữ ký và provenance, rồi kiểm tra archive, file type, đường dẫn, permission, manifest và policy. Chỉ copy file allowlist đã được duyệt vào vùng làm việc thực thi. Nếu không xác minh được nguồn hoặc tính toàn vẹn, bỏ qua cache và tái tạo dữ liệu từ nguồn tin cậy. Cách này ngăn dữ liệu do job ít tin cậy tạo ra trở thành mã chạy với credential và quyền cao của pipeline.
