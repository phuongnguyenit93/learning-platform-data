# Nhận diện đường vòng qua job tùy chọn, bước luôn chạy và xử lý lỗi

Một pipeline có thể có đủ các security gate trên sơ đồ nhưng vẫn phát hành khi một kiểm tra quan trọng bị bỏ qua hoặc thất bại. Nguyên nhân thường nằm trong logic điều kiện và xử lý lỗi: job quét bảo mật chỉ chạy khi người khởi chạy bật một tùy chọn; job triển khai dùng điều kiện luôn chạy; bước quét lỗi nhưng được đánh dấu cho phép tiếp tục; hoặc lệnh kiểm tra trả về lỗi nhưng script vẫn kết thúc với mã thành công.

Những cấu hình này tạo ra đường vòng (bypass path) quanh security gate. Chúng nguy hiểm vì trạng thái tổng thể của pipeline có thể hiển thị màu xanh trong khi một điều kiện bắt buộc chưa được kiểm chứng. Kết quả “thành công” phải có nghĩa là tất cả kiểm tra bắt buộc đã thực thi và đạt yêu cầu, hoặc một ngoại lệ đã được phê duyệt theo chính sách. “Không chạy”, “không thu được kết quả” và “đã chạy nhưng thất bại” là các trạng thái khác nhau.

Bài học này hướng dẫn nhận diện đường vòng qua job tùy chọn, bước luôn chạy, dependency giữa các job và cách xử lý lỗi. Trọng tâm là bảo đảm pipeline từ mã nguồn, workflow và runner đến artifact phát hành và bước triển khai luôn thực thi security gate theo chính sách, đồng thời vẫn cho phép các bước báo cáo và dọn dẹp chạy khi cần.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt job bắt buộc, job tùy chọn, job chỉ phục vụ thông tin và job thực thi hành động nhạy cảm.
- Phát hiện điều kiện if, dependency needs, always(), failure() và continue-on-error có thể làm thay đổi đường đi của pipeline.
- Nhận diện lỗi bị nuốt bởi shell, script, pipeline command hoặc bước xử lý ngoại lệ.
- Thiết kế security gate có kết quả rõ ràng, fail-closed và là dependency bắt buộc của phát hành.
- Tách báo cáo/dọn dẹp luôn chạy khỏi bước có quyền triển khai hoặc thay đổi tài nguyên.
- Kiểm thử các trạng thái success, failure, skipped, cancelled, timeout và thiếu kết quả.

## 1. Hiểu các trạng thái của một job và một bước

Không phải mọi bước trong pipeline đều có cùng vai trò. Trước khi xem điều kiện, hãy phân loại từng job:

- **Job bắt buộc (mandatory):** phải chạy và đạt kết quả theo chính sách, ví dụ build, test, secret scan, dependency scan, kiểm tra chữ ký hoặc kiểm chứng provenance.
- **Job tùy chọn (optional):** chỉ chạy khi có điều kiện hợp lệ, ví dụ tạo preview, kiểm tra tài liệu hoặc benchmark không phải security gate.
- **Job thông tin (informational):** tạo báo cáo, thống kê, thông báo hoặc tổng hợp trạng thái. Job này không được quyết định thay cho security gate.
- **Job đặc quyền (privileged):** có thể phát hành artifact, đọc secret, thay đổi IAM, ghi registry hoặc triển khai môi trường. Job này cần điều kiện đầu vào rõ ràng và được kiểm soát nghiêm ngặt.

### Không đồng nhất skipped với success

Một job có thể ở các trạng thái như:

| Trạng thái | Ý nghĩa | Cách xử lý đối với security gate |
|---|---|---|
| success | Job đã chạy và hoàn tất với kết quả đạt | Có thể chấp nhận nếu đúng phiên bản kiểm tra và đúng phạm vi |
| failure | Job chạy nhưng kiểm tra hoặc lệnh thất bại | Chặn phát hành, trừ khi có ngoại lệ được phê duyệt theo chính sách |
| skipped | Job không chạy vì điều kiện, dependency hoặc trigger | Không được tự động xem là đã đạt kiểm tra bắt buộc |
| cancelled | Job hoặc workflow bị hủy | Không có bằng chứng hoàn tất; không cho phát hành |
| timed_out | Job vượt thời gian cho phép | Không có kết quả đáng tin; xử lý như thất bại |
| unknown / không có kết quả | Không truy xuất được trạng thái hoặc hệ thống kiểm tra không trả kết quả | Fail-closed đối với bước nhạy cảm |

Tên trạng thái cụ thể có thể khác nhau giữa các nền tảng. Điều quan trọng là chính sách phải phân biệt “đã chạy và đạt” với “không chạy hoặc không xác định được”. Nếu một job quét secret bị bỏ qua, không thể kết luận repository không có secret chỉ từ việc pipeline tổng thể thành công.

### Job thành công không có nghĩa mọi bước đều thành công

Một job có thể kết thúc thành công dù một bước con gặp lỗi nếu workflow cho phép tiếp tục, bắt lỗi rồi bỏ qua hoặc lệnh cuối cùng trả mã 0. Vì vậy, cần kiểm tra cả:

- Kết quả của từng bước bắt buộc.
- Kết quả tổng thể của job.
- Kết quả của các job phụ thuộc.
- Trạng thái security gate cuối cùng.
- Digest và provenance của artifact thực sự được phát hành.

Không nên chỉ nhìn dấu tích xanh ở trang tổng quan. Hãy xác minh logic khiến job được đánh dấu thành công.

## 2. Đường vòng qua job tùy chọn và điều kiện chạy

### Security scan bị biến thành tùy chọn

Ví dụ cấu hình rủi ro:

```yaml
jobs:
  security-scan:
    if: ${{ inputs.run_security_scan }}
    runs-on: ubuntu-latest
    steps:
      - run: ./scripts/security-scan.sh

  deploy:
    needs: [build, security-scan]
    if: always()
    runs-on: ubuntu-latest
    steps:
      - run: ./scripts/deploy.sh
```

Có hai vấn đề:

1. Người khởi chạy có thể tắt run_security_scan, khiến job quét không chạy.
2. Job deploy dùng always() nên có thể chạy dù job phụ thuộc thất bại hoặc bị bỏ qua, tùy logic còn lại của workflow.

Khi security scan là điều kiện phát hành, không được để người khởi chạy tự quyết định có chạy hay không. Nếu một số loại thay đổi thực sự không cần một kiểm tra cụ thể, chính sách phải xác định điều kiện áp dụng một cách đáng tin cậy và lưu bằng chứng vì sao kiểm tra đó không áp dụng. Một checkbox hoặc input tự chọn không phải bằng chứng rằng kiểm tra có thể bỏ qua.

### Job bị skip vẫn có thể tạo cảm giác pipeline xanh

Một job có điều kiện như if: false, if: inputs.optional_check hoặc điều kiện lọc nhánh có thể bị skip. Một số nền tảng xem job bị skip là trạng thái thành công đối với một số cơ chế required check. Vì vậy, việc chỉ đánh dấu tên job quét là required chưa chắc bảo đảm job thực sự chạy trong mọi trường hợp.

Với GitHub Actions, job bị skip có thể được báo cáo thành công và không chặn merge dù được cấu hình như required status check. Ngược lại, nếu cả workflow bị bỏ qua bởi bộ lọc branch/path, status check có thể không được tạo và để lại trạng thái chờ. Cần kiểm tra hành vi cụ thể của nền tảng và cấu hình bảo vệ nhánh trong các tình huống thực tế.

Cách thiết kế bền vững là có một job security gate ổn định, luôn tạo kết quả và tự đánh giá kết quả của mọi kiểm tra bắt buộc. Các job tùy chọn không được thay thế gate này.

### Dùng điều kiện đường dẫn để vô tình bỏ qua kiểm tra

Path filter có thể hữu ích để tiết kiệm tài nguyên, nhưng dễ tạo lỗ hổng nếu xác định sai phạm vi. Ví dụ, workflow chỉ chạy security scan khi có thay đổi trong thư mục src/, nhưng lại bỏ qua thay đổi trong:

- Workflow và reusable workflow.
- Script build hoặc deploy.
- Dependency manifest và lockfile.
- Dockerfile, build image và cấu hình runner.
- Policy, secret reference, IAM hoặc manifest phát hành.

Đối thủ có thể thay đổi chính file điều khiển pipeline mà không kích hoạt kiểm tra. Hãy xây dựng danh sách đường dẫn nhạy cảm và kiểm tra mọi đường thay đổi có thể ảnh hưởng đến build hoặc deploy. Nếu cần bỏ qua scan cho một nhóm thay đổi, logic phân loại phải do chính sách được bảo vệ quyết định; thay đổi policy cũng cần review độc lập.

## 3. Đường vòng qua always(), failure() và dependency

### always() không phải điều kiện cho phép triển khai

Trong GitHub Actions, always() là hàm trạng thái dùng để cho phép một job hoặc step được đánh giá ngay cả khi dependency trước đó thất bại hoặc bị hủy. Nó hữu ích cho việc thu thập log, báo cáo kết quả và dọn dẹp. Tuy nhiên, nếu dùng nó làm điều kiện của deploy, pipeline có thể tiếp tục sau khi security gate thất bại.

Ví dụ không an toàn:

```yaml
deploy:
  needs: [build, security-gate]
  if: ${{ always() }}
  runs-on: ubuntu-latest
  steps:
    - run: ./scripts/deploy.sh
```

Mẫu phù hợp cho job đặc quyền là yêu cầu kết quả thành công từ mọi dependency bắt buộc:

```yaml
deploy:
  needs: [build, security-gate]
  if: ${{ needs.build.result == 'success' && needs.security-gate.result == 'success' }}
  runs-on: ubuntu-latest
  steps:
    - run: ./scripts/deploy.sh
```

Điều kiện phải bao phủ mọi gate liên quan. Nếu deploy còn phụ thuộc vào kiểm tra provenance, phê duyệt môi trường hoặc kiểm tra artifact digest, những kết quả đó cũng phải được xác nhận. Không để một job tùy chọn thay thế kết quả của job bắt buộc.

### Dùng always() đúng chỗ

always() phù hợp với tác vụ phải chạy để giữ bằng chứng hoặc thu dọn trạng thái, ví dụ:

- Tải log và báo cáo chẩn đoán sau khi test thất bại.
- Xóa workspace tạm, file chứa dữ liệu nhạy cảm hoặc tài nguyên test dùng riêng cho job.
- Gửi thông báo kết quả đến kênh giám sát.
- Tổng hợp kết quả của các job bắt buộc để tạo security gate cuối cùng.

Các bước này cần có quyền tối thiểu. Báo cáo không nên tự triển khai; cleanup không nên xóa audit log hoặc artifact bằng chứng; notification không nên cấp secret hoặc sửa policy. Với tác vụ không cần chạy khi workflow bị hủy, cân nhắc điều kiện !cancelled() thay cho always() để tránh một tác vụ kéo dài giữ runner sau khi người vận hành đã hủy quy trình.

### Hiểu dependency needs

needs xác định quan hệ phụ thuộc giữa các job. Nếu job cần thiết thất bại hoặc bị skip, job phía sau thường không chạy theo hành vi mặc định của GitHub Actions. Nhưng khi thêm status function như always() vào điều kiện, workflow có thể thay đổi hành vi mặc định đó.

Một số nguyên tắc:

- Liệt kê trực tiếp trong needs mọi job có kết quả bắt buộc đối với hành động nhạy cảm.
- Không giả định rằng deploy phụ thuộc vào security gate chỉ vì hai job cùng nằm trong workflow.
- Không để job deploy phụ thuộc vào một job tổng hợp có thể trả thành công dù scan bị bỏ qua.
- Nếu gate tổng hợp chạy sau thất bại để đánh giá trạng thái, gate phải tự kiểm tra từng kết quả và trả failure khi thiếu bằng chứng.
- Tránh tạo đường phụ cho deploy qua workflow reusable, workflow gọi thủ công hoặc automation khác mà không đi qua cùng policy.

## 4. Đường vòng qua xử lý lỗi và continue-on-error

### Nuốt lỗi bằng || true hoặc lệnh kết thúc thành công

Ví dụ:

```bash
./scripts/security-scan.sh || true
```

Lệnh trên biến lỗi của scanner thành trạng thái thành công của shell. Những cách tương tự cũng nguy hiểm:

```bash
./scripts/security-scan.sh
echo "scan finished"
exit 0
```

Nếu script không kiểm tra mã thoát, hoặc luôn kết thúc bằng exit 0, pipeline có thể hiển thị thành công dù kiểm tra thất bại. Cần xem xét toàn bộ shell script, không chỉ dòng gọi scanner.

Với Bash, có thể dùng:

```bash
set -euo pipefail

./scripts/security-scan.sh
```

set -euo pipefail là nền tảng hữu ích: dừng khi lệnh không thành công trong các ngữ cảnh mà errexit áp dụng, phát hiện biến chưa được đặt và truyền lỗi trong pipeline command. Tuy nhiên, set -e có ngoại lệ theo ngữ cảnh điều kiện, hàm và cấu trúc shell; không thay thế việc kiểm tra mã thoát rõ ràng cho các lệnh quan trọng. Khi cần xử lý lỗi có chủ đích, hãy kiểm tra kết quả rồi trả mã thoát phù hợp.

### Lỗi bị che trong pipeline command

Một lỗi phổ biến là:

```bash
./scripts/security-scan.sh | tee scan.log
```

Nếu shell chỉ lấy mã thoát của lệnh cuối cùng (tee), lỗi của scanner có thể bị che. Dùng set -o pipefail hoặc kiểm tra trạng thái của từng tiến trình để pipeline trả thất bại khi scanner thất bại.

Tương tự, khi dùng PowerShell, hãy chú ý rằng cmdlet có lỗi không kết thúc có thể không dừng script. Có thể đặt ErrorActionPreference = 'Stop' cho lỗi cmdlet và kiểm tra LASTEXITCODE sau khi gọi chương trình native. Với Python/Node.js, không bắt ngoại lệ rồi bỏ qua; nếu không thể tiếp tục an toàn, hãy làm cho process trả mã lỗi khác 0.

### continue-on-error làm mờ trạng thái kiểm tra

continue-on-error có thể hữu ích cho tác vụ không bắt buộc như benchmark hoặc thu thập kết quả phụ. Nhưng nếu áp dụng cho scanner bắt buộc, job có thể tiếp tục và kết quả tổng thể được đánh dấu thành công dù bước quét thất bại.

Ví dụ rủi ro:

```yaml
- name: Dependency scan
  continue-on-error: true
  run: ./scripts/dependency-scan.sh
```

Không bật continue-on-error cho kiểm tra bắt buộc của release gate. Nếu muốn giữ báo cáo khi scanner lỗi, hãy lưu kết quả bước quét, cho phép bước báo cáo chạy, rồi để security gate riêng đánh giá trạng thái và trả thất bại nếu kết quả bắt buộc không thành công.

Trong GitHub Actions, cần phân biệt steps.<id>.outcome với steps.<id>.conclusion: khi continue-on-error được áp dụng, outcome có thể là failure trong khi conclusion được điều chỉnh thành success. Nếu chính sách cần biết lỗi gốc, hãy kiểm tra đúng trường và không chỉ nhìn trạng thái tổng thể đã được điều chỉnh. Cách dùng này cần được kiểm thử trên phiên bản runner và workflow thực tế.

### Bắt lỗi nhưng không xác định trạng thái cuối

Một đoạn code try/catch có thể ghi log rồi tiếp tục mà không quyết định pipeline nên dừng hay không. Hãy phân loại lỗi:

- **Lỗi bắt buộc:** scan không chạy, timeout, lỗi xác thực, thiếu dữ liệu, không đọc được provenance hoặc policy engine không phản hồi. Phải làm gate thất bại.
- **Lỗi không bắt buộc:** lỗi tạo biểu đồ, benchmark phụ hoặc gửi thông báo không ảnh hưởng quyết định phát hành. Có thể ghi nhận và tiếp tục theo chính sách.
- **Ngoại lệ được duyệt:** có mã phê duyệt, principal có thẩm quyền, phạm vi, thời hạn và lý do. Phải được ghi lại như ngoại lệ, không giả dạng kết quả scan thành công.

Không được biến lỗi hệ thống kiểm tra thành “không phát hiện vấn đề”. Nếu scanner không thể chạy, kết quả đúng là “không có bằng chứng”, không phải “không có lỗ hổng”.

## 5. Thiết kế security gate fail-closed

Một security gate đáng tin cậy cần có bốn đặc tính:

1. **Ổn định:** luôn được tạo cho các luồng mà chính sách yêu cầu, không bị điều khiển bởi input tùy chọn của người khởi chạy.
2. **Bao phủ:** phụ thuộc vào tất cả kiểm tra bắt buộc và đánh giá đúng phạm vi thay đổi.
3. **Rõ ràng:** phân biệt success, failure, skipped, cancelled, timeout và ngoại lệ được phê duyệt.
4. **Có quyền phù hợp:** chỉ đánh giá kết quả và tạo quyết định; quyền triển khai nằm ở job khác.

### Ví dụ gate tổng hợp trong GitHub Actions

Mẫu dưới đây minh họa một job gate luôn chạy để đánh giá kết quả của các job bắt buộc. always() được dùng ở gate tổng hợp để nó có thể báo thất bại khi một dependency bị skip hoặc fail. Job deploy chỉ chạy khi build và gate đều thành công.

```yaml
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - run: ./scripts/build.sh

  dependency-scan:
    needs: [build]
    runs-on: ubuntu-latest
    steps:
      - run: ./scripts/dependency-scan.sh

  secret-scan:
    needs: [build]
    runs-on: ubuntu-latest
    steps:
      - run: ./scripts/secret-scan.sh

  security-gate:
    needs: [build, dependency-scan, secret-scan]
    if: ${{ always() }}
    runs-on: ubuntu-latest
    steps:
      - name: Xác nhận mọi kiểm tra bắt buộc đã đạt
        env:
          BUILD_RESULT: ${{ needs.build.result }}
          DEPENDENCY_RESULT: ${{ needs.dependency-scan.result }}
          SECRET_RESULT: ${{ needs.secret-scan.result }}
        run: |
          set -eu
          for result in "$BUILD_RESULT" "$DEPENDENCY_RESULT" "$SECRET_RESULT"; do
            if [ "$result" != "success" ]; then
              echo "Required check did not succeed: $result" >&2
              exit 1
            fi
          done

  deploy:
    needs: [build, security-gate]
    if: ${{ needs.build.result == 'success' && needs.security-gate.result == 'success' }}
    runs-on: ubuntu-latest
    environment: production
    steps:
      - run: ./scripts/deploy-approved-artifact.sh
```

Mẫu này có một số đặc điểm quan trọng:

- dependency-scan và secret-scan là job bắt buộc, không có điều kiện input tùy chọn và không bật continue-on-error.
- security-gate dùng always() chỉ để đánh giá và tổng hợp trạng thái, không triển khai hoặc cấp quyền.
- Kết quả được truyền qua biến môi trường. Script kiểm tra từng trạng thái và trả lỗi nếu bất kỳ job bắt buộc nào không thành công.
- deploy yêu cầu build và security gate thành công. Nếu một scan bị skip, gate sẽ thất bại và deploy không chạy.
- Environment protection và phê duyệt production vẫn cần được cấu hình độc lập. Ví dụ không thay thế kiểm tra provenance, chữ ký hoặc digest artifact.

Trong workflow thực tế, hãy bổ sung mọi gate bắt buộc như kiểm thử, xác minh chữ ký, provenance, policy và phê duyệt phát hành. Nếu có điều kiện “không áp dụng”, policy engine phải tạo ra một kết quả có thể kiểm toán và gate phải kiểm tra chính sách cho phép trường hợp đó. Không chấp nhận một job bị skip như một ngoại lệ ngầm.

### Tách job tùy chọn khỏi release gate

Ví dụ job tạo preview có thể tùy chọn:

```yaml
jobs:
  preview:
    if: ${{ inputs.create_preview == true }}
    runs-on: ubuntu-latest
    steps:
      - run: ./scripts/create-preview.sh
```

Job này chỉ phục vụ xem trước. Nó không nên là điều kiện thay thế cho test, scan, provenance hoặc approval. Nếu preview có thể ghi vào registry hoặc môi trường dùng chung, cần scope quyền riêng và kiểm soát đích triển khai; đừng mặc định rằng “tùy chọn” nghĩa là “không có rủi ro”.

## 6. Dùng always() cho báo cáo và cleanup an toàn

Một số bước cần chạy ngay cả khi build hoặc test thất bại. Ví dụ:

```yaml
  report:
    needs: [build, security-gate, deploy]
    if: ${{ always() }}
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Tổng hợp trạng thái
        env:
          BUILD_RESULT: ${{ needs.build.result }}
          GATE_RESULT: ${{ needs.security-gate.result }}
          DEPLOY_RESULT: ${{ needs.deploy.result }}
        run: |
          printf 'build=%s\n' "$BUILD_RESULT"
          printf 'security-gate=%s\n' "$GATE_RESULT"
          printf 'deploy=%s\n' "$DEPLOY_RESULT"
```

Job báo cáo có thể chạy để hiển thị trạng thái sau khi deploy bị chặn. Nó không được dùng kết quả báo cáo để quyết định rằng deploy có thể chạy, và không được có credential ghi production.

Đối với cleanup:

- Chỉ xóa workspace hoặc tài nguyên tạm thuộc chính job đó.
- Không xóa log kiểm toán, provenance, artifact phát hành hoặc bằng chứng cần điều tra.
- Thu hồi credential tạm thời nếu cơ chế cấp quyền yêu cầu bước thu hồi rõ ràng; vẫn cấu hình thời hạn để credential hết hiệu lực khi cleanup không chạy.
- Giới hạn thời gian và quyền mạng của cleanup để không giữ runner vô hạn.
- Không dùng cleanup để “sửa” trạng thái gate thành thành công hoặc xóa dấu vết thất bại.

Một step cleanup với always() có thể hợp lý nếu tác vụ phải chạy sau cả failure hoặc cancellation. Nếu chỉ cần chạy khi workflow chưa bị hủy, !cancelled() có thể phù hợp hơn. Hãy thử nghiệm hành vi khi người vận hành hủy run, runner mất kết nối hoặc job hết thời gian.

## 7. Kiểm thử các đường vòng trước khi phát hành

Review YAML bằng mắt là chưa đủ. Hãy chạy các tình huống có chủ đích trên một nhánh thử nghiệm hoặc môi trường staging để xác minh kết quả thực tế.

| Tình huống thử | Kết quả mong đợi |
|---|---|
| Người khởi chạy tắt input job tùy chọn | Job tùy chọn bị skip; security gate bắt buộc vẫn chạy |
| Một scanner bắt buộc trả mã khác 0 | Job scanner thất bại; gate thất bại; deploy bị skip |
| Scanner không thể tải database hoặc không xác thực được | Gate thất bại do không có bằng chứng hợp lệ |
| Một dependency job bị skip | Gate nhận trạng thái skipped và thất bại |
| Một step có continue-on-error gặp lỗi | Gate kiểm tra outcome gốc hoặc job bắt buộc không được dùng cờ đó; release không được xem là đạt |
| Lệnh scanner nằm trước tee bị lỗi | pipefail hoặc kiểm tra mã thoát khiến job thất bại |
| Job build thất bại nhưng report dùng always() | Report vẫn chạy; deploy không chạy |
| Workflow bị hủy giữa lúc scan | Deploy không chạy; cleanup/report thực hiện theo chính sách |
| Artifact được thay bằng digest khác sau gate | Kiểm tra digest/provenance trước deploy thất bại |
| Một đường workflow khác gọi deploy trực tiếp | Policy hoặc quyền hệ thống đích từ chối nếu không có cùng bằng chứng và phê duyệt |

### Kiểm tra cả đường vào và đường ra

- **Đường vào:** trigger, input, path filter, branch condition, workflow reusable, schedule và manual dispatch.
- **Đường phụ thuộc:** needs, job-level if, step-level if, matrix, job skip và workflow cancellation.
- **Đường lỗi:** mã thoát, exception, timeout, retry, continue-on-error, || true, pipeline command và fallback.
- **Đường phát hành:** artifact được chọn, digest, provenance, security gate, approval và danh tính deploy.
- **Đường ngoài workflow:** quyền trực tiếp trên registry/cloud, automation khác, tài khoản quản trị và khả năng deploy thủ công.

Một pipeline chỉ có thể bảo vệ release nếu hệ thống đích cũng yêu cầu bằng chứng phù hợp. Nếu người dùng có thể bỏ qua CI rồi triển khai trực tiếp bằng credential riêng, kiểm soát trong workflow chưa đủ.

## 8. Bằng chứng và giám sát

Để điều tra một lần phát hành, hãy lưu:

- Workflow revision và cấu hình điều kiện tại thời điểm chạy.
- Trigger, actor, input đã dùng và commit SHA.
- Kết quả từng job và từng step bắt buộc, bao gồm trạng thái skip, cancellation và timeout.
- Mã thoát của công cụ scan/test và lý do của mọi retry hoặc ngoại lệ.
- Phiên bản scanner, rule set, policy và dữ liệu kiểm tra cần thiết để tái lập kết quả.
- Kết quả security gate, danh sách dependency được đánh giá và mọi ngoại lệ được phê duyệt.
- Artifact digest, chữ ký, provenance, environment approval và principal deploy.
- Log từ registry, identity provider và môi trường đích.

Không chỉ lưu trạng thái cuối cùng là success. Hãy giữ trạng thái riêng của các kiểm tra để có thể chứng minh gate đã đạt vì các kiểm tra thực sự chạy và thành công. Audit log cần được bảo vệ khỏi sửa đổi bởi job hoặc người vận hành có quyền triển khai.

Theo dõi các dấu hiệu:

- Security job bị skip nhưng release vẫn được tạo.
- Job deploy có always() hoặc condition cho phép chạy sau khi dependency thất bại.
- Security scan có continue-on-error, || true hoặc handler bỏ qua exception.
- Gate tổng hợp không kiểm tra trạng thái skipped, cancelled hoặc unknown.
- Một path filter bỏ qua thay đổi trong workflow, dependency, build hoặc policy.
- Artifact được phát hành không trùng digest mà gate đã kiểm tra.

## 9. Checklist review pipeline

- [ ] Mọi kiểm tra bắt buộc được phân loại rõ và không phụ thuộc input tùy chọn do người khởi chạy kiểm soát.
- [ ] Có security gate ổn định, luôn tạo kết quả cho mọi luồng phát hành được bảo vệ.
- [ ] Gate phân biệt success, failure, skipped, cancelled, timed_out và trạng thái không xác định.
- [ ] Mọi job đặc quyền liệt kê đầy đủ dependency bắt buộc và yêu cầu kết quả thành công.
- [ ] Không dùng always() làm điều kiện cho deploy, publish, cấp quyền hoặc thay đổi production.
- [ ] always() chỉ được dùng cho tổng hợp kết quả, báo cáo hoặc cleanup có quyền tối thiểu.
- [ ] Scanner và security gate bắt buộc không dùng continue-on-error hoặc cơ chế nuốt lỗi.
- [ ] Script kiểm tra mã thoát đúng; pipeline command dùng pipefail hoặc xử lý kết quả từng lệnh.
- [ ] Điều kiện path/branch không bỏ sót workflow, dependency, runner, secret, IAM và cấu hình phát hành.
- [ ] Job báo cáo không có quyền làm thay đổi kết quả gate hoặc triển khai.
- [ ] Artifact được kiểm tra theo digest và provenance ngay trước khi triển khai.
- [ ] Đã kiểm thử failure, skipped, cancelled, timeout, thiếu kết quả và đường deploy ngoài workflow.
- [ ] Log lưu kết quả từng bước, workflow revision, policy, artifact digest, approval và principal thực thi.

Một pipeline đáng tin cậy phải fail-closed ở mọi cổng phát hành: nếu kiểm tra bắt buộc không chạy, không trả kết quả hoặc thất bại, hành động nhạy cảm phải dừng. Job tùy chọn có thể hỗ trợ người phát triển, còn always() có thể giữ báo cáo và dọn dẹp; nhưng quyết định phát hành phải dựa trên các kết quả bắt buộc đã được xác minh, có thể truy vết và gắn với đúng artifact.
