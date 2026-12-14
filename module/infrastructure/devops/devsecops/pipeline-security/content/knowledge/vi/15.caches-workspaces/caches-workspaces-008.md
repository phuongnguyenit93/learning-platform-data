# Dọn workspace và tránh thực thi tệp còn sót từ công việc trước

Trong module `DEVSECOPS_PIPELINE_SECURITY`, workspace là nơi runner checkout source, giải nén dependency, chạy script, tạo output và lưu file tạm. Trên runner dùng lại giữa nhiều job, file từ lần chạy trước có thể còn tồn tại sau khi workflow kết thúc. Nếu job tiếp theo vô tình sử dụng file đó, pipeline có thể chạy mã cũ, đọc credential tồn dư, dùng cache bị đầu độc hoặc phát hành artifact không được tạo từ revision hiện tại.

Dọn workspace vì vậy là một kiểm soát bảo mật của chuỗi cung ứng phần mềm. Cần bảo đảm mỗi job bắt đầu từ trạng thái đã biết, chỉ đọc dữ liệu được phép, không thực thi tệp không thuộc revision hiện tại và kết thúc bằng việc xóa trạng thái tạm theo phạm vi an toàn. Không nên dựa vào một lệnh xóa cuối job như biện pháp duy nhất: job có thể bị hủy đột ngột, process nền có thể còn chạy, cleanup script có thể bị sửa hoặc runner có thể mất điện. Runner tạm thời và vùng làm việc riêng cho từng job giúp giảm đáng kể rủi ro tồn dư.

## 1. Vì sao file còn sót lại là rủi ro bảo mật?

Workspace không chỉ chứa source code. Trong quá trình build, các công cụ có thể tạo executable, script sinh tự động, file cấu hình, cache, credential helper, metadata và output. Một job tiếp theo có thể vô tình tin cậy hoặc thực thi chúng nếu đường dẫn và trạng thái không được kiểm soát.

Các tình huống thường gặp:

- Một script `build.sh` cũ còn trong workspace và được gọi bằng đường dẫn tương đối thay vì script của commit hiện tại.
- Một file thực thi được thêm vào `PATH` bởi job trước, khiến lệnh `tool` gọi nhầm binary cũ.
- Thư mục `.git`, Git hook, submodule hoặc file cấu hình còn sót làm thay đổi cách checkout hoặc lấy mã.
- `.npmrc`, `pip.conf`, `.pypirc`, `.docker/config.json`, kubeconfig hoặc file cloud credential còn tồn tại và được job mới sử dụng.
- File output của pull request trước được lấy nhầm làm đầu vào của release job.
- Cache hoặc `node_modules` được tạo từ dependency chưa tin cậy được dùng lại trong build phát hành.
- Một tiến trình nền từ job trước tiếp tục ghi file hoặc lắng nghe cổng mạng sau khi agent báo job đã kết thúc.
- Một job bị hủy giữa chừng để lại file tạm, lock file, socket, container, volume hoặc dữ liệu giải nén.
- Workspace được chia sẻ giữa repository/branch khác nhau, khiến dữ liệu hoặc mã của một dự án ảnh hưởng dự án khác.

Một file còn sót có thể gây hại ngay cả khi nó không chứa secret. Ví dụ, executable cũ có thể thay đổi kết quả build; file cấu hình registry có thể chuyển hướng dependency; script test cũ có thể làm sai kết quả security gate. Nếu file có credential hoặc token, tác động có thể mở rộng sang registry, cloud hoặc môi trường triển khai.

## 2. Phân biệt workspace, thư mục tạm, cache và artifact

Các loại dữ liệu này có vòng đời và mức độ tin cậy khác nhau. Không nên gộp tất cả vào một thư mục rồi dùng chung quy tắc lưu trữ.

| Loại dữ liệu | Mục đích | Quy tắc bảo mật |
|---|---|---|
| Workspace của job | Checkout source và chạy build/test | Tạo riêng theo job; không tái sử dụng giữa trust level khác nhau; dọn sau khi hoàn tất |
| Thư mục tạm | File trung gian, socket, log tạm, dữ liệu test | Dùng vùng riêng; không chứa credential lâu dài; giới hạn quyền và thời gian sống |
| Cache dependency | Tăng tốc tải package hoặc build | Có key và namespace rõ; không chứa secret; kiểm soát nguồn ghi và nguồn đọc |
| Cache build output | Tái sử dụng kết quả biên dịch hoặc công cụ | Ràng buộc với source/toolchain; xác minh integrity; không dùng trực tiếp làm artifact phát hành nếu chưa kiểm tra |
| Artifact | Đầu ra được lưu để kiểm thử, publish hoặc deploy | Định danh bằng digest; gắn provenance; lưu ở kho riêng và kiểm tra trước khi tiêu thụ |
| Runner image | Trạng thái nền của máy thực thi | Bất biến theo version/digest; cập nhật và quét độc lập với workspace |

Workspace là trạng thái có thể thay đổi trong lúc job chạy. Cache là dữ liệu tái sử dụng có thể đến từ một lần chạy khác. Artifact là đầu ra cần truy xuất và kiểm chứng. Runner image là môi trường nền. Mỗi loại cần ranh giới riêng để việc dọn workspace không vô tình xóa artifact cần giữ, và việc giữ cache không biến cache thành nguồn thực thi không được xác minh.

## 3. Tạo workspace sạch cho từng job

Ưu tiên tạo một workspace mới cho mỗi job hoặc mỗi lần chạy. Workspace nên có đường dẫn duy nhất, quyền truy cập riêng và được gắn với run ID/job ID. Không dùng một thư mục cố định cho nhiều job đồng thời nếu nền tảng không cung cấp cơ chế khóa và cô lập đầy đủ.

Một workspace an toàn nên đáp ứng:

- Được tạo từ thư mục gốc do runner quản lý, không lấy đường dẫn tùy ý từ input pull request.
- Chỉ chứa source và dữ liệu đầu vào đã xác định cho job hiện tại.
- Có owner/ACL phù hợp với user chạy job.
- Không chứa file từ job khác hoặc repository khác.
- Không có credential dài hạn trong thư mục gốc hoặc thư mục cha.
- Không cho process job khác ghi vào workspace.
- Được dọn sau job, kể cả khi job thất bại hoặc bị hủy.
- Có metadata để liên kết workspace với runner, run ID và revision.

Với runner tạm thời, có thể tạo VM/container/instance mới cho job rồi hủy toàn bộ disk sau khi kết thúc. Đây là cách mạnh để tránh trạng thái tồn dư. Với runner lâu dài, tạo thư mục con riêng cho từng job và thực hiện cleanup bằng thành phần điều phối tin cậy của runner.

Không để job tự chọn workspace bằng chuỗi tùy ý từ branch name, comment hoặc dispatch input. Nếu đường dẫn có `..`, ký tự đặc biệt, UNC path hoặc symlink, script cleanup có thể xóa nhầm vùng khác. Hãy dùng ID do hệ thống CI cấp, chuẩn hóa đường dẫn và kiểm tra nó nằm dưới đúng workspace root trước khi tạo hoặc xóa.

## 4. Làm sạch trước checkout và trước khi thực thi

Cleanup cuối job có thể thất bại hoặc không chạy khi agent bị dừng. Vì vậy, job tiếp theo cần có bước kiểm tra và chuẩn hóa workspace trước khi chạy mã.

Các biện pháp:

1. Tạo workspace mới hoặc xác nhận thư mục job trước đó đã được xóa.
2. Xóa file untracked, ignored và output cũ trong phạm vi workspace chuyên dụng.
3. Checkout đúng repository và commit SHA đã xác định.
4. Xác minh trạng thái Git và revision hiện tại trước khi chạy script.
5. Không thực thi file chỉ vì nó đã tồn tại trong workspace.
6. Dùng đường dẫn tuyệt đối đến script/công cụ đã được xác định.
7. Xác minh digest hoặc chữ ký của binary/tool được tải ngoài repository.
8. Tạo thư mục output mới, rỗng và tách khỏi source/workspace.

Một số CI checkout action có tùy chọn làm sạch repository trước khi fetch, chẳng hạn reset tracked file và xóa untracked file trong thư mục checkout. Hành vi chính xác phụ thuộc nền tảng và phiên bản action. Cần đọc tài liệu của nền tảng và xác minh phạm vi cleanup thực tế. Làm sạch repository không nhất thiết xóa runner temp, cache dùng chung, credential helper, process nền, container hoặc file nằm ngoài checkout directory.

Với Git, có thể kiểm tra trạng thái sau checkout:

```bash
set -euo pipefail

git rev-parse --show-toplevel
git status --short --ignored
git rev-parse HEAD
git diff --exit-code
git diff --cached --exit-code
```

Các lệnh này chỉ hỗ trợ kiểm tra trạng thái repository; chúng không chứng minh toàn bộ runner sạch. `git status --ignored` có thể liệt kê file ignored nhưng không tự xóa chúng. Nếu cần dọn untracked/ignored, chỉ thực hiện trong workspace dành riêng cho job và hiểu rõ phạm vi của lệnh cleanup. Không chạy lệnh xóa repository-wide trên thư mục dùng chung hoặc thư mục chứa dữ liệu cần giữ.

## 5. Tránh thực thi tệp còn sót từ lần chạy trước

Rủi ro lớn nhất của file tồn dư là nó được thực thi như thể thuộc mã hiện tại. Cần kiểm soát cách shell và công cụ tìm chương trình, script hoặc cấu hình.

### Kiểm soát PATH và đường dẫn lệnh

- Không thêm `.` hoặc workspace chưa xác minh vào đầu `PATH`.
- Không dùng lệnh ngắn như `build`, `deploy` hoặc `scanner` nếu có thể bị một file cùng tên trong workspace che khuất.
- Dùng đường dẫn tuyệt đối đến binary đã được cài trong runner image hoặc tool cache đã xác minh.
- Kiểm tra vị trí thực thi bằng `command -v`, `Get-Command` hoặc công cụ tương đương khi cần.
- Chỉ thêm thư mục vào `PATH` từ nguồn tin cậy và trong phạm vi job hiện tại.
- Không kế thừa PATH đã được sửa bởi job trước trên runner dùng lại.

Ví dụ kiểm tra lệnh trên Linux:

```bash
set -euo pipefail

command -v git
command -v node
command -v npm
printf '%s\n' "$PATH"

# Gọi script theo đường dẫn đã xác định trong checkout hiện tại.
./ci/build.sh
```

Không đưa toàn bộ environment vào log nếu có thể chứa token hoặc secret. Ví dụ trên chỉ minh họa việc kiểm tra công cụ và PATH; khi ghi log, nên lọc các thư mục và loại bỏ thông tin nhạy cảm.

### Không tin file cấu hình tồn dư

Các file như `.env`, `.npmrc`, `.pypirc`, `.netrc`, `.git-credentials`, `NuGet.Config`, `settings.xml`, `.docker/config.json`, kubeconfig và cloud CLI profile có thể làm thay đổi cách công cụ xác thực hoặc chọn nguồn. Job mới cần nhận cấu hình được khai báo rõ cho chính job đó, không tự động dùng file từ workspace hoặc home directory cũ.

Không sao chép toàn bộ thư mục home của runner vào workspace. Dùng home/profile riêng cho job nếu nền tảng hỗ trợ; nếu không, quản lý quyền và dọn các file cấu hình tạm. Không in nội dung các file này để debug.

### Kiểm soát Git hook, submodule và script bootstrap

Không thực thi Git hook hoặc script từ thư mục còn sót mà không xác minh nguồn. Kiểm tra submodule URL và commit, script bootstrap, file task runner và công cụ được gọi gián tiếp. Với repository không tin cậy, không dùng cấu hình Git toàn cục từ runner có thể tự động gọi credential helper hoặc hook không mong muốn.

## 6. Dọn workspace an toàn trên Linux và macOS

Cleanup cần giới hạn trong một thư mục gốc chuyên dụng. Trước khi xóa, kiểm tra biến đường dẫn không rỗng, chuẩn hóa đường dẫn và xác nhận mục tiêu là thư mục con thuộc runner temp. Không dùng `rm -rf "$VARIABLE"` khi chưa kiểm tra biến; nếu biến rỗng hoặc sai, lệnh có thể xóa nhầm dữ liệu.

Ví dụ minh họa:

```bash
set -euo pipefail

: "${RUNNER_TEMP:?RUNNER_TEMP must be set}"
BASE_DIR="$(realpath -e -- "$RUNNER_TEMP")"
JOB_DIR="$(mktemp -d "$BASE_DIR/job-workspace.XXXXXX")"

cleanup_job_dir() {
  local target
  target="$(realpath -e -- "$JOB_DIR")"
  case "$target/" in
    "$BASE_DIR/"*) rm -rf -- "$target" ;;
    *) printf '%s\n' "Refusing to remove path outside runner temp" >&2; return 1 ;;
  esac
}

trap cleanup_job_dir EXIT

mkdir -p "$JOB_DIR/source" "$JOB_DIR/output"
```

Ví dụ yêu cầu `RUNNER_TEMP` tồn tại và do runner quản lý; thư mục gốc không được cho job khác ghi. `realpath` và kiểm tra prefix giúp phát hiện đường dẫn ngoài dự kiến, nhưng không giải quyết mọi race condition nếu process không tin cậy có thể thay đổi thư mục cha hoặc symlink đồng thời. Với mã thù địch, dùng runner/VM tạm thời và để thành phần điều phối bên ngoài job hủy workspace sau khi process tree đã dừng. Không coi trap `EXIT` là bảo đảm cleanup luôn chạy khi máy mất điện hoặc process bị kill cưỡng bức.

Không dùng `rm -rf` trên đường dẫn do pull request, branch hoặc người dùng cung cấp. Không xóa thư mục cha chứa nhiều workspace đang chạy. Mỗi job phải có thư mục riêng và cleanup chỉ được phép tác động đến đúng thư mục đó.

## 7. Dọn workspace an toàn trên Windows

Trên Windows, workspace có thể chứa file đang bị process giữ, junction, symbolic link, reparse point hoặc đường dẫn có ký tự đặc biệt. Cleanup cần dùng đường dẫn tuyệt đối và `-LiteralPath` để tránh wildcard được diễn giải ngoài ý muốn.

Ví dụ PowerShell minh họa:

```powershell
$base = [System.IO.Path]::GetFullPath($env:RUNNER_TEMP)
$target = [System.IO.Path]::GetFullPath($env:JOB_WORKSPACE)
$prefix = $base.TrimEnd('\') + '\'

if ([string]::IsNullOrWhiteSpace($env:RUNNER_TEMP) -or
    [string]::IsNullOrWhiteSpace($env:JOB_WORKSPACE)) {
    throw 'Runner temp and job workspace must be set.'
}

if (-not $target.StartsWith($prefix, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw 'Refusing to remove a path outside runner temp.'
}

if (Test-Path -LiteralPath $target) {
    Remove-Item -LiteralPath $target -Recurse -Force
}
```

Đây là ví dụ cơ bản; cần xác minh `RUNNER_TEMP` và `JOB_WORKSPACE` được tạo bởi runner, parent directory không thể bị job khác thay đổi và target không phải workspace root. Trên Windows, cần kiểm tra junction/reparse point và ACL theo cấu hình thực tế; so sánh chuỗi đường dẫn đơn thuần không đủ để xử lý mọi trường hợp link hoặc race. Với runner chạy mã không tin cậy, ưu tiên xóa VM/instance hoặc dùng cơ chế cleanup do agent quản lý.

Không dùng `Remove-Item $path\*` với path không được kiểm tra. `-LiteralPath` giúp tránh wildcard expansion nhưng không thay thế kiểm tra quyền, phạm vi và reparse point. Nếu file bị khóa, xác định process còn chạy và dừng đúng process tree trước khi xóa; không chuyển sang xóa cưỡng bức thư mục rộng hơn.

## 8. Dừng process và tài nguyên còn chạy sau job

Xóa file không đủ nếu process vẫn đang hoạt động. Process nền có thể tiếp tục sửa workspace, giữ credential trong memory, lắng nghe cổng mạng hoặc tạo file sau khi cleanup đã chạy.

Runner cần quản lý vòng đời process theo job:

- Gắn process tree với job/container/VM để có thể dừng toàn bộ khi job kết thúc.
- Dùng cgroup, process group, Windows Job Object hoặc cơ chế tương đương.
- Dừng process con khi timeout/cancel; không chỉ kill shell cha.
- Thu hồi credential tạm và đóng session/network tunnel sau job.
- Xóa container, volume, network namespace và socket được tạo trong job.
- Kiểm tra port/process còn tồn tại trước khi tái sử dụng runner lâu dài.
- Không để service test hoặc database tạm chạy sang job tiếp theo.

Không dùng `pkill` hoặc lệnh dừng process theo tên chung trên runner chia sẻ nếu có thể ảnh hưởng job khác. Gắn tài nguyên với job ID hoặc cgroup/job object để cleanup đúng phạm vi. Nếu không thể xác định process thuộc job nào, cách ly runner khỏi pool cho đến khi xử lý xong.

## 9. Runner tạm thời và runner lâu dài

Runner tạm thời (ephemeral runner) được tạo cho một job hoặc một nhóm nhỏ job cùng mức tin cậy rồi hủy. Runner lâu dài (persistent runner) được tái sử dụng qua nhiều lần chạy và cần quản lý trạng thái tồn dư nghiêm ngặt hơn.

| Tiêu chí | Runner tạm thời | Runner lâu dài |
|---|---|---|
| Trạng thái đầu vào | Image mới, được tạo theo job | Có thể mang trạng thái từ job trước |
| Cleanup | Hủy instance/disk sau job | Cần dừng process, xóa workspace/cache và kiểm tra drift |
| Rủi ro tồn dư | Thấp hơn nếu disk/volume cũng bị hủy | Cao hơn nếu cleanup không đầy đủ |
| Chi phí | Có thể cao hơn do provisioning | Thấp hơn khi job thường xuyên và hạ tầng ổn định |
| Phù hợp | PR/fork, job có quyền cao, workload khác tenant | Job tin cậy cùng mức, toolchain ổn định, có quản lý chặt |
| Kiểm soát chính | Image identity, instance identity, hủy sạch | Workspace per-job, process cleanup, rotation và kiểm tra định kỳ |

Ưu tiên runner tạm thời cho mã từ fork, dependency chưa tin cậy, job có thể chạy script bên ngoài và job dùng quyền phát hành/triển khai. Nếu dùng runner lâu dài, không dùng cùng một host cho PR không tin cậy và release job có secret. Tách runner pool, tài khoản hệ điều hành, cache, network và credential theo trust level.

Hủy VM nhưng giữ disk snapshot hoặc volume dùng lại có thể vẫn để lại dữ liệu. Hãy xác định vòng đời của disk, cache volume, snapshot và log. Với dữ liệu nhạy cảm, dùng cơ chế xóa/crypto-erase theo chính sách lưu trữ và bảo đảm snapshot không vô tình được gắn vào job khác.

## 10. Cache không phải workspace sạch

Cache được thiết kế để tái sử dụng dữ liệu, vì vậy nó có thể mang nội dung từ một lần chạy trước. Không nên khôi phục cache rồi thực thi file trong đó mà không xác minh nguồn và phạm vi.

Các nguyên tắc:

- Tách cache theo repository, hệ điều hành, kiến trúc, toolchain, lockfile và trust level.
- Không cho job từ fork ghi cache mà job release tin cậy đọc.
- Không để cache chứa token, file auth, SSH key, kubeconfig, cloud credential hoặc signing material.
- Xác minh checksum/integrity của package sau khi khôi phục cache nếu package manager hỗ trợ.
- Không cache executable được sinh từ mã không tin cậy rồi thực thi trong job đặc quyền.
- Đặt cache key có version/prefix rõ; không dùng fallback key rộng khiến job nhận cache từ trust domain khác.
- Vô hiệu hóa cache khi thay đổi registry policy, toolchain hoặc khi nghi ngờ cache bị đầu độc.
- Có TTL, giới hạn dung lượng và audit quyền đọc/ghi cache.

Cache hit chỉ cho biết hệ thống tìm thấy dữ liệu theo key; nó không chứng minh dữ liệu đó được tạo từ source đáng tin. Nếu cache chứa output build, cần liên kết với commit, toolchain và digest; nếu không thể xác minh, build lại từ nguồn đã kiểm soát.

## 11. Kiểm soát output và artifact khỏi workspace

Output nên được tạo trong thư mục riêng, rỗng và được xác định rõ. Trước khi upload, kiểm tra danh sách file, loại file, kích thước, symlink và nguồn tạo. Không upload toàn bộ workspace nếu nó có thể chứa `.git`, file cấu hình, secret tạm, cache hoặc dữ liệu không liên quan.

Các biện pháp:

1. Tạo `OUTPUT_DIR` riêng cho job.
2. Chỉ copy các file cần phát hành vào output sau khi build hoàn tất.
3. Từ chối symlink trỏ ra ngoài output root nếu không được policy cho phép.
4. Quét secret và metadata nhạy cảm trước khi upload.
5. Tạo digest cho artifact và liên kết với source revision, workflow và runner image.
6. Upload artifact bằng job identity chỉ có quyền ghi vào vị trí cần thiết.
7. Xác minh digest tại kho đích sau upload.
8. Không dùng output của job không tin cậy làm script hoặc executable cho job có quyền cao.

Một thư mục output sạch không đồng nghĩa artifact đáng tin. Artifact vẫn cần provenance, scan, chữ ký hoặc security gate phù hợp. Workspace cleanup chỉ bảo đảm trạng thái thực thi có kiểm soát; nó không chứng minh mã nguồn hoặc dependency không độc hại.

## 12. Kiểm soát quyền truy cập và credential tồn dư

Workspace có thể chứa credential tạm được package manager, Git hoặc cloud CLI lưu để dùng lại. Một số công cụ ghi credential vào home directory, file config, credential helper hoặc cache ngoài checkout.

Các vị trí cần chú ý:

- `.git/config`, credential helper store và file askpass.
- `.npmrc`, `.pypirc`, `pip.conf`, `.netrc`, `settings.xml`, `NuGet.Config`.
- `.docker/config.json`, kubeconfig và cloud CLI profile.
- SSH agent socket, private key tạm và known_hosts.
- File token trong runner temp, environment file hoặc tool cache.
- Terraform state/plan, crash dump, test report và debug log.
- Process environment và command line của tiến trình con.

Không lưu credential dài hạn trên runner. Dùng token ngắn hạn, scope hẹp và cấp đúng job. Sau khi sử dụng, thu hồi hoặc để credential hết hạn theo policy; xóa file tạm và đóng agent/session. Masking log không xóa file credential khỏi disk và không ngăn process khác đọc nó.

Nếu runner dùng chung user home, hãy tạo home riêng theo job hoặc dùng container/VM riêng. Không dựa vào việc xóa một file trong workspace nếu credential helper đã lưu bản sao ở thư mục home hoặc system keychain.

## 13. Cleanup khi job thành công, thất bại hoặc bị hủy

Cleanup cần chạy trong mọi kết quả của job, nhưng vẫn phải có cơ chế phục hồi bên ngoài vì cleanup trong job có thể không được thực thi.

| Trạng thái job | Rủi ro | Hành động cần có |
|---|---|---|
| Thành công | File output và credential tạm còn lại | Lưu artifact được phép; xóa workspace, secret file, process và volume tạm |
| Test/build thất bại | Log, core dump, file tạm và process còn chạy | Lưu log đã lọc; dừng process tree; xóa dữ liệu nhạy cảm |
| Job bị cancel/timeout | Shell có thể bị dừng trước cleanup | Agent/control plane dừng process tree và chạy post-job cleanup |
| Runner mất kết nối | Không biết process và workspace còn hoạt động không | Đánh dấu runner offline/quarantine; không gán job mới cho đến khi xác minh |
| Máy bị reboot/crash | Disk có thể giữ dữ liệu từ lần chạy trước | Khi khởi động lại, sweep workspace tạm và kiểm tra trạng thái trước khi nhận job |
| Phát hiện compromise | Workspace/cache có thể chứa payload hoặc credential đã lộ | Cách ly runner, thu hồi credential, giữ bằng chứng cần thiết và tái tạo máy sạch |

Không xóa log/bằng chứng cần cho điều tra sự cố theo cách làm mất dấu vết. Tách dữ liệu vận hành cần giữ khỏi workspace có thể xóa. Log nên được chuyển đến kho tập trung với quyền và retention phù hợp; workspace chỉ giữ bản tạm cần thiết cho job.

## 14. Ví dụ pipeline tạo workspace mới và cleanup có kiểm soát

Ví dụ GitHub Actions minh họa workspace riêng trong runner temp, checkout source và tạo output tách biệt. SHA của action là placeholder cần thay bằng commit SHA đầy đủ đã được review.

```yaml
name: clean-workspace-build

on:
  push:
    branches: [main]

permissions: {}

jobs:
  build:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - name: Checkout current revision
        uses: actions/checkout@<APPROVED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false
          clean: true

      - name: Create isolated output directory
        shell: bash
        run: |
          set -euo pipefail
          mkdir -p "$RUNNER_TEMP/job-output"
          test -z "$(find "$RUNNER_TEMP/job-output" -mindepth 1 -print -quit)"

      - name: Build from current checkout
        shell: bash
        run: |
          set -euo pipefail
          ./ci/build.sh --output "$RUNNER_TEMP/job-output"

      - name: Inspect output before upload
        shell: bash
        run: ./ci/verify-output-tree.sh "$RUNNER_TEMP/job-output"

      - name: Upload approved output
        uses: actions/upload-artifact@<APPROVED_FULL_COMMIT_SHA>
        with:
          name: build-output
          path: ${{ runner.temp }}/job-output/
          if-no-files-found: error
          retention-days: 3
```

Ví dụ này minh họa tách output khỏi checkout; nó không chứng minh runner temp được tự động xóa trên mọi nền tảng hoặc mọi trạng thái kết thúc. Cần xác minh post-job cleanup của runner và có sweep/quarantine ở lớp quản trị runner. `clean: true` của checkout chỉ áp dụng cho workspace checkout theo hành vi của action; nó không dọn mọi thư mục temp, cache, process hoặc credential trên máy. Thay placeholder SHA bằng commit đã duyệt và kiểm tra output script không đưa file ngoài allowlist vào artifact.

Với runner tự quản lý, nên tạo một job workspace từ runner control plane trước khi khởi chạy workflow, gắn workspace với run ID, rồi dọn từ agent sau khi process tree dừng. Không để script cleanup do pull request sửa quyết định đường dẫn nào được xóa.

## 15. Kiểm tra workspace trước khi cho runner nhận job mới

Runner lâu dài cần một bước kiểm tra trạng thái giữa các job. Kiểm tra này nên chạy bằng thành phần agent/quản trị được bảo vệ, không phải script tùy ý trong repository của job trước.

Các kiểm tra nên bao gồm:

- Không còn process, container, volume, network namespace hoặc port tạm thuộc job trước.
- Không còn workspace cũ hoặc file chưa được giải thích trong runner temp.
- Không có credential file, token cache hoặc SSH agent session không được quản lý.
- PATH, environment, Git config và package manager config khớp baseline.
- Runner agent, toolchain và image version không bị thay đổi ngoài quy trình.
- Cache có namespace và quyền đúng; không có cache từ trust level khác được khôi phục.
- Không có file thực thi lạ trong thư mục được tìm kiếm tự động.
- Runner không bị đánh dấu offline, compromised hoặc có cleanup failure chưa xử lý.

Nếu bất kỳ kiểm tra nào thất bại, đưa runner vào trạng thái không nhận job mới. Có thể xóa workspace tạm và tái kiểm tra; nếu không xác định được nguồn gốc file/process, tái tạo runner từ image sạch sẽ an toàn hơn.

## 16. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng chung workspace cố định cho nhiều job | File cũ hoặc job đồng thời có thể can thiệp nhau | Workspace riêng theo job/run ID |
| Chỉ cleanup cuối job | Cancel/crash có thể bỏ qua cleanup | Cleanup trước và sau job, cộng với runner sweep |
| Tin `git clean` là dọn toàn runner | Temp, home, cache, process và credential vẫn còn | Xác định phạm vi từng lớp dữ liệu và dọn riêng |
| Thêm workspace vào đầu PATH | File cũ có thể che lệnh hệ thống | Dùng binary path đã xác minh và PATH sạch |
| Dùng file cấu hình từ home cũ | Registry hoặc credential bị ghi đè ngoài dự kiến | Home/config riêng theo job, kiểm tra cấu hình hiệu lực |
| Chạy script bằng tên tương đối | Có thể gọi nhầm script còn sót | Gọi đường dẫn tuyệt đối trong checkout hiện tại |
| Cache dùng chung giữa PR và release | Job không tin cậy có thể đầu độc dữ liệu build | Phân vùng cache theo trust level và xác minh integrity |
| Chỉ xóa workspace nhưng để process chạy | Process nền tiếp tục ghi file hoặc giữ credential | Dừng process tree và tài nguyên theo job ID |
| Dùng path cleanup lấy từ input | Path traversal hoặc xóa nhầm dữ liệu | Tạo path từ runner ID, chuẩn hóa và kiểm tra root |
| Hủy VM nhưng giữ disk/snapshot | Dữ liệu và credential tồn dư vẫn có thể được gắn lại | Quản lý vòng đời volume, snapshot và cache |
| Upload toàn bộ workspace | Secret, `.git`, cache hoặc file tạm bị phát hành | Output allowlist riêng và quét trước upload |

## 17. Checklist dọn workspace và ngăn file tồn dư

- [ ] Workspace được tạo riêng theo job/run ID dưới runner-owned root.
- [ ] Job không dùng workspace ghi được của repository hoặc trust level khác.
- [ ] Checkout xác định đúng repository và commit SHA; trạng thái Git được kiểm tra trước khi chạy.
- [ ] Cleanup trước job hiểu rõ phạm vi; không xóa thư mục dùng chung hoặc dữ liệu cần giữ.
- [ ] PATH và tool config được chuẩn hóa; không ưu tiên thư mục workspace chưa xác minh.
- [ ] Script được gọi từ checkout hiện tại hoặc binary đã xác minh bằng đường dẫn rõ ràng.
- [ ] Home/config/credential helper không mang credential hoặc registry config từ job trước.
- [ ] Cache được tách theo repository, toolchain, lockfile và trust level; không chứa secret.
- [ ] Process tree, container, volume, socket và tunnel được dừng sau job.
- [ ] Cleanup dùng đường dẫn chuẩn hóa, kiểm tra root và tránh input tùy ý.
- [ ] Runner tạm thời được hủy cả instance lẫn disk/snapshot theo chính sách.
- [ ] Runner lâu dài được sweep và xác minh baseline trước khi nhận job tiếp theo.
- [ ] Output được tạo trong thư mục riêng, kiểm tra file/symlink và chỉ upload nội dung allowlist.
- [ ] Artifact được gắn digest/provenance; cache không được coi là artifact đáng tin.
- [ ] Cancel, timeout, crash và runner offline có quy trình cleanup/quarantine riêng.
- [ ] Audit liên kết runner ID, run ID, workspace lifecycle, commit SHA và artifact digest.

Workspace sạch không chỉ là thư mục checkout không có file cũ. Đó là trạng thái thực thi được tạo có kiểm soát, có quyền truy cập riêng, không kế thừa credential hoặc process ngoài dự kiến và được dọn đúng vòng đời. Khi workspace, cache, artifact và runner image được quản lý tách biệt, pipeline giảm nguy cơ thực thi mã còn sót, đầu độc kết quả build hoặc để lộ secret giữa các lần chạy.
