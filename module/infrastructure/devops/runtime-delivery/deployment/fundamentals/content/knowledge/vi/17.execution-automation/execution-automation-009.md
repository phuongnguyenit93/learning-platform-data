# Ngăn script che lỗi, bỏ qua kết quả hoặc chọn ngầm sai môi trường

Một pipeline triển khai có thể hiển thị màu xanh dù một bước quan trọng đã thất bại. Script có thể chạy tiếp sau lệnh lỗi, pipeline chỉ giữ exit code của lệnh cuối, một hàm bỏ qua kết quả trả về, hoặc công cụ triển khai dùng context mặc định trỏ đến sai cluster. Những lỗi này nguy hiểm vì hệ thống báo thành công trong khi trạng thái thực tế không đúng với release dự kiến.

Trong **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, tự động hóa thực thi cần bảo đảm mỗi bước có đầu vào rõ ràng, kết quả được kiểm tra, lỗi được truyền về pipeline và môi trường đích được xác nhận trước khi thay đổi. Script triển khai là một phần của đường kiểm soát production; nó cần được thiết kế, kiểm thử và quan sát như mã ứng dụng.

Bài này tập trung vào những nguyên nhân khiến script che lỗi, bỏ qua kết quả hoặc chọn ngầm sai môi trường, cùng các mẫu thực thi giúp pipeline dừng đúng lúc và cung cấp bằng chứng có thể kiểm tra.

## 1. Hợp đồng thực thi của một script triển khai

Một script đáng tin cậy cần có hợp đồng rõ ràng trước khi chạy:

- **Inputs:** môi trường, artifact digest, config revision, namespace, region và tham số vận hành.
- **Preconditions:** quyền truy cập, trạng thái hệ thống, phiên bản công cụ và điều kiện an toàn.
- **Actions:** những thay đổi script được phép thực hiện.
- **Outputs:** trạng thái, release ID, artifact/config đã áp dụng và bằng chứng xác minh.
- **Exit status:** mã thoát thể hiện thành công hoặc loại lỗi.
- **Side effects:** tài nguyên, dữ liệu hoặc traffic có thể bị thay đổi.
- **Timeout/retry:** giới hạn thời gian và chính sách thử lại.
- **Audit:** ai/chương trình nào chạy, lúc nào, với tham số nào và kết quả ra sao.

Không nên coi việc script chạy đến dòng cuối là bằng chứng thành công. Một script chỉ thành công khi mọi bước bắt buộc đã đạt điều kiện, trạng thái đích được xác minh và kết quả được trả về đúng cho hệ thống gọi.

### Mỗi bước phải có kết quả xác định

Một bước có thể trả về:

- Thành công: điều kiện đã đạt và có bằng chứng.
- Thất bại: hành động không hoàn tất hoặc trạng thái không đúng.
- Bị bỏ qua có chủ đích: điều kiện không áp dụng và lý do được ghi nhận.
- Cần can thiệp: thiếu quyền, approval hoặc một điều kiện bên ngoài.

Không được biến lỗi thành “skipped” chỉ để pipeline tiếp tục. Nếu một bước tùy chọn không áp dụng, script cần thể hiện rõ điều đó; nếu bước bắt buộc thất bại, phải trả mã lỗi khác 0.

## 2. Exit code là tín hiệu điều khiển quan trọng

Phần lớn shell và công cụ dòng lệnh dùng exit code để thông báo kết quả:

- Mã 0 thường biểu thị thành công.
- Mã khác 0 biểu thị thất bại hoặc một trạng thái đặc biệt do công cụ định nghĩa.

Ý nghĩa cụ thể phụ thuộc chương trình. Ví dụ, một công cụ tìm kiếm có thể trả mã 1 khi không tìm thấy kết quả; điều đó có thể là điều kiện bình thường trong một bước kiểm tra, nhưng lại là lỗi nếu bước đó yêu cầu phải tìm thấy một resource.

### Đừng bỏ qua exit code

Một số mẫu dễ che lỗi:

~~~bash
deploy-command
echo "deploy finished"
~~~

Nếu shell không được cấu hình dừng khi có lỗi, lệnh echo vẫn chạy. Nếu script kết thúc bằng echo, exit code cuối có thể là 0 và pipeline báo thành công dù deploy-command thất bại.

Một lỗi tương tự xuất hiện khi ghi đè trạng thái trước khi kiểm tra:

~~~bash
deploy-command
status=$?
echo "starting verification"
verify-command
exit 0
~~~

Ở đây, kết quả deploy bị bỏ qua và script chủ động trả 0. Mỗi bước bắt buộc cần được kiểm tra ngay sau khi chạy.

### Truyền exit code về caller

Một script con phải trả kết quả thật cho script cha. Nếu script cha gọi script con nhưng không kiểm tra trạng thái, pipeline vẫn có thể tiếp tục. Các hàm wrapper cũng cần trả nguyên mã lỗi thay vì luôn trả thành công.

~~~bash
run_required() {
  local step_name="$1"
  shift

  printf 'START step=%s\n' "$step_name"

  if "$@"; then
    printf 'PASS step=%s\n' "$step_name"
    return 0
  else
    local rc=$?
    printf 'FAIL step=%s exit_code=%s\n' "$step_name" "$rc" >&2
    return "$rc"
  fi
}
~~~

Hàm này nhận tên bước và command cùng các argument riêng biệt. Nếu command thất bại, hàm ghi nhận exit code và trả lại mã đó cho caller.

## 3. Kiểm soát lỗi trong Bash

Bash cung cấp một số tùy chọn hữu ích, nhưng không nên xem một dòng cấu hình là cơ chế bảo đảm tuyệt đối.

### Strict mode có ích nhưng cần hiểu giới hạn

Một mẫu thường gặp:

~~~bash
set -Eeuo pipefail
~~~

- **-e:** yêu cầu shell thoát khi một lệnh thất bại trong nhiều ngữ cảnh thông thường.
- **-u:** coi việc dùng biến chưa được gán là lỗi.
- **-o pipefail:** pipeline trả lỗi nếu có lệnh trong pipeline thất bại, thay vì chỉ xét lệnh cuối.
- **-E:** giúp ERR trap được kế thừa trong một số ngữ cảnh hàm và subshell.

Tuy vậy, -e có ngoại lệ theo ngữ cảnh như điều kiện if, vòng lặp, danh sách &&/|| và một số command substitution. Hàm được gọi trong ngữ cảnh kiểm tra điều kiện cũng có thể có hành vi khác mong đợi. Vì vậy:

- Dùng kiểm tra tường minh cho các bước quan trọng.
- Không dựa vào set -e để thay thế xử lý lỗi.
- Kiểm thử cả nhánh thành công và thất bại.
- Không dùng trap chỉ để in thông báo rồi tiếp tục.
- Giữ exit code gốc khi xử lý lỗi.

### Pipeline có thể che lỗi

Mặc định, shell có thể lấy exit code của lệnh cuối trong pipeline. Ví dụ:

~~~bash
deploy-command 2>&1 | tee deploy.log
~~~

Nếu deploy-command thất bại nhưng tee ghi log thành công, pipeline có thể trả 0. Bật pipefail:

~~~bash
set -o pipefail
deploy-command 2>&1 | tee deploy.log
~~~

Khi đó, lỗi trong pipeline được phản ánh ra ngoài. Vẫn cần đọc exit code và log để xác định lệnh nào thất bại.

### Lấy trạng thái từng lệnh trong pipeline

Bash có mảng PIPESTATUS chứa exit code của các thành phần pipeline. Phải đọc ngay sau pipeline vì một command khác có thể ghi đè mảng:

~~~bash
set +e
deploy-command 2>&1 | tee deploy.log
pipeline_status=("${PIPESTATUS[@]}")
set -e

deploy_rc="${pipeline_status[0]}"
tee_rc="${pipeline_status[1]}"

if (( deploy_rc != 0 )); then
  printf 'deploy failed: %s\n' "$deploy_rc" >&2
  exit "$deploy_rc"
fi

if (( tee_rc != 0 )); then
  printf 'log capture failed: %s\n' "$tee_rc" >&2
  exit "$tee_rc"
fi
~~~

Ví dụ này phân biệt lỗi triển khai với lỗi ghi log. Trong script thực tế, cần bảo đảm cách bật/tắt errexit phù hợp với phần còn lại của luồng và không chạy lệnh nào chen giữa pipeline với việc chụp PIPESTATUS.

### Command substitution và lỗi bị che

Command substitution thường được dùng để lấy output:

~~~bash
target_context="$(resolve-context)"
~~~

Cần kiểm tra rằng resolve-context thực sự thành công. Nếu script có nhiều phép gán hoặc ghép chuỗi, hãy giữ mỗi thao tác quan trọng thành một bước riêng và xác minh giá trị đầu ra trước khi sử dụng.

Không nên dùng một giá trị rỗng hoặc giá trị mặc định khi việc phân giải môi trường thất bại. Một context không xác định phải làm script dừng trước khi thay đổi tài nguyên.

### Các trạng thái đặc biệt

Một số command dùng mã 1 để biểu thị “không tìm thấy”, “không có thay đổi” hoặc “điều kiện false”. Cần phân biệt:

- Mã 0: điều kiện đạt.
- Mã đặc biệt được tài liệu hóa: kết quả hợp lệ nhưng không phải thành công theo nghĩa thông thường.
- Mã khác: lỗi thực thi.

Ví dụ, grep trả 1 khi không có dòng khớp và trả mã khác khi có lỗi. Nếu không có kết quả là tình huống hợp lệ, xử lý riêng mã 1; không dùng || true chung chung để bỏ qua mọi lỗi.

## 4. Kiểm soát lỗi trong PowerShell

Trong PowerShell, lỗi của cmdlet và exit code của chương trình native là hai cơ chế cần kiểm soát riêng.

### ErrorActionPreference

Có thể đặt:

~~~powershell
$ErrorActionPreference = 'Stop'
~~~

Điều này giúp biến nhiều non-terminating error của cmdlet thành lỗi dừng luồng. Tuy nhiên, nó không thay thế việc kiểm tra exit code của chương trình native như kubectl, terraform, helm hoặc công cụ triển khai khác.

Với chương trình native, stderr và exit code là hai tín hiệu khác nhau. Cách PowerShell chuyển stderr thành error record thay đổi theo phiên bản và cấu hình. Nếu đặt ErrorActionPreference thành Stop trên toàn script, cần kiểm thử cách runner xử lý stderr của native command; không được để một warning trên stderr che khuất việc đọc exit code thực tế.

### Kiểm tra LASTEXITCODE ngay sau lệnh native

Ví dụ:

~~~powershell
Get-Command -Name 'kubectl' -CommandType Application -ErrorAction Stop | Out-Null
& kubectl get deployment orders-api --namespace production
$nativeExitCode = $LASTEXITCODE

if ($nativeExitCode -ne 0) {
    throw "kubectl get deployment failed with exit code $nativeExitCode"
}
~~~

Phải chụp LASTEXITCODE ngay sau lệnh native. Nếu chạy thêm một chương trình khác trước khi lưu giá trị, trạng thái cần kiểm tra có thể bị ghi đè.

### Wrapper cho native command

Có thể chuẩn hóa cách gọi:

~~~powershell
function Invoke-NativeCommand {
    param(
        [Parameter(Mandatory)]
        [string]$FilePath,

        [Parameter()]
        [string[]]$ArgumentList = @()
    )

    $nativeCommand = Get-Command -Name $FilePath -CommandType Application -ErrorAction Stop
    $nativeExitCode = $null
    $previousPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        & $nativeCommand.Path @ArgumentList
        $nativeExitCode = $LASTEXITCODE
    }
    finally {
        $ErrorActionPreference = $previousPreference
    }

    if ($null -eq $nativeExitCode) {
        throw "$FilePath did not return a native exit status"
    }

    if ($nativeExitCode -ne 0) {
        throw "$FilePath failed with exit code $nativeExitCode"
    }
}
~~~

Gọi wrapper bằng từng argument riêng biệt:

~~~powershell
Invoke-NativeCommand -FilePath 'kubectl' -ArgumentList @(
    'apply',
    '-f',
    'deployment.yaml',
    '--namespace',
    'staging'
)
~~~

Không ghép toàn bộ command thành một chuỗi rồi thực thi bằng Invoke-Expression. Việc tách argument giúp giữ đúng ranh giới dữ liệu và giảm rủi ro lỗi quoting hoặc injection.

### Phân biệt $? và LASTEXITCODE

- $? phản ánh trạng thái thành công của câu lệnh PowerShell gần nhất.
- LASTEXITCODE giữ exit code của chương trình native gần nhất.

Với native command, cần kiểm tra LASTEXITCODE. Hành vi stderr và native pipeline có khác biệt giữa các phiên bản PowerShell; đừng suy ra thành công chỉ từ việc không thấy exception hoặc không có output đỏ.

## 5. Không để pipeline tiếp tục sau bước bắt buộc thất bại

Pipeline cần xác định bước nào là bắt buộc và bước nào có thể chạy độc lập để thu thập chẩn đoán.

Ví dụ:

- Validate artifact thất bại: dừng trước deploy.
- Xác minh môi trường thất bại: dừng trước thay đổi.
- Apply manifest thất bại: không chạy bước promote.
- Readiness timeout: không chuyển traffic.
- Smoke test thất bại: giữ phiên bản ổn định và chặn release.
- Gửi thông báo thất bại: có thể ghi nhận riêng, nhưng không được làm thay đổi trạng thái deploy đã thất bại thành thành công.

### Tách bước chính và bước cleanup

Cleanup có thể cần chạy ngay cả khi deploy thất bại, nhưng không được che lỗi gốc. Dùng trap hoặc finally để thu thập log và giải phóng tài nguyên, sau đó giữ nguyên exit code ban đầu.

Một pattern cần tránh là:

~~~bash
deploy-command || true
cleanup-command
exit 0
~~~

Nó biến mọi lỗi deploy thành thành công. Nếu cần cleanup, hãy giữ trạng thái lỗi trong biến, chạy cleanup, rồi trả mã lỗi gốc.

~~~bash
deploy_rc=0

if deploy-command; then
  printf 'deploy succeeded\n'
else
  deploy_rc=$?
  printf 'deploy failed: %s\n' "$deploy_rc" >&2
fi

cleanup-command || cleanup_rc=$?

if (( deploy_rc != 0 )); then
  exit "$deploy_rc"
fi

if [[ -n "${cleanup_rc:-}" ]] && (( cleanup_rc != 0 )); then
  exit "$cleanup_rc"
fi
~~~

Ví dụ trên minh họa việc giữ lỗi deploy và lỗi cleanup riêng. Script production cần khởi tạo biến, xử lý cleanup idempotent và quyết định rõ lỗi cleanup có làm pipeline thất bại hay chỉ tạo cảnh báo theo policy.

## 6. Chọn môi trường đích tường minh

Một trong những lỗi nguy hiểm nhất là dùng context mặc định của máy chạy pipeline. Công cụ có thể đang trỏ đến cluster, account, subscription, project hoặc namespace khác với ý định.

Không nên để script tự đoán môi trường từ:

- Current kubectl context.
- Cloud CLI default account hoặc project.
- Biến môi trường còn sót từ job trước.
- File cấu hình cá nhân trên runner.
- Nhánh Git hoặc tên branch mà không có mapping được kiểm soát.
- Giá trị mặc định trong script khi tham số bị thiếu.

### Bắt buộc truyền environment

Ví dụ Bash:

~~~bash
: "${TARGET_ENV:?TARGET_ENV is required}"

case "$TARGET_ENV" in
  dev|staging|production)
    ;;
  *)
    printf 'unsupported TARGET_ENV: %s\n' "$TARGET_ENV" >&2
    exit 2
    ;;
esac
~~~

Không tự chọn production khi biến thiếu hoặc giá trị không nhận diện. Lỗi cấu hình phải được phát hiện trước khi gọi công cụ thay đổi tài nguyên.

### Dùng mapping được quản lý

Mỗi môi trường nên ánh xạ đến các giá trị cụ thể:

| Thuộc tính | Ví dụ cần xác định |
|---|---|
| Environment | staging hoặc production |
| Cloud account/project | ID chính xác |
| Region | vùng đích |
| Cluster/context | tên hoặc định danh cluster |
| Namespace | namespace workload |
| Artifact | digest cần triển khai |
| Configuration | revision được phê duyệt |
| Identity | service account/workload identity |
| Traffic target | gateway hoặc target group tương ứng |

Không nên suy ra các giá trị quan trọng từ chuỗi gần đúng hoặc tên resource không duy nhất.

### Xác minh actual context trước khi apply

Quy trình nên:

1. Đọc environment đầu vào.
2. Tra mapping từ cấu hình đáng tin cậy.
3. Xác thực danh tính cloud và quyền hiện tại.
4. Đọc context/account/region thực tế từ CLI.
5. So sánh với giá trị kỳ vọng.
6. Kiểm tra namespace và resource scope.
7. Chỉ tiếp tục nếu mọi giá trị khớp.

Nếu bất kỳ giá trị nào không xác định hoặc không khớp, dừng trước bước ghi.

## 7. Guard trước thao tác production

Trước một thao tác có tác động lớn, script cần kiểm tra điều kiện và hiển thị đích cụ thể.

Các guard hữu ích:

- Environment nằm trong allowlist.
- Account/project/cluster đúng.
- Namespace nằm trong phạm vi được phép.
- Artifact digest đúng release record.
- Config revision đúng.
- Người hoặc pipeline có identity được phép.
- Resource hiện tại ở trạng thái dự kiến.
- Không có deployment khác đang giữ lock.
- Capacity và readiness prerequisites đạt.
- Approval gate đã được thỏa mãn nếu quy trình yêu cầu.

### Không dùng prompt tương tác trong pipeline không tương tác

Một script tự động không nên chờ người nhập “yes” vô hạn. Với production, approval nên được thực hiện qua gate của hệ thống CI/CD hoặc cơ chế phê duyệt có audit. Script nhận bằng chứng approval và kiểm tra nó trước thao tác.

Một cờ như --confirm-production chỉ nên là một phần của guard, không phải bằng chứng duy nhất về quyền. Cần xác minh environment, identity và policy cùng lúc.

### Dry-run và plan

Nếu công cụ hỗ trợ, chạy plan/diff trước apply để hiển thị thay đổi dự kiến. Dry-run giúp phát hiện phạm vi sai và thay đổi không mong muốn, nhưng không thay thế kiểm tra actual context hoặc quyền.

Kết quả plan nên được gắn với cùng artifact, config và state sẽ dùng ở bước apply. Nếu state thay đổi sau plan, cần tạo plan mới thay vì áp dụng một kế hoạch đã lỗi thời.

## 8. Quoting, argument và biến môi trường

Lỗi quoting có thể làm command nhận tham số khác với ý định. Nó cũng có thể mở ra command injection nếu dữ liệu đầu vào được ghép vào chuỗi lệnh.

### Truyền argument riêng biệt

Ưu tiên gọi chương trình với executable và từng argument riêng biệt thay vì dựng command string rồi eval.

Trong Bash:

~~~bash
kubectl apply   --filename "$manifest_path"   --namespace "$target_namespace"
~~~

Trong PowerShell:

~~~powershell
& kubectl apply --filename $manifestPath --namespace $targetNamespace
$nativeExitCode = $LASTEXITCODE
if ($nativeExitCode -ne 0) {
    throw "kubectl apply failed: $nativeExitCode"
}
~~~

### Validate dữ liệu đầu vào

Các giá trị như environment, namespace, release ID và file path nên được kiểm tra theo định dạng cho phép. Không chỉ loại bỏ ký tự lạ rồi tiếp tục; hãy xác định allowlist hợp lệ.

Không đưa nội dung không tin cậy vào:

- eval hoặc Invoke-Expression.
- Shell script được dựng động.
- SQL string không parameterize.
- Template có quyền thực thi.
- Command option mà không kiểm tra giá trị.

### Tránh biến rỗng làm thay đổi phạm vi

Một biến path hoặc namespace rỗng có thể khiến công cụ dùng default. Trước khi chạy, xác nhận mọi tham số bắt buộc không rỗng và trỏ đến đúng phạm vi.

Không dùng fallback ngầm như “nếu namespace không có thì dùng default”. Default có thể thay đổi theo runner hoặc người dùng.

## 9. Không bỏ qua output và kết quả xác minh

Exit code 0 chỉ cho biết command báo thành công theo hợp đồng của nó. Nó không chứng minh trạng thái mong muốn đã xuất hiện trong hệ thống đích.

Ví dụ, lệnh apply có thể được chấp nhận nhưng rollout chưa hoàn tất. Cần đọc trạng thái sau thao tác:

- Đúng artifact digest đang chạy.
- Đúng config revision.
- Đúng số replica và trạng thái Ready.
- Endpoint đã được publish.
- Health check và smoke test đạt.
- Traffic thực tế đi đến đúng phiên bản.
- Không có lỗi nghiệp vụ vượt ngưỡng.

### Kiểm tra kết quả thay vì chỉ kiểm tra command

Một bước deploy có thể được mô tả bằng precondition và postcondition:

| Bước | Precondition | Postcondition |
|---|---|---|
| Apply artifact | Context đúng, digest hợp lệ | Workload khai báo digest mong muốn |
| Wait rollout | Workload đã được apply | Replica mới Ready/Available |
| Verify endpoint | Route đã publish | Smoke test qua route đạt |
| Promote traffic | Release gate đạt | Router xác nhận traffic target |
| Complete | SLO trong cửa sổ quan sát | Release record được đánh dấu hoàn tất |

Nếu postcondition không đạt, pipeline phải báo thất bại dù command trước đó trả 0.

## 10. Timeout và retry có giới hạn

Lệnh chờ không có timeout có thể làm runner giữ tài nguyên vô hạn. Retry vô hạn có thể che lỗi cấu hình và tạo tải lớn lên hệ thống.

### Timeout

Mỗi bước cần timeout phù hợp:

- API call và cloud CLI.
- Apply infrastructure.
- Chờ rollout/readiness.
- Smoke test.
- Chờ lock.
- Database migration hoặc backfill.
- Chuyển traffic và propagation.

Timeout nên gắn với SLO vận hành và thời gian startup thực tế. Khi timeout, script cần dừng bước tiếp theo, thu thập trạng thái và trả lỗi.

### Retry

Chỉ retry lỗi có khả năng tạm thời như network timeout, throttling hoặc service unavailable. Không retry vô hạn các lỗi:

- Sai environment hoặc quyền.
- Manifest không hợp lệ.
- Schema incompatible.
- Thiếu secret/config bắt buộc.
- Artifact không tồn tại.
- Policy từ chối thao tác.

Dùng số lần retry giới hạn, exponential backoff và jitter. Sau khi hết retry, trả lỗi cuối cùng và giữ lại bằng chứng.

### Tránh retry thao tác không idempotent

Một lệnh có thể đã tạo tài nguyên nhưng client timeout trước khi nhận response. Retry mù có thể tạo bản ghi hoặc tài nguyên trùng. Dùng idempotency key, request ID, unique name hoặc kiểm tra trạng thái thực tế trước khi thử lại.

## 11. Idempotency và kiểm soát thực thi đồng thời

Một script có thể được chạy lại do pipeline retry, người vận hành bấm lại hoặc runner mất kết nối. Các thao tác nên idempotent: chạy nhiều lần vẫn đưa hệ thống về trạng thái mong muốn mà không tạo tác dụng phụ lặp.

Các nguyên tắc:

- Dùng resource identity ổn định.
- Kiểm tra trạng thái hiện tại trước khi tạo hoặc xóa.
- Gắn release ID và idempotency key.
- Không dùng tên ngẫu nhiên nếu cần nhận diện cùng một lần triển khai.
- Tách thao tác tạo, cập nhật và xóa.
- Lưu checkpoint cho migration hoặc tác vụ dài.
- Có cơ chế resume sau interruption.

### Lock cho pipeline

Hai pipeline chạy đồng thời có thể cùng deploy vào một môi trường hoặc thay đổi cùng traffic router. Cần concurrency control theo service/environment:

- Chỉ một release thay đổi active target tại một thời điểm.
- Lock có owner, timestamp và TTL hoặc cơ chế lease.
- Lock được giải phóng khi hoàn tất hoặc hết hạn có kiểm soát.
- Pipeline mới xác minh trạng thái lock trước khi bắt đầu.
- Không xóa lock của owner khác chỉ vì quá thời gian mà chưa kiểm tra trạng thái.

Lock không thay thế kiểm tra context và state. Nó chỉ điều phối những thao tác cần tuần tự.

## 12. Logging, output và audit

Log của script cần giúp người vận hành biết bước nào chạy, với đầu vào không nhạy cảm nào, kết quả ra sao và vì sao dừng.

Một log event nên có:

- Timestamp.
- Pipeline run ID và release ID.
- Service và environment.
- Step name.
- Artifact digest/config revision.
- Target account/cluster/namespace ở mức cần thiết.
- Duration.
- Exit code hoặc trạng thái.
- Error category và correlation ID.

Không ghi secret, token, private key, password hoặc payload nhạy cảm. Nếu cần xác nhận credential, log identity hoặc secret reference ID đã được che phù hợp.

### Phân biệt log chẩn đoán và kết quả máy đọc

Log văn bản phục vụ con người; pipeline cần kết quả có cấu trúc để điều phối. Có thể xuất JSON summary gồm:

- status.
- environment.
- release_id.
- artifact_digest.
- config_revision.
- completed_steps.
- failed_step.
- exit_code.
- verification_result.

Schema output cần ổn định và được version hóa nếu các bước downstream phụ thuộc vào nó.

### Không để lỗi log che lỗi deploy

Nếu ghi log thất bại sau khi deploy thất bại, cần giữ lỗi deploy là lỗi chính và ghi nhận lỗi logging riêng. Nếu deploy thành công nhưng audit bắt buộc không thể ghi, policy cần quy định rõ release có được đánh dấu hoàn tất hay không. Không được âm thầm bỏ audit rồi báo thành công.

## 13. Pipeline execution theo từng gate

Một pipeline an toàn nên chia thành các bước có ranh giới rõ và chỉ tiến khi gate trước đạt.

~~~mermaid
flowchart TD
    A[Nhận input và release metadata] --> B[Validate tham số]
    B --> C[Xác minh identity và environment]
    C --> D[Preflight và lock]
    D --> E[Kiểm tra artifact/config]
    E --> F[Plan hoặc dry-run]
    F --> G[Apply/deploy]
    G --> H[Kiểm tra exit code]
    H --> I[Chờ readiness với timeout]
    I --> J[Smoke test và postcondition]
    J --> K{Tất cả gate đạt?}
    K -->|Không| L[Giữ traffic ổn định, thu thập bằng chứng]
    K -->|Đạt| M[Promote theo policy]
    M --> N[Quan sát và ghi release result]
    N --> O[Giải phóng lock]
~~~

Mỗi gate cần:

- Input và output được định nghĩa.
- Exit status được truyền đầy đủ.
- Timeout và retry policy.
- Log và correlation ID.
- Hành vi khi thất bại.
- Điều kiện resume nếu pipeline bị gián đoạn.

Không nên gộp nhiều thao tác thay đổi vào một command dài không có checkpoint. Khi lỗi xảy ra, nhóm cần biết chính xác bước nào đã thành công và bước nào chưa.

## 14. Ví dụ Bash: deploy với environment rõ ràng

Ví dụ sau minh họa kiểm tra đầu vào, ánh xạ môi trường, xác minh cluster, gọi deploy và kiểm tra rollout. Tên context và namespace là ví dụ; dự án cần thay bằng mapping được quản lý.

~~~bash
#!/usr/bin/env bash
set -Eeuo pipefail

: "${TARGET_ENV:?TARGET_ENV is required}"
: "${IMAGE_DIGEST:?IMAGE_DIGEST is required}"

case "$TARGET_ENV" in
  staging)
    expected_context="cluster-staging"
    target_namespace="orders-staging"
    ;;
  production)
    expected_context="cluster-production"
    target_namespace="orders-production"
    ;;
  *)
    printf 'unsupported environment: %s\n' "$TARGET_ENV" >&2
    exit 2
    ;;
esac

actual_context="$(kubectl config current-context)"
if [[ "$actual_context" != "$expected_context" ]]; then
  printf 'context mismatch: expected=%s actual=%s\n' \
    "$expected_context" "$actual_context" >&2
  exit 3
fi

run_required() {
  local step_name="$1"
  shift

  printf 'START step=%s env=%s\n' "$step_name" "$TARGET_ENV"
  if "$@"; then
    printf 'PASS step=%s\n' "$step_name"
  else
    local rc=$?
    printf 'FAIL step=%s exit_code=%s\n' "$step_name" "$rc" >&2
    return "$rc"
  fi
}

run_required deploy kubectl set image \
  deployment/orders-api \
  "orders-api=$IMAGE_DIGEST" \
  --namespace "$target_namespace"

run_required rollout kubectl rollout status \
  deployment/orders-api \
  --namespace "$target_namespace" \
  --timeout=5m

run_required verify kubectl get deployment orders-api \
  --namespace "$target_namespace"

printf 'DEPLOYMENT_RESULT=SUCCESS env=%s digest=%s\n' \
  "$TARGET_ENV" "$IMAGE_DIGEST"
~~~

Các điểm quan trọng:

- Environment và digest là input bắt buộc.
- Mọi giá trị environment phải thuộc allowlist.
- Script so sánh context thực tế với context kỳ vọng.
- Mỗi bước bắt buộc được gọi qua wrapper kiểm tra kết quả.
- Rollout có timeout.
- Script không dùng context mặc định mà không xác minh.

Trong production thực tế, cần bổ sung kiểm tra cloud account, region, namespace policy, artifact provenance, approval và smoke test qua route.

## 15. Ví dụ PowerShell: kiểm tra native exit code và environment

~~~powershell
param(
    [Parameter(Mandatory)]
    [ValidateSet('staging', 'production')]
    [string]$Environment,

    [Parameter(Mandatory)]
    [string]$ImageDigest
)

$ErrorActionPreference = 'Stop'

$targets = @{
    staging = @{
        Context = 'cluster-staging'
        Namespace = 'orders-staging'
    }
    production = @{
        Context = 'cluster-production'
        Namespace = 'orders-production'
    }
}

$target = $targets[$Environment]

function Invoke-NativeCommand {
    param(
        [Parameter(Mandatory)]
        [string]$FilePath,

        [Parameter()]
        [string[]]$ArgumentList = @()
    )

    $nativeCommand = Get-Command -Name $FilePath -CommandType Application -ErrorAction Stop
    $nativeExitCode = $null
    $previousPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        & $nativeCommand.Path @ArgumentList
        $nativeExitCode = $LASTEXITCODE
    }
    finally {
        $ErrorActionPreference = $previousPreference
    }

    if ($null -eq $nativeExitCode) {
        throw "$FilePath did not return a native exit status"
    }

    if ($nativeExitCode -ne 0) {
        throw "$FilePath failed with exit code $nativeExitCode"
    }
}

$actualContext = Invoke-NativeCommand -FilePath 'kubectl' -ArgumentList @(
    'config', 'current-context'
)

if ($actualContext.Trim() -ne $target.Context) {
    throw "Context mismatch: expected $($target.Context), got $actualContext"
}

Invoke-NativeCommand -FilePath 'kubectl' -ArgumentList @(
    'set', 'image',
    'deployment/orders-api',
    "orders-api=$ImageDigest",
    '--namespace', $target.Namespace
)

Invoke-NativeCommand -FilePath 'kubectl' -ArgumentList @(
    'rollout', 'status',
    'deployment/orders-api',
    '--namespace', $target.Namespace,
    '--timeout=5m'
)
~~~

Đây là ví dụ cấu trúc, không phải script production hoàn chỉnh. Trong môi trường thực tế, context mapping cần đến từ cấu hình đáng tin cậy, đồng thời xác minh cloud identity và release metadata. Lệnh đọc context được kiểm tra exit code riêng trước khi so sánh.

## 16. Kiểm thử script trước khi dùng production

Script triển khai cũng cần test. Không chỉ chạy một lần ở môi trường thành công rồi coi như an toàn.

### Kiểm thử đường thành công

- Input hợp lệ.
- Environment mapping đúng.
- Công cụ trả exit code 0.
- Postcondition đạt.
- Output summary có đủ metadata.
- Lock được giải phóng.

### Kiểm thử đường thất bại

- Thiếu tham số bắt buộc.
- Environment không hợp lệ.
- Context/account không khớp.
- Native command trả mã khác 0.
- Lệnh giữa pipeline thất bại nhưng lệnh cuối thành công.
- Readiness timeout.
- Smoke test lỗi.
- Log hoặc output file không ghi được.
- Runner bị interruption giữa các bước.
- Lock đang do pipeline khác sở hữu.

### Fault injection

Có thể thay command bằng stub hoặc mock để ép exit code khác 0, timeout hoặc output sai. Không cần gây lỗi thật trên production để xác minh xử lý lỗi của script.

Nên kiểm tra rằng:

- Bước sau không chạy khi bước bắt buộc thất bại.
- Exit code gốc được truyền về caller.
- Cleanup vẫn chạy nhưng không che lỗi.
- Không có thao tác ghi khi environment guard thất bại.
- Retry không vượt số lần cấu hình.
- Resume không tạo tác dụng phụ trùng.

### Kiểm thử cấu hình và contract

Nếu script xuất JSON hoặc artifact result, validate schema. Nếu script được gọi từ nhiều pipeline, kiểm tra caller có truyền đủ tham số và xử lý đúng exit status.

## 17. Những lỗi thường gặp

- **Lệnh lỗi nhưng script tiếp tục:** thiếu kiểm tra exit code hoặc xử lý lỗi.
- **Pipeline che lỗi:** chỉ kiểm tra exit status của lệnh cuối.
- **Dùng set -e như bảo đảm duy nhất:** bỏ sót ngoại lệ theo ngữ cảnh của shell.
- **Hàm luôn trả 0:** wrapper che trạng thái của command con.
- **Dùng || true chung chung:** biến lỗi thực sự thành trạng thái hợp lệ.
- **Không kiểm tra LASTEXITCODE:** native command thất bại nhưng PowerShell vẫn chạy tiếp.
- **Chỉ kiểm tra $? sau nhiều lệnh:** trạng thái cần kiểm tra đã bị ghi đè.
- **Dùng context mặc định:** deploy vào cluster/account ngoài dự kiến.
- **Environment thiếu nhưng có default:** script tự chọn target không được yêu cầu.
- **Ghép command thành chuỗi và eval:** quoting sai hoặc command injection.
- **Không kiểm tra postcondition:** command thành công nhưng rollout chưa sẵn sàng.
- **Không có timeout:** pipeline treo và giữ runner.
- **Retry vô hạn:** che lỗi cấu hình và tăng tải.
- **Cleanup trả 0 sau lỗi:** làm mất exit code ban đầu.
- **Hai pipeline chạy đồng thời:** ghi đè trạng thái release hoặc traffic target.
- **Log chứa secret:** rò rỉ credential trong hệ thống CI/CD.

## 18. Checklist trước khi cho phép script thay đổi production

### Input và môi trường

- [ ] Mọi tham số bắt buộc được khai báo và validate.
- [ ] Environment nằm trong allowlist, không có default ngầm.
- [ ] Account/project, region, cluster/context và namespace được xác minh.
- [ ] Artifact digest và config revision khớp release record.
- [ ] Identity và quyền thực thi được kiểm tra.
- [ ] Approval gate được xác minh nếu quy trình yêu cầu.

### Exit code và lỗi

- [ ] Mọi bước bắt buộc đều kiểm tra exit status.
- [ ] Pipeline command dùng pipefail hoặc cơ chế tương đương.
- [ ] Hàm wrapper trả lỗi gốc.
- [ ] Native command trong PowerShell kiểm tra LASTEXITCODE.
- [ ] Không có || true hoặc catch rỗng che lỗi.
- [ ] Cleanup không ghi đè lỗi deploy.
- [ ] Lỗi được phân loại và truyền về caller.

### Thực thi và kết quả

- [ ] Argument được truyền riêng, không dùng eval.
- [ ] Timeout và retry có giới hạn.
- [ ] Retry chỉ áp dụng cho lỗi tạm thời.
- [ ] Thao tác có thể chạy lại an toàn hoặc có idempotency.
- [ ] Có lock/concurrency control khi cần.
- [ ] Postcondition được xác minh sau deploy.
- [ ] Không promote traffic nếu readiness hoặc smoke test thất bại.

### Quan sát và kiểm thử

- [ ] Log có run ID, release ID, environment và step.
- [ ] Secret và dữ liệu nhạy cảm được che.
- [ ] Output machine-readable có schema ổn định.
- [ ] Có test cho input sai, context sai và exit code khác 0.
- [ ] Có test cho lỗi trong pipeline, timeout và interruption.
- [ ] Có bằng chứng cleanup và resume hoạt động đúng.
- [ ] Kết quả thực thi được lưu audit.

## Kết luận

Script triển khai đáng tin cậy phải làm rõ input, kiểm tra môi trường đích, xác minh từng exit code và xác nhận trạng thái sau thao tác. Bash strict mode và PowerShell ErrorActionPreference hữu ích nhưng không thay thế xử lý lỗi tường minh; pipeline cần pipefail hoặc kiểm tra từng thành phần, còn native command trong PowerShell cần kiểm tra LASTEXITCODE ngay sau khi chạy.

Không để giá trị mặc định hoặc context cá nhân quyết định production target. Dùng allowlist, mapping được quản lý, identity check, preflight và postcondition. Kết hợp timeout, retry có giới hạn, idempotency, lock, logging và fault-injection test giúp tự động hóa thực thi có thể dừng đúng lúc, truyền lỗi chính xác và cung cấp bằng chứng rõ ràng cho mỗi lần triển khai.

