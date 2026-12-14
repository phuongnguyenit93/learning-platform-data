# Vô hiệu hóa cache khi nghi bị sửa hoặc chứa thành phần có hại

Cache trong pipeline CI/CD giúp tái sử dụng dependency đã tải, object biên dịch, toolchain, container layer và dữ liệu trung gian. Vì cache được tạo ở một lần chạy rồi có thể được khôi phục ở lần chạy khác, dữ liệu bị sửa hoặc chứa thành phần độc hại có thể tiếp tục ảnh hưởng nhiều job sau đó. Khi có dấu hiệu cache bị xâm nhập, chỉ xóa file trong workspace hiện tại hoặc đổi tên cache key là chưa đủ: bản sao có thể còn ở backend, runner, builder, mirror, registry proxy hoặc cache cục bộ khác.

Vô hiệu hóa cache là quy trình ngăn dữ liệu đáng ngờ tiếp tục được đọc, ghi hoặc thực thi; bảo toàn bằng chứng cần thiết; loại bỏ các bản sao bị ảnh hưởng; và khôi phục cache từ nguồn đã xác minh. Quy trình phải bao gồm cả việc chặn người ghi hiện tại, xử lý job đang chạy, xác định phạm vi, purge đúng đối tượng và chứng minh rằng lần build tiếp theo không sử dụng dữ liệu cũ.

Bài học này tập trung vào phản ứng khi cache bị nghi sửa đổi hoặc chứa thành phần có hại. Mục tiêu là hành động đủ nhanh để ngăn lan truyền, đồng thời giữ được thông tin cần thiết để điều tra và khôi phục an toàn.

## 1. Khi nào cần vô hiệu hóa cache?

Không phải mọi cache miss, checksum mismatch hoặc build failure đều là dấu hiệu xâm nhập. Tuy nhiên, một số tín hiệu cần kích hoạt quy trình xử lý cache đáng ngờ:

- Integrity hash của package, binary hoặc archive không khớp lockfile hay metadata đã xác minh.
- Cache chứa file, script, symlink hoặc executable không thuộc tập đầu ra dự kiến.
- Cache key được tạo bởi run từ fork hoặc pull request không tin cậy nhưng lại được job release khôi phục.
- Một cache được ghi bởi principal, runner hoặc workflow không có quyền.
- Có dấu hiệu cache bị ghi đè, tạo trước để chiếm key hoặc thay đổi metadata ngoài quy trình.
- Scanner phát hiện mã độc hoặc thành phần bị cấm trong dữ liệu cache.
- Build từ cùng commit và toolchain tạo kết quả khác nhau mà không có thay đổi đầu vào hợp lệ.
- Cache có timestamp, owner, permission hoặc cấu trúc bất thường.
- Runner bị xâm nhập và có quyền ghi vào cache cục bộ hoặc backend.
- Nhà cung cấp cảnh báo một package, image hoặc cache artifact đã bị phát hành độc hại.
- Audit cho thấy cache được đọc từ namespace hoặc project ngoài phạm vi tin cậy.

Khi có một dấu hiệu nghiêm trọng, cần ngăn cache liên quan được sử dụng tiếp trong lúc xác minh. Không chờ kết luận pháp chứng hoàn chỉnh mới chặn một cache có thể đang đưa mã độc vào release. Với tín hiệu yếu, có thể cách ly phạm vi hẹp và thực hiện kiểm tra integrity trước khi purge toàn bộ.

## 2. Phân biệt cache lỗi, cache cũ và cache bị xâm nhập

Cách xử lý phụ thuộc loại vấn đề:

| Trạng thái | Dấu hiệu | Hành động phù hợp |
|---|---|---|
| Cache lỗi hoặc không tương thích | Build fail sau khi toolchain thay đổi; cấu trúc cache cũ | Loại bỏ key cũ hoặc tạo cache mới theo schema/version |
| Cache stale | Chứa dependency hoặc metadata không còn phù hợp | Hết hạn, refresh hoặc purge theo policy |
| Cache integrity mismatch | Hash hoặc chữ ký không khớp | Cách ly ngay, xác minh nguồn và điều tra |
| Cache bị ghi bởi nguồn không tin cậy | Creator run không đáp ứng trust policy | Chặn restore, thu hồi quyền ghi và purge bản bị ảnh hưởng |
| Cache chứa thành phần độc hại | Scanner hoặc nhà cung cấp xác nhận package/file nguy hiểm | Chặn version/digest, purge cache liên quan và đánh giá artifact đã tạo |
| Backend hoặc runner bị xâm nhập | Có dấu hiệu sửa nhiều key hoặc quyền quản trị bị lạm dụng | Đóng băng ghi, cô lập hệ thống, mở rộng phạm vi điều tra |

Cache stale không nhất thiết là cache bị xâm nhập. Ngược lại, cache có key mới hoặc timestamp gần đây vẫn có thể độc hại. Không dùng tuổi cache làm tiêu chí duy nhất để quyết định an toàn.

## 3. Nguyên tắc phản ứng: chặn sử dụng trước, purge có kiểm soát

Một quy trình xử lý cache đáng ngờ nên theo thứ tự:

1. **Ngăn sử dụng:** chặn restore/read đối với namespace, key, digest hoặc backend bị nghi ngờ.
2. **Ngăn ghi tiếp:** thu hồi hoặc tạm khóa quyền ghi của principal, runner hoặc workflow liên quan.
3. **Xác định phạm vi:** tìm cache key, creator run, consumer run, repository, branch, toolchain và artifact có liên quan.
4. **Bảo toàn bằng chứng:** lưu metadata, audit, hash và bản sao cách ly nếu cần điều tra.
5. **Purge:** xóa hoặc vô hiệu hóa tất cả bản sao trong phạm vi đã xác định.
6. **Làm sạch consumer:** xử lý cache local, workspace, builder daemon, runner và volume đã khôi phục dữ liệu.
7. **Khôi phục:** tải lại từ registry hoặc nguồn chính thức, xác minh integrity và tạo cache mới trong trust domain sạch.
8. **Xác minh:** chứng minh cache cũ không thể được restore và cache mới có nguồn gốc hợp lệ.
9. **Đánh giá artifact:** xác định bản dựng hoặc release nào có thể đã sử dụng dữ liệu đáng ngờ.
10. **Đóng sự cố:** ghi quyết định, owner, thời gian, bằng chứng và biện pháp phòng ngừa.

Nếu chỉ purge mà không khóa writer, một job đang chạy có thể tạo lại cache độc hại ngay sau khi xóa. Nếu chỉ đổi key mà cache cũ vẫn có thể được khôi phục qua fallback, dữ liệu cũ vẫn còn đường đi vào build. Hai hành động chặn read và write cần được phối hợp.

## 4. Xác định đối tượng và phạm vi cache bị ảnh hưởng

Trước khi purge, cần xác định dữ liệu nào có thể bị ảnh hưởng. Cache thường phân tán qua nhiều lớp:

| Lớp lưu trữ | Ví dụ | Câu hỏi phạm vi |
|---|---|---|
| CI provider cache | Cache key theo repository/branch/workflow | Run nào tạo, run nào đọc, branch scope nào truy cập? |
| Remote object storage | Bucket, prefix, cache service | Principal nào có read/write/delete? Có versioning hoặc replica không? |
| Package manager cache | npm, pip, Maven, Gradle, NuGet | Package/version nào bị thay đổi? Cache dùng chung giữa job nào? |
| Compiler/build cache | ccache, Bazel remote cache, build daemon | Object nào có thể tác động output? Toolchain và action key nào liên quan? |
| Container build cache | BuildKit, registry cache, image layer | Builder nào ghi, digest/layer nào bị ảnh hưởng? |
| Runner local cache | Thư mục cache trên VM hoặc host | Runner nào đã khôi phục? Dữ liệu còn trong disk/volume nào? |
| Workspace và temp | Checkout, generated files, temp directories | File nào được tạo từ cache và có bị upload không? |
| Mirror/proxy | Registry proxy, artifact mirror | Bản sao độc hại có được phân phối tiếp không? |

Phạm vi cần ghi nhận tối thiểu:

- Cache backend, bucket/project và namespace.
- Cache key, restore key hoặc digest.
- Loại dữ liệu và đường dẫn bên trong.
- Creator run ID, principal, actor, repository và commit SHA.
- Thời điểm tạo, cập nhật, khôi phục và xóa.
- Các job hoặc runner đã đọc cache.
- Artifact, image hoặc package được tạo sau khi đọc cache.
- Các bản sao hoặc replica có thể tồn tại.

Không giới hạn điều tra ở run đầu tiên phát hiện sự cố. Một cache độc hại có thể đã được restore bởi nhiều job trước đó, hoặc đã được copy vào cache mới với key khác.

## 5. Đóng băng quyền ghi và chặn restore

Khi nghi cache bị đầu độc, cần ngăn nguồn tạo thêm bản sao và consumer sử dụng lại dữ liệu.

Các hành động có thể thực hiện tùy backend:

- Tạm dừng job có khả năng ghi cache bị ảnh hưởng.
- Thu hồi token hoặc credential của principal ghi cache.
- Tắt save-cache step hoặc đặt policy deny cho namespace liên quan.
- Tạm thời chuyển backend sang read-only nếu phạm vi ảnh hưởng rộng và điều đó an toàn vận hành.
- Chặn restore key/prefix cụ thể tại CI provider.
- Chặn pull digest hoặc package version bị đánh dấu độc hại tại registry proxy.
- Tách runner hoặc builder nghi bị xâm nhập khỏi pool.
- Dừng các job release đang có khả năng restore dữ liệu đáng ngờ.
- Đặt deny rule tạm thời cho component hoặc digest đã xác định.

Không tắt toàn bộ cache hệ thống nếu chỉ một namespace bị ảnh hưởng và việc tắt rộng sẽ gây gián đoạn lớn không cần thiết. Ngược lại, nếu chưa thể xác định phạm vi hoặc backend có thể bị sửa ở cấp toàn cục, cần áp dụng biện pháp cô lập rộng hơn cho đến khi có bằng chứng.

Ghi lại thời điểm chặn read/write và principal bị ảnh hưởng. Việc này giúp xác định job nào đã chạy trước và sau khi containment có hiệu lực.

## 6. Bảo toàn bằng chứng trước khi xóa

Purge có thể làm mất dữ liệu cần thiết để xác định nguyên nhân và phạm vi. Khi có dấu hiệu xâm nhập, hãy lưu metadata và bản sao cách ly theo quy trình ứng phó sự cố.

Bằng chứng nên gồm:

- Cache key, namespace, backend ID và object version.
- Hash/digest của object đáng ngờ.
- Metadata file, permission, owner và timestamp.
- Creator run, consumer run, workflow revision và commit SHA.
- Audit read/write/delete và thay đổi ACL.
- Runner identity, image version và host ID.
- Kết quả scanner, integrity check và log liên quan.
- Artifact digest được tạo từ job đã khôi phục cache.
- Thời điểm phát hiện, thời điểm chặn và người thực hiện.

Nếu cần giữ nội dung cache để phân tích, sao chép vào vùng quarantine chỉ dành cho điều tra, không được mount vào runner hoặc pipeline. Gắn hash cho bản sao và hạn chế quyền truy cập. Không mở hoặc thực thi file đáng ngờ trên máy làm việc thông thường.

Không đưa secret, token hoặc private key tìm thấy trong cache vào ticket hay báo cáo. Ghi secret ID, fingerprint hoặc vị trí; nếu credential có thể bị lộ, xử lý theo quy trình revoke/rotate riêng.

## 7. Purge cache ở backend từ xa

Cache backend có thể hỗ trợ xóa theo key, prefix, namespace, bucket hoặc project. Chọn phạm vi xóa theo bằng chứng và bảo đảm lệnh xóa không tác động sang cache khác.

Trước khi purge:

1. Xác minh đúng account/project/bucket và môi trường.
2. Liệt kê key hoặc object version thuộc phạm vi.
3. Kiểm tra restore fallback và alias có thể trỏ tới dữ liệu đó.
4. Xác định replica, versioning, retention lock hoặc lifecycle policy.
5. Đảm bảo writer đã bị chặn hoặc credential đã bị thu hồi.
6. Lưu metadata cần thiết cho audit và điều tra.
7. Có người phê duyệt khi thao tác xóa ảnh hưởng phạm vi lớn.

Sau purge:

- Kiểm tra key không còn được trả về qua API restore/list phù hợp.
- Kiểm tra object version hoặc replica theo cơ chế của backend.
- Kiểm tra CDN/proxy/cache trung gian nếu có.
- Xác minh job thử nghiệm không thể khôi phục cache đã bị vô hiệu hóa.
- Ghi nhận số object/key đã xóa và các đối tượng còn lại do retention hoặc lock.

Một số backend có soft delete, versioning hoặc replication delay. Xóa object hiện hành không nhất thiết xóa mọi version. Cần hiểu semantics của nhà cung cấp và ghi rõ nếu bản sao cũ vẫn được giữ vì yêu cầu pháp lý hoặc điều tra; các bản sao đó phải không thể được pipeline khôi phục.

## 8. Vô hiệu hóa cache tại CI provider

CI provider có thể quản lý cache theo repository, branch, scope hoặc key. Quy tắc xóa và khả năng truy cập khác nhau giữa các nền tảng.

Cần kiểm tra:

- Có API hoặc giao diện xóa cache theo key không.
- Cache có thể được khôi phục từ branch mặc định hoặc base branch không.
- Restore prefix có thể khớp key cũ không.
- Cache có giới hạn quota và eviction tự động không.
- Xóa cache có tác động đến mọi branch hoặc chỉ branch hiện tại không.
- Cache đang được job chạy sử dụng có bị ảnh hưởng hay chỉ các lần restore sau.
- Có audit event cho thao tác purge không.

Đừng giả định xóa cache trên giao diện đồng nghĩa mọi runner đang chạy đã bỏ dữ liệu đã restore. Job hiện tại có thể đã giải nén cache vào workspace hoặc memory. Cần hủy hoặc làm sạch consumer run nếu dữ liệu có thể đã được sử dụng.

Với cache key không thể xóa riêng hoặc backend có semantics không rõ, có thể tạm tắt restore/save cho workflow liên quan, chuyển sang namespace mới và kiểm thử việc không còn fallback về cache cũ. Namespace mới chỉ có ý nghĩa khi job không thể đọc lại namespace bị nghi ngờ.

## 9. Làm sạch runner, builder và cache cục bộ

Purge remote cache không loại bỏ các bản sao đã được tải về runner. Cần xác định runner nào đã restore dữ liệu và xử lý các vị trí cục bộ.

Danh sách cần kiểm tra:

- Workspace checkout và generated files.
- Package manager cache directories.
- Compiler cache và build daemon state.
- Docker/BuildKit local cache và image layers.
- Tool download cache.
- Temporary directories và file staging.
- Container, pod, volume và mount được job tạo.
- Shared home directory hoặc profile của runner.
- Cache proxy cục bộ và daemon dùng chung.

Biện pháp:

- Dừng job có khả năng đang sử dụng dữ liệu đáng ngờ.
- Cô lập runner khỏi pool và network cần thiết cho publish/deploy.
- Hủy runner ephemeral hoặc tái tạo VM/container từ image sạch.
- Với runner persistent, purge đúng thư mục và kiểm tra daemon/cache global.
- Không tái sử dụng volume nếu không thể xác minh đã làm sạch.
- Thu hồi credential và session có thể đã được runner sử dụng.
- Cập nhật runner image hoặc builder nếu có dấu hiệu bị xâm nhập.

Với runner bị nghi kiểm soát ở mức host, chỉ xóa cache directory là không đủ. Cần tái tạo host từ image chuẩn đã xác minh, thay credential có thể đã tiếp xúc và điều tra persistence hoặc thay đổi hệ thống.

## 10. Xử lý package cache và dependency cache

Package manager có thể giữ archive, metadata, source và file đã giải nén. Nếu một package bị phát hiện độc hại, cần xác định version và integrity cụ thể, không chỉ xóa cache chung một cách mù quáng.

Quy trình:

1. Xác định ecosystem, package name, namespace, version và registry.
2. Kiểm tra lockfile và dependency graph của các repository liên quan.
3. Xác định cache key, thư mục và backend chứa package.
4. Chặn version/digest độc hại tại registry proxy hoặc policy.
5. Purge archive, metadata và extracted copy bị ảnh hưởng.
6. Xác minh package manager không còn restore bản bị chặn.
7. Cài lại từ registry được phê duyệt với integrity verification.
8. Chạy scanner và test phù hợp.
9. Cập nhật lockfile hoặc override có review nếu cần.
10. Xác định artifact nào đã được build với package đó.

Không chỉ xóa file package trong cache nếu package manager vẫn có thể lấy lại version độc hại từ upstream. Cần phối hợp với registry policy, proxy quarantine hoặc denylist. Nếu upstream đã bị xâm nhập, dùng mirror sạch hoặc nguồn đã xác minh độc lập trước khi mở lại.

## 11. Xử lý compiler cache và build cache

Compiler cache, remote execution cache hoặc build system cache có thể chứa object file và kết quả của action build. Dữ liệu bị đầu độc có thể làm thay đổi artifact mà không cần chạy lại đầy đủ bước compile.

Khi nghi ngờ:

- Xác định action key, toolchain version, build flags và dependency inputs.
- Xác định cache entry được restore trong các build liên quan.
- Chặn read/write của namespace hoặc worker bị ảnh hưởng.
- Purge entry hoặc namespace theo phạm vi đã xác định.
- Kiểm tra remote execution worker, daemon và CAS/object store.
- Rebuild từ source và toolchain đã xác minh, không restore cache cũ.
- So sánh digest output và provenance với build sạch.
- Chỉ tái bật cache sau khi quyền ghi và integrity được kiểm chứng.

Nếu compiler hoặc builder bị xâm nhập, cache có thể không phải nguồn gốc duy nhất. Cần xem xét runner image, compiler binary, plugin, build script và signing identity. Rebuild trên cùng host bị nghi xâm nhập không tạo ra bằng chứng đáng tin cậy.

## 12. Xử lý container layer cache và image cache

Container builder có thể lưu layer ở runner local, remote cache backend hoặc registry. Một layer độc hại có thể được tái sử dụng trong nhiều image build.

Các bước:

- Xác định builder, registry, cache reference và digest layer/image.
- Kiểm tra Dockerfile, build definition, base image và build args liên quan.
- Chặn import/export cache từ builder hoặc namespace đáng ngờ.
- Purge cache reference và layer theo cơ chế registry/builder.
- Xác định image đã publish có chứa layer bị ảnh hưởng.
- Quét image và kiểm tra provenance.
- Rebuild từ base image và builder đã xác minh.
- Publish image mới theo digest mới; không ghi đè tag để che lịch sử.
- Thu hồi hoặc đánh dấu image cũ không được triển khai.

Xóa tag image không nhất thiết xóa blob layer; registry có thể giữ blob do manifest khác tham chiếu hoặc retention policy. Cần dùng công cụ registry để xác định manifest, digest và reference graph. Không xóa blob dùng chung khi chưa đánh giá ảnh hưởng đến image hợp lệ khác.

## 13. Vô hiệu hóa cache key, prefix và fallback

Một cache có thể tiếp tục được khôi phục dù key chính đã bị xóa nếu workflow dùng restore prefix hoặc fallback key rộng. Vì vậy, cần rà soát logic restore trong tất cả workflow consumer.

Các bước:

- Tìm mọi nơi tham chiếu key, prefix, cache action và backend namespace.
- Xác định thứ tự restore key và fallback.
- Xóa hoặc vô hiệu hóa prefix cũ trong cấu hình.
- Tăng cache schema/version sau khi xác định nguyên nhân, nếu phù hợp.
- Đảm bảo key mới gắn với trust domain, toolchain và dependency state.
- Không cho job release fallback về key của PR/fork hoặc branch không tin cậy.
- Kiểm tra job có thể restore cache từ default/base branch theo quy tắc nền tảng hay không.
- Xác minh các workflow cũ hoặc reusable workflow không tiếp tục gọi restore key cũ.

Tăng version trong key có thể khiến job bỏ qua cache cũ, nhưng không phải purge. Dữ liệu cũ vẫn tồn tại và có thể được một workflow khác khôi phục. Cần vừa thay logic restore vừa vô hiệu hóa hoặc xóa dữ liệu theo policy.

## 14. Đánh giá artifact và release đã sử dụng cache đáng ngờ

Nếu một job đã khôi phục cache bị nghi ngờ, mọi artifact được tạo từ job đó cần được đánh giá. Phạm vi phụ thuộc thời điểm cache bị ảnh hưởng và lịch sử restore.

Cần lập danh sách:

- Run ID và commit SHA đã restore cache.
- Artifact digest, package version hoặc image digest tạo ra.
- Release/tag đã publish.
- Môi trường đã deploy.
- Người hoặc hệ thống phê duyệt.
- Các lần promote artifact sang staging/production.
- Provenance, SBOM và log security gate.

Hành động có thể gồm:

- Đánh dấu artifact bị nghi ngờ và chặn promote/deploy.
- Dừng rollout nếu có thể làm an toàn.
- Thu hồi hoặc thay thế package/image theo quy trình release.
- Rebuild từ commit và builder đã xác minh.
- Ký lại artifact mới với signing identity hợp lệ sau khi gate đạt.
- Cập nhật deployment để dùng digest mới.
- Giữ audit của artifact cũ để điều tra; không xóa bằng chứng cần thiết.

Không chỉ kiểm tra artifact mới nhất. Một cache có thể đã bị sử dụng trong nhiều run trước khi phát hiện. Cần truy ngược từ cache key đến mọi consumer run và artifact liên quan.

## 15. Khôi phục cache sạch từ nguồn đáng tin cậy

Sau khi containment và purge hoàn tất, không nên lập tức khôi phục cache bằng cách copy dữ liệu từ runner cũ. Cache mới cần được tạo từ nguồn và builder đã xác minh.

Quy trình khôi phục:

1. Xác minh runner image, builder, toolchain và package manager.
2. Xác minh registry, mirror hoặc upstream được phép.
3. Dùng lockfile/manifest đã review và integrity metadata.
4. Tắt restore cache cũ trong lần build khôi phục đầu tiên.
5. Build hoặc tải lại dữ liệu từ nguồn chính thức.
6. Chạy scanner, test và kiểm tra output.
7. Tạo cache mới trong namespace sạch và đúng trust domain.
8. Ghi creator run, commit SHA, toolchain, lockfile hash và digest.
9. Kiểm tra cache mới bằng một job độc lập.
10. Chỉ mở lại restore cho nhóm consumer được phép sau khi gate đạt.

Nếu cần giữ hiệu năng, có thể khôi phục từng loại cache theo thứ tự rủi ro thấp đến cao. Ví dụ, package download cache có integrity verification có thể được tái tạo trước; compiler cache hoặc build output cache cần mức xác minh cao hơn vì có thể ảnh hưởng trực tiếp binary.

## 16. Xác minh cache cũ không còn được sử dụng

Purge được xem là hoàn tất khi có bằng chứng rằng pipeline không thể tiếp tục khôi phục hoặc sử dụng dữ liệu bị vô hiệu hóa.

Kiểm tra:

- API/backend không còn trả cache key hoặc object bị purge.
- Restore key và fallback không tìm thấy dữ liệu cũ.
- Runner local và builder cache đã được làm sạch hoặc host được tái tạo.
- Registry proxy không còn phân phối package/digest bị chặn.
- Job thử nghiệm không thể đọc namespace đã thu hồi.
- Principal cũ không thể ghi lại cache bị vô hiệu hóa.
- Cache mới có creator run và trust context được xác minh.
- Artifact build sạch có digest và provenance mới.
- Audit thể hiện thời điểm chặn, purge, rebuild và mở lại.

Không xác minh bằng cách chỉ nhìn thấy cache miss một lần. Có thể còn alias, replica, fallback hoặc consumer khác. Thử nghiệm cần bao gồm các workflow và runner có khả năng truy cập trước đây.

## 17. Kiểm soát mở lại quyền ghi và đọc cache

Không nên mở lại toàn bộ quyền ngay sau khi purge. Việc khôi phục quyền phải theo từng trust domain và được kiểm chứng.

Một trình tự an toàn:

1. Bắt đầu với cache read/write bị tắt hoặc giới hạn tối đa.
2. Xác nhận backend và runner sạch.
3. Cho phép một trusted build tạo cache mới trong namespace riêng.
4. Xác minh creator principal, key, nội dung và integrity.
5. Cho phép một job trusted khác restore và kiểm tra kết quả.
6. Mở rộng dần đến các consumer cùng trust domain.
7. Chỉ sau đó đánh giá nhu cầu cache cho job contributor; giữ namespace riêng.
8. Kiểm tra lại quyền write của PR/fork không thể chạm cache trusted.
9. Theo dõi audit và metric sau khi mở lại.
10. Giữ khả năng rollback policy nếu phát hiện dấu hiệu bất thường.

Không khôi phục quyền quản trị backend cho workflow thường ngày. Các quyền purge, sửa ACL và mở lại namespace cần principal vận hành riêng, audit độc lập và phê duyệt theo mức tác động.

## 18. Ví dụ: cache package bị phát hiện chứa phiên bản độc hại

Một scanner phát hiện archive của một package trong cache runner có hash khác integrity metadata trong lockfile. Package được dùng bởi nhiều workflow, trong đó có một job build release.

**Containment**

- Chặn package version/digest liên quan tại registry proxy.
- Tắt restore cache namespace chứa archive đáng ngờ.
- Thu hồi quyền ghi của runner/principal nếu có dấu hiệu bị lạm dụng.
- Dừng các job release đang dùng cache đó.
- Cô lập runner đã restore package để điều tra.

**Scope và evidence**

- Xác định key, creator run, consumer run và commit SHA.
- Tìm package trong cache remote, cache local, workspace và builder.
- Lập danh sách artifact/image được tạo sau các lần restore.
- Lưu hash, metadata, audit và scanner result trong vùng quarantine.

**Purge và rebuild**

- Purge archive và extracted package trong các cache bị ảnh hưởng.
- Xác minh registry/mirror có bản package sạch hoặc chọn version an toàn.
- Cập nhật lockfile theo review.
- Rebuild không restore cache cũ trên runner đã xác minh sạch.
- Tạo SBOM/provenance mới và kiểm tra artifact digest.

**Xác minh và khôi phục**

- Thử restore cache cũ phải thất bại.
- Thử credential cũ phải bị từ chối nếu đã thu hồi.
- Kiểm tra job release dùng cache mới trong namespace trusted.
- Đánh giá artifact cũ và các môi trường đã triển khai.
- Chỉ mở lại cache sau khi policy và audit đạt yêu cầu.

Ví dụ này nhấn mạnh rằng purge một file archive không đủ nếu package vẫn còn trong registry proxy, cache local hoặc image layer.

## 19. Phân công trách nhiệm trong sự cố cache

Sự cố cache có thể đi qua nhiều hệ thống và nhóm. Cần xác định rõ ai thực hiện từng hành động:

| Vai trò | Trách nhiệm |
|---|---|
| Incident lead | Xác định mức độ, phạm vi, quyết định containment và điều phối |
| CI/platform owner | Chặn workflow, cache restore/save, runner và backend |
| Repository owner | Xác định commit, workflow và các run sử dụng cache |
| Build/release owner | Đánh giá artifact, dừng promote và rebuild |
| Security team | Phân tích mẫu đáng ngờ, xác định IOC và đánh giá tác động |
| Registry/storage owner | Purge object, package, image và replica |
| Cloud/identity owner | Thu hồi credential hoặc session bị ảnh hưởng |
| Auditor/compliance | Bảo toàn bằng chứng và xác nhận hồ sơ xử lý |

Với sự cố nhỏ trong một namespace, một nhóm có thể đảm nhiệm nhiều vai trò. Với sự cố có thể ảnh hưởng production hoặc nhiều repository, cần phân tách người phê duyệt thao tác phá hủy dữ liệu khỏi người thực hiện và có ghi nhận rõ.

## 20. Những sai lầm thường gặp

- **Chỉ đổi cache key:** cache cũ vẫn có thể được khôi phục qua workflow hoặc fallback khác.
- **Purge nhưng không chặn writer:** cache độc hại được tạo lại ngay sau khi xóa.
- **Chỉ xóa remote cache:** runner, builder hoặc workspace vẫn giữ bản sao đã restore.
- **Chỉ xóa tag:** blob layer hoặc object version vẫn tồn tại và có thể được tham chiếu.
- **Không giữ bằng chứng:** mất creator run, key và metadata cần cho điều tra.
- **Rebuild trên runner bị nghi xâm nhập:** output mới không đáng tin vì builder có thể đã bị kiểm soát.
- **Mở lại quyền đồng loạt:** writer chưa được xác minh có thể tái tạo dữ liệu độc hại.
- **Không truy vết artifact:** release đã sử dụng cache đáng ngờ vẫn tiếp tục được triển khai.
- **Tin cache miss là đủ:** alias, replica hoặc restore prefix khác vẫn có thể trả dữ liệu.
- **Xóa mọi cache không phân biệt:** gây gián đoạn và mất dữ liệu hợp lệ không liên quan.
- **Không thu hồi credential:** attacker vẫn có thể ghi cache hoặc truy cập backend bằng token cũ.

## 21. Tiêu chí hoàn thành một vòng vô hiệu hóa cache

Một sự cố cache có thể xem là được xử lý khi:

1. Cache đáng ngờ và lý do nghi ngờ được định danh rõ.
2. Quyền read/restore và write của phạm vi ảnh hưởng đã bị chặn.
3. Creator run, consumer run, key, namespace và artifact liên quan đã được truy vết.
4. Bằng chứng cần thiết được lưu trong vùng quarantine có kiểm soát.
5. Cache remote, local, builder, runner, mirror và replica đã được xử lý theo phạm vi.
6. Restore key, prefix và fallback không còn đường truy cập cache cũ.
7. Principal hoặc credential bị lạm dụng đã được thu hồi hoặc giới hạn.
8. Artifact có khả năng bị ảnh hưởng đã được đánh giá và có quyết định rõ.
9. Cache mới được tạo từ nguồn, toolchain và runner đã xác minh.
10. Integrity, signature/provenance và security gate đạt trước khi mở lại.
11. Kiểm thử chứng minh cache cũ không thể restore và writer ngoài phạm vi bị từ chối.
12. Audit ghi nhận containment, purge, rebuild, approval và thời điểm mở lại.

Nếu chưa thể chứng minh mọi bản sao đã biến mất, hãy giữ namespace bị cách ly và mô tả phần còn tồn tại cùng biện pháp ngăn sử dụng. Không đánh dấu sự cố hoàn tất chỉ vì thao tác delete đã trả về thành công.

## 22. Khung và tài liệu tham chiếu

Các tài liệu sau hỗ trợ xử lý cache và thành phần bị nghi xâm nhập:

- **NIST SP 800-61, Computer Security Incident Handling Guide:** quy trình chuẩn bị, phát hiện, containment, eradication và recovery.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** bảo vệ build và xử lý rủi ro chuỗi cung ứng.
- **OWASP CI/CD Security Cheat Sheet:** rủi ro pipeline, cache, runner và artifact.
- **GitHub Actions documentation – Dependency caching:** quản lý cache key, restore key, scope và xóa cache.
- **GitLab CI/CD caching documentation:** cache policy, key và phạm vi theo runner/job.
- **Docker Build documentation – Cache backends:** import/export cache và quản lý cache builder.
- **SLSA:** provenance và bằng chứng quy trình build.
- **NIST SP 800-161 Rev. 1:** quản lý rủi ro an ninh mạng chuỗi cung ứng.

Cơ chế purge, versioning, replication và quyền restore khác nhau giữa CI provider, registry, object storage và builder. Hãy kiểm tra tài liệu phiên bản đang dùng và thử nghiệm trên namespace an toàn. Mục tiêu là ngăn cache đáng ngờ tiếp tục được sử dụng, khôi phục từ nguồn đã xác minh và chứng minh bằng audit rằng luồng công bố đã trở lại trạng thái tin cậy.
