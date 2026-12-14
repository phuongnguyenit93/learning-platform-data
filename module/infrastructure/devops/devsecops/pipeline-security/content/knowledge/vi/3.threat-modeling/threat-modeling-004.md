# Nguy cơ chèn lệnh qua metadata, tham số và nội dung kho mã

Pipeline CI/CD nhận dữ liệu từ nhiều nguồn: tiêu đề pull request, tên nhánh, thông điệp commit, tham số chạy thủ công, output của job trước và các tệp trong repository. Dữ liệu có thể đi qua template, biến môi trường, lệnh shell, công cụ build hoặc cơ chế truyền output giữa các bước. Nếu dữ liệu do người dùng hoặc nguồn chưa tin cậy kiểm soát được ghép vào lệnh không an toàn, pipeline có thể thực thi lệnh ngoài dự kiến.

Nguy cơ này đặc biệt nghiêm trọng khi job có quyền đọc secret, ghi artifact, phát hành image hoặc triển khai production. Một chuỗi ký tự độc hại trong metadata có thể biến thành lệnh trên runner; một thay đổi trong script hoặc cấu hình build có thể khiến mã tùy ý chạy trong quá trình kiểm thử; một output không an toàn có thể làm thay đổi hành vi của job tiếp theo. Ranh giới tin cậy giữa người đóng góp, control plane, runner và hệ thống phát hành khi đó bị phá vỡ.

Bài học tập trung vào cách nhận diện đường đi từ dữ liệu đầu vào đến điểm thực thi, đánh giá quyền mà job đang nắm giữ và thiết kế kiểm soát để dữ liệu không tin cậy không thể trở thành lệnh hoặc mở rộng quyền của pipeline. Đây là một phần của bảo vệ toàn bộ pipeline CI/CD từ mã nguồn và định nghĩa workflow đến runner, dependency, secret và artifact phát hành.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Nhận diện metadata, tham số, output và nội dung repository có thể bị đối thủ kiểm soát.
- Phân biệt chèn lệnh shell, chèn đối số, thực thi mã từ repository và giả mạo dữ liệu truyền giữa các job.
- Vẽ đường đi từ nguồn dữ liệu qua ranh giới tin cậy đến sink có khả năng thực thi hoặc sử dụng đặc quyền.
- Viết workflow xử lý đầu vào bằng biến môi trường, API truyền đối số, allowlist và kiểm tra kiểu dữ liệu phù hợp.
- Giới hạn tác động khi mã chưa tin cậy chạy trong runner, đồng thời lưu bằng chứng để kiểm toán và điều tra.

## 1. Phạm vi của mối đe dọa

### Dữ liệu nào cần được xem là chưa tin cậy?

Một dữ liệu được xem là chưa tin cậy khi người có quyền thấp hơn hoặc một hệ thống bên ngoài có thể tác động đến giá trị của nó mà không đi qua kiểm soát tương ứng với mức đặc quyền của job sử dụng dữ liệu. Nguồn dữ liệu không cần đến trực tiếp từ một biểu mẫu web. Nội dung trong repository cũng có thể là đầu vào chưa tin cậy nếu pull request đến từ người đóng góp, bot hoặc nhánh chưa được xem xét.

| Nhóm đầu vào | Ví dụ | Cách dữ liệu có thể bị kiểm soát |
|---|---|---|
| Metadata sự kiện | Tiêu đề và nội dung pull request, bình luận issue, tên nhánh, tag, thông điệp commit, tên người gửi, nhãn | Người đóng góp hoặc automation tạo sự kiện có thể đặt giá trị tùy ý trong phạm vi nền tảng cho phép |
| Tham số chạy | Input của workflow thủ công, lựa chọn môi trường, phiên bản phát hành, tên image, đường dẫn hoặc bộ lọc kiểm thử | Người khởi chạy, API client hoặc quy trình gọi workflow truyền giá trị |
| Biến và output | Biến môi trường, output của step/job, matrix, giá trị từ webhook hoặc job trước | Một bước xử lý dữ liệu không tin cậy có thể ghi giá trị được bước sau sử dụng |
| Nội dung repository | Script, Makefile, package manifest, build file, Dockerfile, action metadata, cấu hình test, submodule | Pull request hoặc dependency có thể thay đổi nội dung được runner tải và thực thi |
| Dữ liệu phát sinh | Tên file, đường dẫn, log, tên artifact, thông tin từ công cụ quét, báo cáo kiểm thử | Công cụ bên ngoài hoặc nội dung mã nguồn có thể tạo dữ liệu chứa ký tự đặc biệt, nhiều dòng hoặc cấu trúc bất ngờ |

Không nên suy luận rằng một giá trị là an toàn chỉ vì nó được nền tảng CI cung cấp dưới dạng một trường metadata. Nền tảng có thể xác thực ai gửi sự kiện, nhưng không bảo đảm nội dung tiêu đề, bình luận, tên nhánh hoặc tham số là an toàn để chèn vào shell.

### Phân biệt các kiểu tấn công liên quan

- **Chèn lệnh (command injection):** dữ liệu làm thay đổi cú pháp của shell hoặc lệnh được thực thi, khiến shell chạy thêm lệnh ngoài ý định.
- **Chèn đối số (argument injection):** dữ liệu không tạo cú pháp shell mới nhưng bị công cụ đích diễn giải thành tùy chọn hoặc đối số có ý nghĩa nguy hiểm. Ví dụ, một tên tệp bắt đầu bằng dấu gạch ngang có thể bị hiểu là cờ của chương trình nếu không có cách phân tách đối số.
- **Thực thi mã từ repository:** runner chạy script, hook, plugin hoặc tác vụ build do repository hoặc dependency cung cấp. Đây là đường thực thi mã, kể cả khi không có chuỗi lệnh bị chèn vào shell.
- **Giả mạo output hoặc workflow command:** dữ liệu đầu ra bị hiểu nhầm là chỉ thị điều khiển, biến môi trường hoặc output mới, làm thay đổi bước chạy sau.

Các kiểu này có thể kết hợp. Chẳng hạn, một tên artifact được tạo từ metadata có thể đi vào lệnh shell, sau đó output được ghi vào tệp điều khiển và job triển khai dùng giá trị đó để chọn tài nguyên đích.

## 2. Mô hình đe dọa: từ nguồn dữ liệu đến điểm thực thi

Khi phân tích một workflow, hãy xác định ít nhất bốn thành phần:

1. **Nguồn (source):** nơi dữ liệu xuất hiện lần đầu, chẳng hạn pull request, input thủ công, API hoặc tệp do người đóng góp sửa.
2. **Biến đổi (transformation):** template, nối chuỗi, giải mã, chuẩn hóa, ghép đường dẫn, tạo JSON, ghi output hoặc chuyển qua biến môi trường.
3. **Điểm sử dụng (sink):** shell, chương trình nhận đối số, trình thông dịch, lệnh build, cơ chế workflow command, API triển khai hoặc bộ phân giải đường dẫn có quyền.
4. **Quyền và tác động (privilege and impact):** token, secret, quyền ghi registry, quyền cloud, quyền truy cập runner và môi trường mà job có thể tác động.

```mermaid
flowchart LR
    S[Metadata / input / repository] --> T[Template, biến môi trường, output]
    T --> Q{Kiểm soát dữ liệu và ranh giới?}
    Q -->|Thiếu kiểm soát| X[Shell / tool / workflow command]
    Q -->|Có kiểm soát phù hợp| V[Giá trị đã xác thực theo ngữ cảnh]
    V --> X
    X --> R[Runner và quyền của job]
    R --> I[Secret, registry, cloud, artifact, môi trường]
```

Sơ đồ nhấn mạnh rằng kiểm tra dữ liệu ở một bước không tự động bảo vệ mọi sink phía sau. Một chuỗi đã được kiểm tra là tên môi trường vẫn có thể không an toàn nếu được ghép vào shell. Một giá trị đã được quote để tránh shell injection vẫn có thể bị công cụ đích hiểu là tùy chọn nguy hiểm. Biện pháp cần phù hợp với cách sử dụng cuối cùng.

### Những điểm thường trở thành sink

- Trường `run` hoặc lệnh shell trong workflow và composite action.
- `eval`, lệnh gọi shell qua chuỗi, template sinh script hoặc bộ thông dịch nhận mã nguồn động.
- Công cụ build, test, deploy, package manager, script hook và plugin được gọi trong runner.
- Ghi dữ liệu vào tệp điều khiển như tệp environment/output của nền tảng CI.
- Đường dẫn file, tên archive, tên image, URL tải xuống hoặc tham số chọn môi trường được chuyển vào công cụ có quyền cao.
- Bước ghi artifact hoặc triển khai, nơi dữ liệu có thể quyết định nội dung hay đích phát hành.

Đừng chỉ tìm các lệnh `bash` hoặc `sh`. PowerShell, Python, Node.js, Make, trình build và công cụ tùy chỉnh đều có thể trở thành điểm thực thi nếu chúng diễn giải dữ liệu thành mã hoặc tham số điều khiển.

## 3. Các đường tấn công thường gặp

### Ghép trực tiếp metadata vào lệnh shell

Trong GitHub Actions, biểu thức `${{ ... }}` được thay thế trước khi shell chạy. Nếu một trường do người đóng góp kiểm soát được chèn trực tiếp vào khối `run`, ký tự đặc biệt trong giá trị có thể trở thành cú pháp shell.

Ví dụ không an toàn:

```yaml
- name: In tiêu đề pull request
  run: |
    printf '%s\n' "${{ github.event.pull_request.title }}"
```

Nếu tiêu đề chứa cú pháp shell như command substitution, nội dung được chèn vào script có thể bị shell diễn giải. Việc đặt biểu thức trong dấu ngoặc kép ở YAML không giải quyết vấn đề, vì shell nhìn thấy văn bản sau khi nền tảng đã thay thế biểu thức.

Một cách xử lý an toàn hơn là chuyển giá trị qua biến môi trường, rồi dùng biến như dữ liệu:

```yaml
- name: In tiêu đề pull request
  env:
    PR_TITLE: ${{ github.event.pull_request.title }}
  run: |
    printf '%s\n' "$PR_TITLE"
```

Trong ví dụ này, runner chuyển giá trị vào môi trường của tiến trình. Shell không phân tích lại nội dung của giá trị biến như cú pháp lệnh khi mở rộng biến thông thường. Vẫn phải giữ dấu ngoặc kép, dùng định dạng `printf` cố định và tránh đưa biến vào `eval`, `sh -c`, `bash -c` hoặc một lệnh tạo mã động. Quy tắc quote phải được viết đúng cho shell đang dùng; ví dụ trên giả định shell kiểu Bash.

### Chuyển dữ liệu thành đối số của chương trình

Ngay cả khi không có shell injection, một giá trị có thể bị hiểu thành tùy chọn của chương trình. Ví dụ, công cụ nhận tên file hoặc tên branch làm đối số có thể diễn giải chuỗi bắt đầu bằng `-` thành flag. Với công cụ hỗ trợ dấu phân cách `--`, dùng nó để kết thúc danh sách tùy chọn trước khi truyền giá trị do người dùng kiểm soát:

```bash
tool -- "$UNTRUSTED_PATH"
```

Không phải chương trình nào cũng hỗ trợ `--`; hãy kiểm tra giao diện của công cụ cụ thể. Với mã Python hoặc Node.js, ưu tiên API nhận danh sách đối số riêng thay vì nối chuỗi lệnh cho shell:

```python
import subprocess

subprocess.run(["scanner", "--format", "json", "--", user_supplied_path], check=True)
```

```javascript
import { execFile } from "node:child_process";

execFile("scanner", ["--format", "json", "--", userSuppliedPath], (error, stdout) => {
  if (error) throw error;
  process.stdout.write(stdout);
});
```

API truyền mảng đối số ngăn shell phân tích chuỗi lệnh, nhưng không tự bảo đảm đối số hợp lệ với logic của chương trình. Vẫn cần allowlist, giới hạn độ dài, kiểm tra đường dẫn và xác định rõ chương trình được phép làm gì.

### Dùng eval hoặc tạo lệnh động

Các mẫu như `eval "$VALUE"`, `sh -c "$COMMAND"`, `bash -c "$INPUT"`, `exec($value)` hoặc dựng một đoạn script từ dữ liệu biến dữ liệu thành mã. Tránh các mẫu này trong pipeline. Nếu cần lựa chọn hành động, ánh xạ một giá trị đã kiểm tra sang một lệnh cố định:

```bash
case "$TARGET_ENV" in
  staging) deploy-staging ;;
  production) deploy-production ;;
  *) printf '%s\n' "Môi trường không hợp lệ" >&2; exit 1 ;;
esac
```

Danh sách giá trị cho phép phải được xác định trong mã hoặc chính sách được bảo vệ. Không để input tự cung cấp tên lệnh, đường dẫn thực thi hoặc đoạn tham số tùy ý.

### Ghi metadata vào output hoặc tệp điều khiển

Nhiều nền tảng CI cho phép một bước ghi biến môi trường hoặc output để bước sau sử dụng. Trên GitHub Actions, các tệp như `GITHUB_ENV` và `GITHUB_OUTPUT` là giao diện điều khiển của runner. Nếu ghi trực tiếp dữ liệu nhiều dòng hoặc dữ liệu chứa dấu phân cách mà không có định dạng an toàn, nội dung có thể bị hiểu thành nhiều mục điều khiển ngoài dự kiến.

Ví dụ rủi ro là ghi thẳng một tiêu đề pull request vào tệp output theo định dạng `key=value` mà không xác nhận rằng giá trị chỉ có một dòng. Kẻ tấn công có thể thử đưa newline và một dòng mới vào để tạo output khác. Cách phòng vệ gồm:

- Xác định schema output cố định, tên key cố định và kiểu dữ liệu mong đợi.
- Với giá trị một dòng, từ chối newline hoặc mã hóa giá trị theo định dạng một dòng như JSON compact hoặc base64 trước khi ghi.
- Với dữ liệu nhiều dòng, dùng cơ chế delimiter theo hướng dẫn nền tảng, tạo delimiter ngẫu nhiên đủ mạnh và xác nhận delimiter không xuất hiện trong dữ liệu.
- Không dùng nội dung output chưa xác thực để tạo lệnh, tên secret, tên môi trường hoặc quyền truy cập ở job sau.

Output từ job trước vẫn là dữ liệu cần kiểm tra. Việc nó đi qua cơ chế output chính thức chỉ bảo đảm cách truyền, không bảo đảm nội dung có nguồn gốc đáng tin cậy.

### Thực thi nội dung trong repository và dependency

Một pipeline có thể không hề ghép metadata vào shell nhưng vẫn chạy mã do pull request kiểm soát. Các ví dụ gồm `npm` lifecycle scripts, Makefile, Gradle task, Maven plugin, script kiểm thử, Dockerfile, composite action hoặc script được tham chiếu trong repository. Khi runner checkout một revision chưa được tin cậy rồi chạy các thành phần này, chúng có thể thực thi lệnh với toàn bộ quyền mà job được cấp.

Do đó, “nội dung repository” là một nguồn đầu vào quan trọng trong mô hình đe dọa. Cần phân biệt job kiểm tra mã đóng góp với job phát hành. Job kiểm tra mã chưa tin cậy nên chạy trong runner cô lập, với token tối thiểu, không có secret production và không có quyền ghi vào registry phát hành. Chỉ revision đã qua review và security gate mới được đưa vào luồng phát hành có quyền cao.

### Kết hợp sự kiện đặc quyền với mã chưa tin cậy

Một cấu hình nguy hiểm là workflow được kích hoạt trong ngữ cảnh có quyền cao, sau đó checkout và chạy mã từ pull request chưa tin cậy. Trong GitHub Actions, cần đặc biệt xem xét việc dùng `pull_request_target`: sự kiện này chạy workflow theo ngữ cảnh của repository đích và có thể có quyền hoặc secret rộng hơn luồng `pull_request`. Nếu workflow đó checkout mã của pull request rồi chạy script hoặc action từ mã đó, mã chưa tin cậy có thể được thực thi trong môi trường đặc quyền.

Hãy giữ workflow xử lý metadata hoặc quản lý nhãn trong ngữ cảnh đặc quyền tách khỏi bước chạy mã đóng góp. Không checkout và thực thi head của pull request chưa tin cậy trong job đang có token ghi, secret hoặc quyền triển khai. Nếu cần kiểm tra mã, chuyển việc đó sang luồng ít quyền và runner riêng.

## 4. Phân tích rủi ro theo ranh giới tin cậy

| Ranh giới | Tình huống đe dọa | Tác động có thể xảy ra | Kiểm soát ưu tiên |
|---|---|---|---|
| Người đóng góp → sự kiện CI | Tiêu đề, comment, ref hoặc tham số chứa dữ liệu độc hại | Chèn lệnh, điều khiển luồng hoặc tạo input bất thường | Xem metadata là dữ liệu chưa tin cậy; truyền qua biến/API; xác thực schema và allowlist |
| Sự kiện → workflow | Biểu thức được ghép trực tiếp vào `run` hoặc cấu hình động | Shell thực thi cú pháp do người gửi sự kiện kiểm soát | Không nội suy trực tiếp vào script; dùng biến môi trường hoặc dữ liệu có cấu trúc; tránh eval |
| Workflow → runner | Job checkout và chạy script từ revision chưa tin cậy | Thực thi mã tùy ý trên runner | Tách workflow và runner theo mức tin cậy; token tối thiểu; không cấp secret nhạy cảm |
| Step → output/job tiếp theo | Dữ liệu nhiều dòng hoặc output bị giả mạo | Thay đổi biến, output hoặc quyết định của job sau | Schema cố định, encoding an toàn, delimiter được kiểm soát và xác thực lại ở nơi sử dụng |
| Runner → secret và cloud | Mã độc chạy trong job có quyền cao | Lộ secret, chiếm quyền cloud, sửa registry hoặc triển khai trái phép | Workload identity riêng, token ngắn hạn, quyền tối thiểu, tách build/deploy |
| Artifact → phát hành | Tên hoặc metadata artifact được dùng thay cho định danh nội dung | Phát hành sai artifact hoặc thay thế artifact sau kiểm tra | Dùng digest bất biến, provenance, chữ ký và phê duyệt gắn với digest |

### Xem xét theo tác động bảo mật

Một đường chèn lệnh có thể ảnh hưởng nhiều thuộc tính bảo mật cùng lúc:

- **Bí mật:** mã độc đọc biến môi trường, secret, token hoặc dữ liệu trong workspace rồi gửi ra ngoài.
- **Toàn vẹn:** mã độc thay đổi mã nguồn, kết quả kiểm thử, artifact, manifest hoặc cấu hình triển khai.
- **Tính sẵn sàng:** lệnh phá hoại workspace, làm cạn tài nguyên runner, xóa artifact hoặc gây gián đoạn quy trình phát hành.
- **Định danh và kiểm toán:** một job dùng danh tính máy có quyền cao nhưng nhật ký chỉ thể hiện người kích hoạt, khiến khó xác định principal thực thi và hành động thực tế.

Mức độ nghiêm trọng phụ thuộc vào quyền của job, độ nhạy cảm của secret, khả năng truy cập mạng, tính cô lập của runner và phạm vi tài nguyên mà token có thể sửa đổi. Cùng một lỗi chèn lệnh trong job lint chỉ đọc có thể có tác động thấp hơn rất nhiều so với lỗi trong job deploy production.

## 5. Biện pháp phòng vệ theo vòng đời pipeline

### Tại nguồn: xác định và giới hạn đầu vào

- Lập danh sách các trường metadata và tham số được workflow sử dụng. Ghi rõ ai có thể đặt từng giá trị và sự kiện nào mang giá trị đó vào pipeline.
- Xác định kiểu dữ liệu, độ dài tối đa, tập ký tự và miền giá trị hợp lệ. Với môi trường, region, action hoặc tên tài nguyên, dùng allowlist cố định.
- Không dùng tên hiển thị, email commit hoặc metadata do người dùng tự khai báo làm căn cứ cấp quyền.
- Với tham số nhạy cảm, lấy giá trị từ cấu hình được bảo vệ hoặc danh tính đã xác thực thay vì tin vào input do người khởi chạy tự chọn.

### Khi truyền và biến đổi dữ liệu

- Tránh nội suy trực tiếp biểu thức hoặc metadata vào script shell. Truyền dữ liệu qua biến môi trường hoặc tệp dữ liệu có cấu trúc.
- Luôn quote biến theo đúng shell, dùng format string cố định và không bật lại bộ phân tích shell qua `eval`, `sh -c` hay `bash -c`.
- Ưu tiên API nhận đối số dạng mảng. Dùng dấu kết thúc tùy chọn `--` khi công cụ hỗ trợ và khi đối số có thể bắt đầu bằng dấu gạch ngang.
- Phân biệt kiểm tra cú pháp với kiểm tra ngữ nghĩa. Một chuỗi có thể hợp lệ về ký tự nhưng vẫn trỏ đến môi trường hoặc tài nguyên không được phép.
- Chuẩn hóa đường dẫn và kiểm tra nó nằm trong thư mục được phép trước khi đọc, ghi hoặc giải nén. Cần tính đến symlink và đường dẫn tương đối khi kiểm soát đường dẫn do người dùng cung cấp.
- Xác thực lại output ở ranh giới job. Không mặc định output của job trước là đáng tin chỉ vì nó được lưu trong biến output của nền tảng.

### Tại workflow và control plane

- Giữ quyền token ở mức tối thiểu và chỉ bật quyền cần thiết trong job cần dùng. Không cấp quyền ghi repository hoặc triển khai cho job xử lý pull request chưa tin cậy.
- Xem xét từng trigger, đặc biệt các trigger có thể chạy trong ngữ cảnh đặc quyền. Bảo vệ điều kiện chạy job bằng trạng thái review, nhánh được bảo vệ và environment approval.
- Không thực thi mã head của pull request chưa tin cậy trong workflow có secret hoặc token đặc quyền.
- Ghim action, reusable workflow và dependency quan trọng bằng phiên bản hoặc digest bất biến; review thay đổi trong workflow và script build như thay đổi mã có thể thực thi.
- Dùng schema rõ ràng cho input và output. Kiểu `choice` hoặc kiểm tra giao diện chỉ giúp giảm lỗi nhập liệu, không thay thế xác thực ở phía thực thi.

### Tại runner và hệ thống đích

- Dùng runner tạm thời hoặc workspace được làm sạch sau mỗi job; tách runner xử lý mã chưa tin cậy khỏi runner có quyền phát hành.
- Giới hạn quyền truy cập mạng, filesystem, Docker socket, metadata service và credential có sẵn trên máy runner.
- Dùng workload identity và token ngắn hạn, giới hạn issuer, audience, repository, ref, workflow và environment phù hợp.
- Chỉ job deploy mới có quyền triển khai; job build không được giữ credential có thể sửa production.
- Bảo vệ log, artifact và provenance khỏi sửa đổi bởi chính job đang được kiểm tra. Ghi nhận principal thực thi từ identity provider và hệ thống đích.

### Phát hiện và xác minh

- Rà soát workflow để tìm biểu thức `${{ ... }}` trong khối `run`, nối chuỗi lệnh, `eval`, `sh -c`, script động và ghi output từ dữ liệu chưa xác thực.
- Dùng công cụ phân tích workflow, secret scanning và kiểm tra cấu hình để phát hiện quyền quá rộng hoặc luồng chạy mã chưa tin cậy trong job đặc quyền.
- Tạo kiểm thử đối kháng với chuỗi có dấu nháy, newline, dấu phân cách, ký tự shell và tên bắt đầu bằng dấu gạch ngang. Kiểm tra rằng dữ liệu được xử lý như dữ liệu và không làm phát sinh lệnh hay output mới.
- Xác minh rằng job kiểm tra pull request không thể đọc secret, lấy token triển khai hoặc ghi artifact phát hành.
- Theo dõi các lần cấp token, truy cập secret, ghi registry và triển khai để phát hiện hành động không phù hợp với danh tính hoặc giai đoạn pipeline.

## 6. Ví dụ thực tế: xử lý tiêu đề pull request an toàn

Giả sử một workflow muốn đưa tiêu đề pull request vào báo cáo kiểm thử. Người đóng góp có thể đặt tiêu đề tùy ý. Workflow ban đầu nội suy trực tiếp tiêu đề vào `run`, tạo ra nguy cơ shell injection. Cách sửa cần giải quyết cả việc truyền dữ liệu, quyền của job và đầu ra.

Ví dụ workflow đã chỉnh:

```yaml
name: Validate pull request

on:
  pull_request:

permissions:
  contents: read

jobs:
  report:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Ghi nhận tiêu đề như dữ liệu
        env:
          PR_TITLE: ${{ github.event.pull_request.title }}
        run: |
          printf '%s\n' "$PR_TITLE" > pr-title.txt
          python - <<'PY'
          import json
          import os

          title = os.environ["PR_TITLE"]
          with open("pr-report.json", "w", encoding="utf-8") as report:
              json.dump({"title": title}, report, ensure_ascii=False)
          PY
```

Các điểm cần lưu ý:

1. Biểu thức lấy tiêu đề được đặt trong `env`; giá trị đi vào tiến trình dưới dạng dữ liệu thay vì được chèn vào cú pháp shell.
2. Shell dùng biến có quote và `printf` với format cố định. Script Python đọc biến môi trường và ghi JSON qua thư viện, không tạo câu lệnh shell từ tiêu đề.
3. Job chỉ có quyền đọc nội dung repository. Workflow này không cần secret production, quyền ghi registry hoặc quyền deploy.
4. Nếu báo cáo được chuyển cho job khác, job nhận phải kiểm tra schema JSON và không dùng trường `title` làm lệnh, tên môi trường hoặc đường dẫn tùy ý.

Đây là ví dụ minh họa cách truyền một trường dữ liệu. Trong workflow thực tế, hãy xem xét cả mã được checkout, action được gọi, quyền mặc định của repository và runner. Nếu không cần checkout mã để tạo báo cáo, không thêm bước checkout. Nếu cần kiểm thử mã pull request, thực hiện trong job riêng có quyền tối thiểu và runner cô lập.

## 7. Quy trình lập threat model cho một workflow

Có thể thực hiện theo các bước sau trong review thiết kế hoặc khi điều tra một pipeline:

1. **Khoanh vùng tài sản.** Liệt kê secret, token, artifact, registry, tài khoản cloud, môi trường triển khai và dữ liệu trong workspace mà workflow có thể truy cập.
2. **Liệt kê trigger và principal.** Xác định sự kiện nào kích hoạt workflow, ai có thể tạo sự kiện, ai có thể chạy thủ công và workflow dùng quyền của repository hoặc environment nào.
3. **Đánh dấu nguồn chưa tin cậy.** Ghi nhận metadata, tham số, output, nội dung repository, dependency và dữ liệu từ hệ thống bên ngoài.
4. **Lần theo đường đi.** Theo từng giá trị từ source qua template, biến, tệp, output và bước trung gian đến shell, tool, API hoặc bộ phân giải đường dẫn.
5. **Xác định sink và đặc quyền.** Với mỗi sink, ghi rõ runner, shell, công cụ, token, secret, quyền mạng và tài nguyên đích mà lệnh có thể tác động.
6. **Đưa ra abuse case.** Mô tả cách một người đóng góp có thể đưa dữ liệu độc hại vào workflow, làm dữ liệu trở thành lệnh hoặc tham số điều khiển và đạt tác động gì.
7. **Chọn kiểm soát và bằng chứng.** Quy định cách truyền dữ liệu, allowlist, quyền tối thiểu, cách ly runner, security gate, log và kiểm thử đối kháng.
8. **Đánh giá rủi ro còn lại.** Ghi rõ giả định, giới hạn của nền tảng, chủ sở hữu xử lý và điều kiện phải dừng phát hành.

Ví dụ bảng ghi nhận trong một buổi threat modeling:

| Trường | Nội dung mẫu |
|---|---|
| Tài sản | Token có quyền ghi package registry |
| Nguồn | Tiêu đề pull request từ fork |
| Đường đi | Event metadata → biểu thức workflow → shell `run` |
| Sink | Shell trên runner có token ghi registry |
| Abuse case | Tiêu đề chứa cú pháp shell, khiến runner thực thi lệnh bổ sung |
| Tác động | Đọc token hoặc thay đổi package nếu token khả dụng trong job |
| Kiểm soát | Truyền qua env, quote đúng shell, loại bỏ quyền ghi, không cấp secret cho job PR |
| Bằng chứng | Review workflow, kiểm thử chuỗi đối kháng, log quyền token và xác minh không truy cập registry ghi |

## 8. Checklist trước khi đưa workflow vào sử dụng

- [ ] Đã liệt kê metadata, tham số, output, file và dependency có thể bị người đóng góp hoặc hệ thống ngoài kiểm soát.
- [ ] Không nội suy trực tiếp dữ liệu chưa tin cậy vào script shell hoặc mã nguồn động.
- [ ] Không dùng `eval`, `sh -c`, `bash -c` hoặc API thực thi chuỗi với dữ liệu bên ngoài.
- [ ] Biến shell được quote theo đúng shell; chương trình nhận đối số qua API dạng mảng khi có thể.
- [ ] Input dùng schema, giới hạn độ dài và allowlist phù hợp với ngữ nghĩa; lựa chọn môi trường không do dữ liệu tùy ý quyết định.
- [ ] Output và tệp điều khiển có định dạng rõ ràng; dữ liệu nhiều dòng được xử lý an toàn và được xác thực lại ở nơi sử dụng.
- [ ] Workflow không chạy mã pull request chưa tin cậy trong job có secret hoặc quyền cao.
- [ ] Job kiểm tra mã có token tối thiểu, runner cô lập và không có quyền ghi artifact phát hành hoặc triển khai.
- [ ] Job đặc quyền dùng workload identity riêng, token ngắn hạn và quyền đúng tài nguyên.
- [ ] Đã kiểm thử với dữ liệu có dấu nháy, newline, ký tự shell, delimiter và đối số bắt đầu bằng dấu gạch ngang.
- [ ] Log và provenance cho phép truy vết trigger, commit, workflow revision, principal thực thi và artifact được tạo.

Rủi ro chèn lệnh trong CI/CD thường xuất hiện khi dữ liệu đi qua nhiều lớp xử lý và cuối cùng được diễn giải như mã hoặc chỉ thị. Threat model hiệu quả phải nối được nguồn dữ liệu, bước biến đổi, sink và đặc quyền của job. Khi pipeline truyền dữ liệu theo đúng ngữ cảnh, tách luồng mã chưa tin cậy khỏi luồng phát hành và giới hạn quyền runner, một đầu vào độc hại sẽ khó chuyển thành hành động có đặc quyền hoặc làm sai lệch artifact phát hành.
