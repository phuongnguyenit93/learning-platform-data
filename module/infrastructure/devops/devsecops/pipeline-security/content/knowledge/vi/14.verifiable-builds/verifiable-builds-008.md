# Xác minh gói sau bước xử lý cuối thay vì chỉ trước khi đóng gói

Một pipeline có thể quét source, kiểm tra binary và xác minh dependency trước khi đóng gói, nhưng gói phát hành cuối cùng vẫn có thể khác với những gì đã được kiểm tra. Các bước như nén, tạo archive, chèn metadata, đóng dấu phiên bản, ký nhúng, tạo installer, thêm manifest hoặc dựng lại container image có thể thay đổi byte, thêm file, loại bỏ file hoặc kéo theo thành phần mới. Nếu security gate chỉ chạy trước các bước đó, pipeline chưa chứng minh được chính xác artifact mà người dùng tải xuống hoặc môi trường production nhận được là artifact đã được kiểm tra.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, đối tượng cần xác minh là gói cuối cùng sau mọi phép biến đổi có thể ảnh hưởng đến nội dung phát hành. Pipeline phải kiểm tra cấu trúc và nội dung của package hoàn chỉnh, xác minh chữ ký và metadata, tính digest cuối cùng, rồi gắn SBOM, provenance và kết quả security gate với đúng digest đó. Sau khi đã xác minh, mọi thay đổi byte hoặc đóng gói lại đều tạo ra một đối tượng mới cần được xác minh lại.

## 1. Vì sao kiểm tra trước khi đóng gói là chưa đủ?

Kiểm tra source hoặc thư mục build trả lời câu hỏi về đầu vào và đầu ra ở một thời điểm. Nó không tự chứng minh archive, installer, package registry object hoặc image cuối cùng giữ nguyên những nội dung đó.

Một số bước xử lý cuối có thể làm thay đổi artifact:

- Nén hoặc tạo archive có thể thêm file, thay đường dẫn, thay quyền file hoặc đưa nhầm file tạm vào package.
- Chèn version, build number, manifest hoặc metadata có thể thay nội dung file.
- Strip symbol, minify, bundle hoặc tối ưu binary tạo ra byte khác với binary đã quét trước đó.
- Ký nhúng như ký executable hoặc JAR có thể sửa chính package.
- Tạo installer có thể thêm script cài đặt, service, driver hoặc cấu hình không có trong thư mục build ban đầu.
- Đóng gói container có thể thêm layer, label, entrypoint, user, script hoặc base image khác.
- Repack hoặc publish có thể đổi manifest, compression, file permission hoặc nội dung archive.
- Công cụ release có thể tạo thêm checksum, metadata hoặc file phụ trợ sau security gate.

Ví dụ, pipeline quét thư mục dist, sau đó tạo installer chứa thêm script cài đặt và một file cấu hình. Kết quả scan trước đó không bao phủ các file được thêm. Tương tự, binary đã được kiểm tra có thể bị thay bằng một bản khác khi bước ký hoặc đóng gói đọc nhầm đường dẫn.

Nguyên tắc là xác định chính xác **đối tượng phát hành** và kiểm tra nó sau bước biến đổi cuối cùng. Không suy luận rằng package an toàn chỉ vì các thành phần nguồn của nó đã vượt qua kiểm tra.

## 2. Phân biệt các đối tượng cần xác minh

Một quy trình build có thể có nhiều digest hợp lệ ở các giai đoạn khác nhau. Cần ghi rõ digest nào đại diện cho source, binary trung gian, package cuối, image manifest hoặc file chữ ký.

| Đối tượng | Ví dụ | Vai trò trong xác minh |
|---|---|---|
| Source revision | Commit SHA và workflow revision | Xác định mã và định nghĩa build đã được dùng |
| Build output | Binary hoặc thư mục dist | Đầu ra trung gian trước khi đóng gói |
| Package cuối | Archive, installer, package file | Đối tượng người dùng hoặc hệ thống nhận thực tế |
| OCI image digest | Digest của image manifest/index | Định danh nội dung image bất biến |
| Signature | Detached signature, chữ ký nhúng hoặc certificate | Chứng minh nguồn ký và tính toàn vẹn theo cơ chế ký |
| SBOM | Danh sách component của artifact | Mô tả thành phần thực tế có trong gói |
| Provenance/attestation | Statement về builder, source và quy trình | Liên kết artifact với cách nó được tạo |
| Release reference | Package version, registry coordinate hoặc deployment record | Cho phép truy xuất artifact đã phát hành |

Không dùng tên file, version string hoặc tag mutable làm bằng chứng duy nhất về danh tính artifact. Dùng digest mật mã của nội dung cuối cùng và giữ quan hệ giữa digest đó với source commit, builder, package coordinate, chữ ký và lần triển khai.

## 3. Xác định ranh giới của bước xử lý cuối

Trước khi thiết kế security gate, lập danh sách mọi bước có thể thay đổi nội dung hoặc cách package được cài đặt/chạy. Không chỉ xem các command trong workflow; cần xem cả script được gọi, plugin, action, build tool, signing service và công cụ publish.

Các câu hỏi cần trả lời:

1. Bước nào tạo ra archive, installer hoặc image cuối?
2. Sau khi tạo package còn bước nào sửa byte, thêm file, strip, nén lại hoặc chèn metadata?
3. Chữ ký được nhúng vào artifact hay lưu thành file detached/attestation riêng?
4. Có bước publish nào chuyển đổi, repackage hoặc tạo registry-specific manifest không?
5. Công cụ cuối có chạy script hoặc plugin từ dependency không?
6. Gói phát hành thực tế nằm ở đường dẫn, registry coordinate hoặc digest nào?
7. Artifact nào được scanner kiểm tra và artifact nào được release job upload?

Đặt ranh giới xác minh sau bước cuối cùng có thể làm thay đổi package. Nếu registry hoặc nền tảng phát hành tự chuyển đổi nội dung, cần xác minh object sau khi publish bằng cách tải lại theo digest hoặc dùng API trả về digest bất biến từ registry.

## 4. Kiểm tra package hoàn chỉnh sau khi tạo

Sau khi package được tạo, kiểm tra cả tính toàn vẹn, cấu trúc và nội dung:

- Tính digest của file/package cuối và ghi nhận kích thước.
- Kiểm tra archive có file lạ, file trùng tên, đường dẫn traversal hoặc file nằm ngoài allowlist không.
- Kiểm tra executable, script cài đặt, plugin, driver và file cấu hình thực tế được đóng gói.
- Kiểm tra permission, owner, symlink, entrypoint, user mặc định và metadata nếu định dạng hỗ trợ.
- Giải nén hoặc mount package trong sandbox để quét nội dung, không chạy installer trực tiếp trên runner đặc quyền.
- So sánh danh sách file với manifest hoặc package layout đã review.
- Kiểm tra package không chứa secret, token, private key, file tạm, debug dump hoặc dữ liệu của runner.
- Xác minh dependency và binary trong package khớp với lockfile/SBOM hoặc inventory đã phê duyệt.

Quét thư mục build trước khi đóng gói vẫn hữu ích để phát hiện lỗi sớm. Tuy nhiên, phải có kiểm tra package cuối để phát hiện thay đổi phát sinh trong bước archive, installer, signing hoặc publish. Hai lớp kiểm tra trả lời những câu hỏi khác nhau.

### 4.1. Quét package mà không thực thi mã của nó

Không chạy script cài đặt hoặc executable của package chưa được xác minh chỉ để kiểm tra package. Dùng scanner hỗ trợ định dạng archive, hoặc giải nén trong môi trường cô lập, không có secret và quyền ghi.

Khi giải nén archive, cần bảo vệ scanner khỏi:

- Đường dẫn traversal như ../ thoát khỏi thư mục giải nén.
- Symlink trỏ ra ngoài vùng kiểm tra.
- Archive bomb gây cạn CPU, memory hoặc disk.
- File có tên trùng lặp hoặc khác biệt cách viết hoa/thường giữa hệ điều hành.
- File đặc biệt, hardlink hoặc permission nguy hiểm.

Scanner nên ghi lại digest package đầu vào, phiên bản scanner, policy, kết quả và thời điểm. Nếu scanner chỉ nhận thư mục đã giải nén, lưu quan hệ giữa digest archive và cây file được giải nén để có thể chứng minh kết quả thuộc đúng package.

## 5. Xác minh sau ký và sau đóng dấu

Không phải mọi kiểu ký đều tác động giống nhau:

- **Chữ ký detached:** chữ ký được lưu thành file hoặc object riêng. Package thường không đổi byte, nhưng chữ ký phải tham chiếu đúng digest của package.
- **Chữ ký nhúng:** chữ ký hoặc metadata ký được ghi vào chính file/package. Quá trình ký có thể thay đổi byte hoặc cấu trúc artifact.
- **Attestation/provenance riêng:** statement được lưu ngoài artifact và chứa subject digest. Statement cần được xác minh cùng artifact tương ứng.

Với chữ ký nhúng, thứ tự thường là tạo package, ký, sau đó xác minh chữ ký và tính digest của file đã ký. Không quét package trước khi ký rồi mặc định chữ ký không làm thay đổi nội dung. Với chữ ký detached, tính digest package và xác minh chữ ký/statement đều phải quy về cùng digest.

Nếu bước đóng dấu, ký, thêm metadata hoặc repack chạy sau lần scan cuối, phải chạy lại các kiểm tra liên quan trên đối tượng sau biến đổi. Chữ ký hợp lệ chỉ chứng minh chữ ký phù hợp với nội dung đã ký và identity/policy ký; nó không tự chứng minh package không có lỗ hổng hoặc không chứa mã độc.

### 5.1. Trình tự xử lý khuyến nghị

Một trình tự tổng quát:

1. Build từ source và dependency đã được pin.
2. Chạy kiểm tra sớm trên binary hoặc thư mục đầu ra để phát hiện lỗi trước khi đóng gói.
3. Tạo package/installer/image candidate.
4. Thực hiện các phép biến đổi cuối: strip, compression, metadata, version stamping và assembly.
5. Ký theo định dạng yêu cầu; nếu ký nhúng làm thay đổi package, coi đây là một lần biến đổi nội dung.
6. Quét và kiểm tra package hoàn chỉnh sau mọi biến đổi.
7. Xác minh chữ ký, certificate, signer identity, timestamp và policy ký.
8. Tính digest cuối cùng của đúng object sẽ phát hành.
9. Tạo hoặc xác minh SBOM, provenance và security result gắn với digest cuối.
10. Publish đúng digest; tải lại hoặc xác minh digest do registry trả về.
11. Ghi release/deployment record tham chiếu digest bất biến.

Nếu policy yêu cầu ký sau khi scanner hoàn tất, có thể ký package cuối rồi xác minh lại chữ ký và digest. Nếu bước ký thay đổi nội dung, phải bảo đảm kết quả scan vẫn áp dụng cho nội dung cuối hoặc chạy scan lại sau ký. Không có một thứ tự duy nhất cho mọi định dạng; điểm bắt buộc là mọi phép biến đổi nội dung đều nằm trước lần xác minh cuối của artifact được phát hành.

## 6. Gắn SBOM và provenance với đúng digest

SBOM được tạo từ source hoặc thư mục build có thể không phản ánh chính xác package cuối nếu bước đóng gói thêm hoặc loại bỏ component. Với package cuối, cần tạo hoặc xác minh inventory từ nội dung thực tế sau khi hoàn tất các bước biến đổi.

Provenance cần liên kết:

- Subject là digest của package/image cuối cùng.
- Source repository và commit SHA.
- Workflow/build definition revision.
- Builder identity và môi trường build.
- Dependency/materials đầu vào và phiên bản công cụ quan trọng.
- Thời điểm và quy trình tạo artifact.
- Các bước biến đổi cuối, signing và packaging có ảnh hưởng nội dung.

Nếu SBOM hoặc provenance được tạo trước khi đóng dấu/ký nhúng, cần đánh giá chúng có còn mô tả đúng nội dung cuối không. Nếu package thay đổi digest, statement cũ không còn chứng minh trực tiếp cho package mới. Tạo statement mới hoặc bổ sung quan hệ chuyển đổi có thể kiểm chứng.

Không dùng tag như latest làm subject thay cho digest. Với OCI image, dùng digest của manifest hoặc index tương ứng với image thực tế được deploy. Với archive hoặc installer, dùng hash của file cuối được lưu trong registry/release store.

## 7. Xác minh object sau khi publish

Một số registry hoặc release service có thể biến đổi metadata, tạo manifest, chuyển đổi định dạng hoặc xử lý package khi upload. Vì vậy, digest tính trước publish cần được so sánh với digest mà registry lưu hoặc trả về.

Quy trình nên:

1. Tính digest trước upload và lưu cùng run ID.
2. Upload đúng file hoặc image đã xác minh, không rebuild/repackage trong publish job.
3. Nhận registry digest hoặc identifier bất biến.
4. Nếu có thể, tải object về hoặc đọc nội dung theo digest và tính lại.
5. So sánh digest; nếu không khớp, dừng release và điều tra.
6. Gắn chữ ký, SBOM, provenance và scan result với digest mà người dùng sẽ tải hoặc môi trường sẽ deploy.

Không để release job chọn package bằng tag mutable rồi giả định tag vẫn trỏ đến object đã scan. Promote cùng một digest giữa staging và production; nếu cần tạo package mới hoặc chuyển đổi định dạng, coi đó là artifact mới và chạy lại security gate.

## 8. Ví dụ pipeline kiểm tra package cuối

Ví dụ shell dưới đây minh họa nguyên tắc: hoàn tất packaging, quét chính file cuối, xác minh chữ ký và tính digest cuối. Các script ci/ đại diện cho công cụ nội bộ đã được pin và review; chúng phải nhận đúng file package, không tự build lại hoặc thay đổi nội dung.

~~~bash
set -euo pipefail

package="out/release/application.tar.gz"

# Package đã được tạo và mọi bước đóng dấu/repack đã hoàn tất.
test -s "$package"

# Quét đúng package cuối; scanner không được thực thi nội dung package.
ci/scan-package --input "$package" --policy release

# Xác minh chữ ký theo trust policy của tổ chức.
ci/verify-package-signature --input "$package" --policy release-signers

# Tính digest sau các bước biến đổi và xác minh.
sha256sum "$package" > out/release/application.tar.gz.sha256

# Tạo metadata phát hành tham chiếu digest cuối.
ci/create-release-record \
  --package "$package" \
  --digest-file out/release/application.tar.gz.sha256
~~~

Nếu verify-package-signature hoặc create-release-record sửa package, thứ tự này không còn đúng: phải đặt bước sửa nội dung trước scan/signature verification và tính lại digest sau cùng. File checksum cũng cần được bảo vệ hoặc ký; không đặt checksum cạnh package rồi coi đó là bằng chứng độc lập nếu cả hai có thể bị thay cùng lúc.

Đối với OCI image, tham chiếu digest sau khi push và xác minh signature/provenance trên digest đó. Không dùng tag làm căn cứ duy nhất. Đối với installer có chữ ký nhúng, xác minh chữ ký trên file cuối sau khi ký và ghi hash của đúng file đã ký.

## 9. Security gate phải gắn với artifact cuối

Security gate có thể gồm nhiều kết quả khác nhau:

| Gate | Đối tượng kiểm tra | Bằng chứng cần gắn |
|---|---|---|
| Malware/file scan | Package/archive/image cuối | Digest đầu vào, scanner version, policy và kết quả |
| Vulnerability scan | Component thực tế trong package | SBOM hoặc inventory gắn với digest |
| Secret scan | File và metadata trong package | Digest, phạm vi quét và kết quả |
| Package structure | File, path, permission, entrypoint và script | Manifest package và kết quả validation |
| Signature verification | Package cuối và signer | Digest, signer identity, certificate chain và policy |
| Provenance verification | Artifact cuối và builder | Subject digest, source, workflow và builder identity |
| License/policy | Component trong package | SBOM digest, policy version và decision |
| Release approval | Digest được phát hành | Approver, environment, thời điểm và artifact digest |

Kết quả PASS chỉ có ý nghĩa khi đầu vào gate là đúng artifact. Nếu scanner nhận file trung gian nhưng release job upload file khác, trạng thái pass không bảo vệ được package phát hành. Mỗi gate cần lưu digest đầu vào và pipeline cần kiểm tra digest đó trùng với digest cuối được promote.

Không cho phép ngoại lệ bằng cách thay đổi tag hoặc bỏ qua scan mà không ghi rõ owner, lý do, phạm vi, thời hạn và phê duyệt. Nếu artifact thay đổi sau khi gate pass, quyết định cũ phải được coi là không còn áp dụng cho digest mới.

## 10. Phát hiện sai lệch giữa artifact được kiểm tra và artifact được phát hành

Theo dõi các tín hiệu:

- Digest trước và sau ký/đóng dấu/repack khác nhau nhưng không có bước biến đổi được khai báo.
- Digest scanner ghi nhận không trùng digest của package publish.
- Registry trả về digest khác với digest trước upload.
- Package cuối chứa file, script hoặc dependency không có trong manifest/SBOM.
- Signature hợp lệ nhưng subject digest không phải artifact đang phát hành.
- Provenance subject trỏ đến binary trung gian thay vì package cuối.
- Release job tải package theo tag mutable hoặc tạo lại package sau gate.
- Có file tạm, secret, debug symbol hoặc cấu hình môi trường trong package phát hành.
- Công cụ xử lý cuối hoặc plugin thay đổi version/configuration ngoài dự kiến.

Log cần ghi run ID, job ID, source SHA, workflow revision, package coordinate, digest ở từng giai đoạn, signer identity, scanner/policy version, registry digest và deployment reference. Không ghi secret hoặc private key. Dùng hệ thống lưu trữ evidence độc lập với runner để job không thể sửa kết quả đã ghi.

## 11. Ứng phó khi package cuối không khớp bằng chứng

Nếu digest, nội dung hoặc chữ ký không khớp:

1. Dừng publish hoặc promotion; không deploy package đang có sai lệch.
2. Quarantine object trong registry/release store nếu đã upload.
3. Giữ package, digest, signature, SBOM, provenance, log và run reference phục vụ điều tra.
4. Xác định bước cuối nào đã thay đổi nội dung và job/principal nào thực hiện.
5. Kiểm tra runner, tool, plugin, signing service, registry và artifact transfer.
6. Nếu nghi credential hoặc signing key bị lộ, revoke/rotate và rà soát các artifact khác được ký trong cùng khoảng thời gian.
7. Build/repackage lại từ source và builder đã xác minh; tạo digest, scan, signature và provenance mới.
8. Chỉ phát hành lại sau khi mọi gate áp dụng cho digest cuối mới đều đạt.

Không sửa checksum hoặc provenance để khớp với một package chưa xác minh. Bằng chứng phải mô tả artifact thực tế và nguồn tạo của nó; nếu không thể giải thích sai lệch, coi artifact là không đáng tin.

## 12. Checklist xác minh sau bước xử lý cuối

- [ ] Đã xác định mọi bước có thể sửa byte, thêm/bớt file hoặc thay metadata của package.
- [ ] Security gate cuối chạy trên archive, installer hoặc image hoàn chỉnh.
- [ ] Nội dung package được kiểm tra trong sandbox; không thực thi mã chưa xác minh.
- [ ] File, path, permission, script, dependency và secret trong package được kiểm tra.
- [ ] Chữ ký nhúng/detached được xác minh đúng với digest của package cuối.
- [ ] Digest được tính sau mọi phép biến đổi nội dung.
- [ ] SBOM và provenance mô tả package cuối và subject digest chính xác.
- [ ] Scanner, policy version, kết quả và digest đầu vào được lưu.
- [ ] Digest trước upload được so sánh với object bất biến trong registry.
- [ ] Release/deploy dùng digest đã xác minh, không chỉ dùng tag mutable.
- [ ] Mọi thay đổi sau gate buộc phải xác minh lại artifact mới.
- [ ] Có quy trình quarantine, điều tra và build lại khi digest hoặc evidence không khớp.

## Kết luận

Xác minh source hoặc binary trước đóng gói là cần thiết nhưng chưa chứng minh package phát hành cuối cùng an toàn. Nén, chèn metadata, ký nhúng, tạo installer, thêm layer hoặc repack có thể làm thay đổi nội dung và tạo thêm đường thực thi. Pipeline cần quét package hoàn chỉnh sau các bước biến đổi, xác minh chữ ký theo đúng digest, tạo SBOM/provenance gắn với subject cuối và so sánh digest với object được lưu trong registry. Khi artifact thay đổi sau security gate, phải xem đó là artifact mới và chạy lại các kiểm tra tương ứng trước khi publish hoặc deploy.
