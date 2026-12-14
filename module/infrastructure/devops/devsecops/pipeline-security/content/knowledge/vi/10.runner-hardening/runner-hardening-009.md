# Dọn dữ liệu và thu hồi danh tính sau mỗi lần chạy

Runner CI/CD xử lý source code, dependency, artifact, token và dữ liệu tạm trong mỗi lần thực thi. Khi job kết thúc, những dữ liệu này có thể vẫn còn trên đĩa, trong cache, process nền, container, credential store hoặc session của dịch vụ bên ngoài. Nếu runner được tái sử dụng mà không dọn sạch, job sau có thể đọc được dữ liệu của job trước, dùng lại credential cũ hoặc nhận phải workspace đã bị thay đổi. Việc chỉ đánh dấu job là hoàn tất không chứng minh runner đã trở về trạng thái sạch.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, cần quản lý vòng đời runner theo từng lần chạy: xác định dữ liệu và danh tính được tạo hoặc sử dụng; dừng process và workload con; xóa dữ liệu tạm trong phạm vi được phép; thu hồi hoặc vô hiệu hóa credential/session có thể thu hồi; xác minh trạng thái sạch; và ghi audit evidence. Ưu tiên runner ephemeral được hủy sau job. Với runner lâu dài, cần quy trình reset hoặc tái tạo từ image chuẩn, có kiểm tra trước khi nhận job tiếp theo.

## 1. Vì sao cleanup sau job là một kiểm soát bảo mật?

Trong một lần chạy, runner có thể tiếp nhận:

- Source code, file cấu hình, test fixture và dữ liệu do pull request cung cấp.
- Dependency archive, package đã giải nén, binary và build cache.
- Secret được truyền qua environment, file tạm, credential helper hoặc secret volume.
- Token Git, OIDC token, credential sau token exchange và session cloud.
- Container image, layer, volume, socket và process nền.
- Artifact, log, crash dump, diagnostic bundle và file tạm.
- Thông tin kết nối, cấu hình proxy, certificate và metadata của runner.

Nếu runner tồn tại qua nhiều job, dữ liệu còn lại trở thành kênh truyền giữa các lần chạy. Một job không tin cậy có thể ghi script vào thư mục dùng chung, sửa cache hoặc để process nền chờ job sau. Job tiếp theo có thể chạy dưới principal khác nhưng vẫn kế thừa trạng thái hệ thống đã bị thay đổi.

Cleanup có ba mục tiêu:

1. **Bảo mật dữ liệu:** loại bỏ bản sao không còn cần của source, secret, credential, file tạm và dữ liệu nhạy cảm.
2. **Cô lập lần chạy:** ngăn process, workspace, cache, volume hoặc cấu hình của job trước ảnh hưởng job sau.
3. **Thu hồi quyền:** giảm khả năng token, session hoặc danh tính tự động tiếp tục được sử dụng sau khi công việc hoàn tất.

Cleanup không thay thế việc cô lập runner trong lúc job chạy. Nếu mã độc đã đọc secret hoặc gửi token ra ngoài, xóa file cục bộ không thu hồi được bản sao đó. Cần revoke credential ở hệ thống phát hành/nhận và điều tra hành động liên quan.

## 2. Ưu tiên runner ephemeral

Runner ephemeral được tạo cho một job hoặc một lần chạy, sau đó bị hủy. Mô hình này giảm phụ thuộc vào việc dọn từng file và giảm nguy cơ trạng thái tồn dư giữa các job.

Một vòng đời điển hình:

1. Provision runner từ image chuẩn đã được cập nhật và xác minh.
2. Gắn runner với đúng repository, project, runner group hoặc trust tier.
3. Nhận một job theo policy và tạo workspace riêng.
4. Thực thi job với quyền, network và credential tối thiểu.
5. Thu thập log/audit evidence cần giữ ở hệ thống bên ngoài.
6. Dừng job, process con và workload liên quan.
7. Hủy VM, microVM hoặc instance runner; loại bỏ volume và disk tạm theo chính sách.
8. Xác nhận runner không còn đăng ký hoặc nhận job mới.

Với runner ephemeral, không nên chỉ xóa workspace rồi giữ lại cùng hệ điều hành để tái sử dụng. Mục tiêu là hủy môi trường thực thi và trạng thái có thể đã bị job thay đổi. Nếu nền tảng runner tạo máy mới từ image sau mỗi job, xác minh cơ chế hủy instance, disk, volume và credential bootstrap.

Ephemeral không tự giải quyết mọi rủi ro. Secret vẫn có thể bị exfiltrate trong lúc job chạy; cache hoặc artifact vẫn có thể được chuyển sang job khác; token cloud sau exchange có thể còn hiệu lực; log bên ngoài có thể chứa dữ liệu nhạy cảm. Các luồng đó cần policy riêng.

## 3. Nếu phải dùng runner lâu dài, cần reset có kiểm chứng

Một số tổ chức dùng self-hosted runner lâu dài vì yêu cầu phần cứng, mạng nội bộ hoặc chi phí. Khi đó, cleanup phải trở thành một giai đoạn bắt buộc của vòng đời job và runner phải bị cách ly khỏi hàng đợi nếu cleanup thất bại.

Các điều kiện tối thiểu:

- Mỗi job có workspace riêng, không dùng thư mục build chung có quyền ghi chéo.
- Process tree và service do job tạo phải được dừng hoặc xác minh đã kết thúc.
- Container, pod, volume và network namespace của job phải được xóa theo policy.
- Credential tạm, Git credential helper, cloud CLI cache và agent socket phải được dọn hoặc thu hồi.
- Cache dùng chung phải được phân vùng theo repository và mức tin cậy; không để job không tin cậy ghi cache của release.
- Runner phải được kiểm tra integrity trước khi nhận job tiếp theo.
- Cleanup failure phải chuyển runner sang trạng thái offline/quarantine để điều tra hoặc tái tạo.

Với runner có quyền truy cập mạng nội bộ, không tái sử dụng ngay sau một job không tin cậy nếu không thể chứng minh trạng thái đã được reset. Có thể thay thế runner bằng image sạch thay vì cố dọn mọi thay đổi hệ điều hành.

## 4. Lập danh mục những gì cần dọn sau mỗi lần chạy

Cleanup hiệu quả bắt đầu từ danh mục dữ liệu và tài nguyên do job tạo hoặc sử dụng. Không xóa tùy tiện mọi thư mục trên runner; cần phân biệt dữ liệu tạm, cache có thể tái tạo, artifact cần lưu, log cần bảo toàn và dữ liệu thuộc hệ thống khác.

| Nhóm | Ví dụ | Xử lý sau job |
|---|---|---|
| Workspace | Source checkout, file build, test output | Xóa workspace riêng sau khi lưu artifact được phê duyệt |
| File tạm | Credential file, archive giải nén, socket file | Xóa theo đường dẫn đã xác định; bảo đảm quyền truy cập hạn chế |
| Process | Compiler, test server, process nền, shell con | Dừng process tree; xác minh không còn process của job |
| Container/workload | Container, pod, volume, network namespace | Xóa resource được tạo cho job; kiểm tra volume và image layer |
| Credential cục bộ | Git credential, cloud CLI cache, SSH agent, token file | Xóa bản sao cục bộ và revoke/expire ở nguồn khi cần |
| Cache | Package cache, build cache, tool cache | Giữ chỉ khi policy cho phép; phân vùng và kiểm tra nguồn |
| Artifact | Package, image, build output, SBOM, provenance | Upload đến kho có kiểm soát rồi áp dụng retention; không để trong workspace |
| Log/diagnostic | Console log, crash dump, trace | Giữ ở nơi tập trung theo retention; lọc secret và dữ liệu nhạy cảm |
| Runner state | User tạm, service, PATH, config, registry, mount | Reset hoặc tái tạo image; xác minh cấu hình chuẩn |
| Network state | Proxy setting, tunnel, firewall rule, route | Đóng kết nối/tunnel và khôi phục policy nền |

Mỗi nhóm cần owner và cách xác minh. Ví dụ, xóa file token trong workspace không tương đương revoke token; xóa container không nhất thiết xóa volume; xóa image tag không chắc đã xóa layer trong mọi cache; xóa log khỏi runner không xóa bản sao đã gửi đến hệ thống tập trung.

## 5. Dừng process và workload con

Một job có thể tạo process con, process nền, test server, daemon, container hoặc pod. Khi runner chỉ kết thúc shell chính, các tiến trình con có thể tiếp tục chạy và giữ file, socket hoặc credential.

Các kiểm soát:

- Chạy mỗi job trong process group, cgroup, container, pod hoặc VM riêng khi có thể.
- Khi job kết thúc, dừng toàn bộ process tree thuộc job theo cơ chế của runner.
- Đặt timeout và xử lý cancellation để cleanup vẫn chạy khi job bị hủy hoặc vượt thời gian.
- Xóa container, pod, volume và network namespace được tạo cho job.
- Kiểm tra process còn lại theo job ID hoặc cgroup thay vì chỉ tìm theo tên process.
- Không cho job quyền tạo service lâu dài hoặc đăng ký scheduled task trên runner.

Không nên chỉ dùng lệnh kill theo tên process chung vì có thể dừng nhầm dịch vụ của runner hoặc job khác. Cần dùng ranh giới tài nguyên theo job để xác định chính xác process cần kết thúc.

## 6. Dọn workspace và file tạm an toàn

Workspace thường chứa source, dependency, artifact trung gian và có thể cả credential file. Cần đặt workspace trong thư mục riêng cho từng run và chỉ dọn đúng thư mục đã được runner tạo.

Ví dụ PowerShell minh họa việc kiểm tra đường dẫn workspace trước khi xóa:

~~~powershell
$workspaceRoot = [System.IO.Path]::GetFullPath($env:RUNNER_TEMP)
$jobWorkspace = [System.IO.Path]::GetFullPath($env:JOB_WORKSPACE)

if (-not $jobWorkspace.StartsWith(
    $workspaceRoot + [System.IO.Path]::DirectorySeparatorChar,
    [System.StringComparison]::OrdinalIgnoreCase
)) {
    throw "Workspace path is outside the approved temporary root."
}

if (Test-Path -LiteralPath $jobWorkspace) {
    Remove-Item -LiteralPath $jobWorkspace -Recurse -Force
}
~~~

Đây là ví dụ nguyên tắc, cần điều chỉnh theo cách runner tạo workspace và xử lý trường hợp workspace chính là root. Không nhận đường dẫn tùy ý từ input của pull request làm đối số xóa. Trước khi xóa đệ quy, xác minh đường dẫn chuẩn hóa nằm dưới thư mục tạm được phép và thuộc run hiện tại.

Ví dụ shell trên Linux:

~~~bash
set -eu

temp_root="$(realpath -m "$RUNNER_TEMP")"
job_workspace="$(realpath -m "$JOB_WORKSPACE")"

case "$job_workspace" in
  "$temp_root"/*)
    rm -rf -- "$job_workspace"
    ;;
  *)
    printf '%s\n' "Workspace is outside the approved temporary root" >&2
    exit 1
    ;;
esac
~~~

Ví dụ này giả định JOB_WORKSPACE là thư mục con đã được runner tạo và không phải symlink do mã không tin cậy có thể thay đổi trong lúc cleanup. Trong môi trường nhạy cảm, nên dùng API cleanup của runner hoặc xóa workspace từ một process quản trị bên ngoài job sau khi đã dừng mọi process. Không dựa vào biến môi trường do job có thể sửa nếu runner không xác thực lại nguồn giá trị.

Xóa file không bảo đảm dữ liệu đã biến mất khỏi mọi bản sao vật lý trên SSD, snapshot hoặc volume cloud. Với dữ liệu có yêu cầu xóa an toàn, dùng ephemeral encrypted volume và hủy khóa hoặc hủy instance theo cơ chế của nền tảng; tuân thủ retention và data disposal policy của hạ tầng.

## 7. Thu hồi danh tính và credential sau job

Danh tính được dùng trong pipeline có nhiều dạng và vòng đời khác nhau. Cần phân biệt token tạm thời, credential sau federation, khóa tĩnh và session đã được xác thực.

| Loại danh tính/credential | Xử lý sau job | Lưu ý |
|---|---|---|
| OIDC ID token | Không lưu; để hết hạn theo TTL ngắn; chặn trust binding nếu cần ngăn lần cấp mới | JWT tự chứa thường không thể thu hồi riêng tức thời nếu dịch vụ không hỗ trợ denylist/introspection |
| Credential cloud sau token exchange | Revoke session/credential nếu provider hỗ trợ; giảm quyền hoặc chặn principal khi có sự cố | Thu hồi trust policy chỉ chặn exchange mới, credential đã cấp có thể còn hiệu lực |
| Git access token/PAT | Revoke nếu token được tạo riêng cho run; xóa bản sao cục bộ | Không dùng PAT dài hạn dùng chung cho runner |
| Service account key | Ưu tiên credential ngắn hạn; disable key tạm hoặc rotate khi có nguy cơ | Không xóa bản sao trước khi revoke tại hệ thống phát hành |
| SSH key/agent | Dừng agent, xóa socket/file tạm và revoke key tạm nếu có | Không chia sẻ agent socket giữa job |
| Certificate | Xóa private key tạm; revoke certificate nếu bị lộ; kiểm tra trust store/CRL/OCSP | Consumer có thể cache trạng thái hoặc giữ session |
| Session/API connection | Đóng session và connection pool thuộc job khi có thể | Credential mới không nhất thiết kết thúc session đã xác thực |

### 7.1. OIDC và credential ngắn hạn

OIDC token được cấp theo job giúp tránh khóa tĩnh tồn tại lâu. Tuy nhiên, token bearer vẫn có thể được dùng bởi tiến trình đọc được nó trong thời hạn hiệu lực. Không ghi token ra log, artifact hoặc cache. Sau job, loại bỏ mọi bản sao cục bộ và bảo đảm credential sau exchange có TTL phù hợp.

Nếu phát hiện token bị lạm dụng, thu hẹp hoặc vô hiệu hóa trust policy để chặn token mới, đồng thời revoke session/credential đã exchange ở dịch vụ đích nếu có cơ chế. Chỉ chờ OIDC token hết hạn có thể không đủ nếu cloud credential được cấp có TTL dài hơn.

### 7.2. Service account và khóa tĩnh

Không nên cấp một service account key dài hạn cho runner rồi chỉ xóa file sau mỗi job. Nếu key đã bị đọc hoặc sao chép, việc xóa file không ngăn bản sao tiếp tục hoạt động. Ưu tiên workload identity; nếu bắt buộc dùng key tĩnh, giới hạn secret scope, lấy từ secret manager theo job, có owner và lịch rotation, và revoke tại hệ thống phát hành khi job hoặc workload không còn được phép sử dụng.

Không thu hồi một credential dùng chung nếu các consumer hợp lệ khác vẫn phụ thuộc mà chưa có kế hoạch chuyển đổi. Trường hợp credential bị lộ, ưu tiên containment và rotate có điều phối; lưu lại phạm vi consumer để tránh gián đoạn ngoài dự kiến.

## 8. Cleanup phải chạy cả khi job thất bại hoặc bị hủy

Cleanup đặt ở cuối script thông thường có thể không chạy nếu process bị kill, runner mất kết nối hoặc job bị hủy đột ngột. Cần dùng cơ chế lifecycle của CI provider và runner:

- Bước cleanup/finally luôn được gọi khi job thất bại hoặc bước trước bị lỗi, trong giới hạn nền tảng hỗ trợ.
- Runner service có watchdog để dừng process và đánh dấu runner không sạch khi job bị ngắt.
- Infrastructure controller hủy VM/instance sau timeout ngay cả khi agent không phản hồi.
- Nếu cleanup không hoàn tất, runner chuyển sang offline/quarantine thay vì quay lại hàng đợi.
- Với credential bên ngoài, dùng TTL ngắn và revoke qua API độc lập với process cleanup.
- Ghi trạng thái cleanup và nguyên nhân thất bại vào audit system bên ngoài.

Ví dụ workflow có bước cleanup luôn chạy:

~~~yaml
steps:
  - name: Run build
    run: ./ci/build.sh

  - name: Cleanup job workspace
    if: always()
    run: ./ci/cleanup-job.sh
~~~

Ví dụ này chỉ bảo đảm step cleanup được yêu cầu chạy theo semantics của nền tảng; nó không bảo đảm cleanup thành công nếu runner đã chết hoặc bị xâm nhập. Cần kiểm tra exit code, log và trạng thái runner. Với runner ephemeral, hủy instance ở lớp điều phối là biện pháp cuối cùng đáng tin cậy hơn một script cleanup nằm trong workspace mà job vừa thực thi.

## 9. Phân biệt dữ liệu cần xóa với bằng chứng cần giữ

Không nên xóa mọi dữ liệu sau job. Một số bằng chứng cần được giữ để kiểm toán, tái lập build hoặc điều tra sự cố. Cần phân loại trước:

| Dữ liệu | Chính sách đề xuất |
|---|---|
| Secret, token, private key và file credential | Không lưu sau khi dùng; xóa bản sao tạm và revoke/expire theo policy |
| Source checkout và file build trung gian | Xóa khỏi runner sau khi artifact được chuyển đến kho phù hợp |
| Dependency cache | Giữ có kiểm soát theo trust tier, nguồn và retention; purge khi nghi nhiễm bẩn |
| Artifact phát hành | Lưu trong artifact/package registry theo retention và immutability policy |
| SBOM, provenance, attestation | Lưu cùng artifact hoặc hệ thống evidence để xác minh nguồn gốc |
| Build/test log | Lưu ở hệ thống tập trung, lọc secret và dữ liệu cá nhân; retention theo policy |
| Audit log identity/deploy | Lưu riêng, quyền sửa/xóa tách khỏi runner |
| Crash dump/diagnostic bundle | Chỉ giữ khi cần điều tra; kiểm tra và che dữ liệu nhạy cảm trước khi lưu |
| Runner image và configuration | Quản lý phiên bản, integrity và lịch sử thay đổi; không lưu trạng thái job trong image chuẩn |

Log tập trung cần được lọc secret trước khi lưu. Nếu job có thể ghi log tùy ý, không coi nội dung log là bằng chứng đã được xác minh; kết hợp metadata do CI provider, identity provider và dịch vụ đích ghi nhận. Audit trail nên lưu run ID, attempt, job ID, runner identity, workflow revision, source SHA, principal, resource, artifact digest và kết quả cleanup.

## 10. Cache, volume và image cần vòng đời riêng

Cleanup workspace không tự dọn mọi dữ liệu mà job đã tạo:

- **Package cache:** có thể chứa archive, metadata và binary; tách theo trust tier và xóa khi không chứng minh được nguồn.
- **Build cache:** có thể chứa object file, generated code hoặc script; không chia sẻ cache ghi bởi job không tin cậy với release job.
- **Container layer:** xóa container không nhất thiết xóa image layer, volume hoặc build cache.
- **Persistent volume:** cần detach và xóa theo policy; kiểm tra snapshot hoặc bản sao.
- **Docker/build daemon:** reset daemon hoặc hủy VM nếu job có thể thay đổi cấu hình.
- **Tool cache:** kiểm tra binary và version; không để job ghi vào tool path dùng chung.

Mỗi resource cần tag hoặc metadata liên kết với run ID để controller có thể tìm và thu hồi đúng tài nguyên. Không dùng tag do mã không tin cậy tự chọn làm căn cứ duy nhất; kết hợp owner identity, namespace và metadata do controller cấp.

## 11. Xác minh runner sạch trước lần chạy kế tiếp

Runner chỉ nên trở lại hàng đợi sau khi các điều kiện cleanup bắt buộc đã đạt. Với runner lâu dài, dùng health check độc lập với job vừa chạy.

Các kiểm tra gợi ý:

1. Không còn process, container, pod hoặc service do job tạo.
2. Workspace và file tạm của run đã được xử lý.
3. Không còn credential file, Git helper, SSH agent hoặc cloud CLI cache của job.
4. Không còn mount, tunnel, proxy hoặc firewall rule được tạo tạm.
5. Không có thay đổi ngoài dự kiến ở runner binary, service, PATH, user, scheduled task hoặc cấu hình hệ điều hành.
6. Cache và volume được phân vùng hoặc xóa theo trust tier.
7. Token/session đã hết hạn hoặc được revoke theo policy.
8. Cleanup log và trạng thái runner được ghi vào hệ thống điều phối.

Nếu một kiểm tra không đạt, runner phải bị cách ly. Không cho một job tiếp theo chạy để “xem có ổn không”, vì job đó có thể nhận trạng thái hoặc credential còn sót lại. Tái tạo từ image chuẩn nếu không thể xác định đầy đủ thay đổi.

## 12. Phát hiện cleanup không đầy đủ

Theo dõi các dấu hiệu:

- Runner nhận job mới nhưng còn workspace, process hoặc container của run trước.
- Credential cũ vẫn được sử dụng sau thời điểm job kết thúc.
- File secret, token, SSH socket hoặc cloud CLI cache còn trong thư mục tạm.
- Cache được ghi bởi job pull request được khôi phục trong job release.
- Runner có thay đổi cấu hình hoặc binary không nằm trong image chuẩn.
- Volume, snapshot hoặc container layer tồn tại quá retention.
- Job bị hủy nhưng trạng thái cleanup không có hoặc runner vẫn online.
- Audit log không thể liên kết cleanup với run ID và runner identity.

Đặt cảnh báo khi cleanup step thất bại, runner không xác nhận reset trong thời hạn, credential cũ tiếp tục có hoạt động hoặc tài nguyên tạm vượt quá TTL. Không ghi giá trị secret trong alert; chỉ dùng credential ID, principal, resource ID và run reference.

## 13. Ứng phó khi dữ liệu hoặc danh tính còn sót

Khi phát hiện runner có trạng thái tồn dư hoặc credential chưa được thu hồi:

1. Đưa runner offline/quarantine và ngăn nhận job mới.
2. Xác định run ID, job ID, runner identity, workspace, process, volume và credential liên quan.
3. Dừng process/container/session còn hoạt động; bảo toàn metadata cần điều tra.
4. Revoke hoặc rotate credential có thể đã bị đọc; xử lý cả credential sau token exchange.
5. Kiểm tra audit log của CI, identity provider, cloud, registry và môi trường triển khai.
6. Xác định cache/artifact nào có thể đã bị ghi hoặc đọc bởi job khác; quarantine và xác minh digest/provenance.
7. Tái tạo runner từ image chuẩn nếu integrity không thể chứng minh.
8. Chạy lại cleanup verification và chỉ đưa runner trở lại pool khi đạt policy.
9. Ghi nguyên nhân gốc, thời gian containment, credential đã revoke và biện pháp ngăn tái diễn.

Nếu secret có thể đã được đọc, giả định có khả năng bị sao chép ngay cả khi file đã bị xóa. Nếu runner có quyền truy cập production, rà soát các hành động trong toàn bộ phạm vi quyền của principal từ thời điểm job bắt đầu đến khi credential/session bị vô hiệu hóa.

## 14. Checklist dọn dữ liệu và thu hồi danh tính

- [ ] Mỗi job có workspace và process boundary riêng.
- [ ] Ưu tiên runner ephemeral; runner lâu dài có reset và integrity check độc lập.
- [ ] Process tree, container, pod, volume và tunnel của job được dừng/xóa.
- [ ] Workspace và file tạm được xóa theo đường dẫn đã xác minh, không nhận path xóa tùy ý.
- [ ] Secret và credential file không còn trong workspace, environment dump hoặc cache.
- [ ] OIDC token không được lưu; credential sau exchange và session được expire/revoke theo khả năng.
- [ ] PAT, service account key và certificate tạm được revoke/rotate khi không còn cần hoặc có nguy cơ.
- [ ] Cache, image layer và volume có owner/run metadata, trust tier và retention riêng.
- [ ] Artifact, SBOM, provenance và audit evidence cần giữ được chuyển đến kho tập trung.
- [ ] Cleanup chạy khi success, failure, cancellation và timeout trong giới hạn nền tảng.
- [ ] Cleanup failure khiến runner offline/quarantine, không nhận job kế tiếp.
- [ ] Có log xác minh runner sạch và liên kết được với run ID, job ID và principal.
- [ ] Quy trình revoke và tái tạo runner được diễn tập.

## Kết luận

Dọn dữ liệu và thu hồi danh tính sau mỗi lần chạy là một phần của ranh giới tin cậy của runner. Runner ephemeral giúp giảm trạng thái tồn dư; runner lâu dài cần reset và kiểm tra độc lập trước khi nhận job mới. Workspace, process, container, cache, volume, credential file và session phải có cách xử lý riêng. Token OIDC hoặc credential sau federation cần được đánh giá theo TTL và cơ chế revoke thực tế; xóa file cục bộ không thu hồi bản sao đã bị lấy. Khi cleanup failure khiến runner bị cách ly, audit evidence được giữ ở hệ thống tập trung và artifact được chuyển theo retention policy, nhóm vừa hạn chế lây nhiễm giữa các lần chạy vừa giữ được khả năng truy vết build và triển khai.
