# Giữ logic thực thi dễ xem xét và tránh sinh lệnh quá động

Cấu hình pipeline CI/CD quyết định mã nào được chạy, chạy trong môi trường nào, nhận quyền gì và có thể đưa artifact đến đâu. Một cấu hình khó đọc hoặc tạo lệnh từ dữ liệu đầu vào một cách quá linh hoạt có thể che giấu hành vi nguy hiểm, làm sai lệch kết quả review và mở đường cho việc thực thi ngoài dự kiến. Vì vậy, cấu hình pipeline cần thể hiện rõ luồng điều khiển, quyền và các lệnh quan trọng; những giá trị thay đổi theo đầu vào phải được kiểm tra và truyền dưới dạng dữ liệu.

Giữ logic dễ xem xét không có nghĩa là mọi cấu hình phải dài hoặc lặp lại. Có thể dùng workflow dùng chung, template và tham số hóa để giảm trùng lặp, miễn là người review vẫn xác định được hành vi thực tế sau khi các phần dùng chung được áp dụng. Mục tiêu là mỗi thay đổi đều có thể được hiểu, kiểm tra và truy nguyên trước khi pipeline thực thi.

## 1. Vì sao khả năng xem xét cấu hình là một kiểm soát bảo mật

Pipeline thường chạy với quyền truy cập repository, registry, secret manager và môi trường triển khai. Một thay đổi nhỏ trong biểu thức điều kiện, script hoặc tham số có thể làm một job chạy trên sự kiện khác, bỏ qua security gate hoặc sử dụng credential trong ngữ cảnh không dự kiến. Nếu cấu hình chứa nhiều lớp nội suy, lệnh được ghép từ chuỗi hoặc bước thực thi được tạo động, người review khó xác định chính xác điều gì sẽ chạy.

Các vấn đề thường gặp gồm:

- Một biến do pull request hoặc commit message kiểm soát được ghép trực tiếp vào lệnh shell.
- Một bước dùng `eval`, `source` hoặc cơ chế tương tự để diễn giải dữ liệu thành mã thực thi.
- Một script được tải từ URL không cố định rồi chạy ngay trong runner.
- Workflow gọi action, plugin hoặc script theo nhãn phiên bản có thể thay đổi mà không được review kỹ.
- Điều kiện chạy job được tạo từ chuỗi phức tạp, khó xác định trường hợp nào được phép phát hành.
- Một template dùng chung ẩn quyền, secret hoặc bước triển khai phía sau tham số đầu vào.
- Cấu hình ma trận hoặc danh sách bước được tạo từ dữ liệu không tin cậy, khiến phạm vi thực thi thay đổi ngoài dự kiến.
- Lệnh được chia thành nhiều lớp gọi gián tiếp nên log và review khó chỉ ra chương trình cuối cùng đã thực thi.

Khả năng xem xét là một phần của phòng vệ nhiều lớp. Review có chất lượng giúp phát hiện thay đổi quyền, luồng điều khiển và cách xử lý dữ liệu trước khi chúng tác động đến runner. Cấu hình rõ ràng cũng hỗ trợ kiểm toán sau sự cố vì có thể xác định job nào chạy, điều kiện nào được thỏa mãn và lệnh nào đã được gọi.

## 2. Nguyên tắc thiết kế cấu hình dễ hiểu

Một cấu hình tốt thể hiện được ý định của pipeline bằng các bước có tên rõ, đầu vào xác định và quyền giới hạn. Người review cần trả lời được: job chạy khi nào, trên mã nào, trong runner nào, dùng quyền gì, thực hiện lệnh nào, tạo ra dữ liệu gì và bước tiếp theo dựa vào bằng chứng nào.

Các nguyên tắc thực hành:

1. **Khai báo tường minh:** dùng tên job và bước mô tả hành động cụ thể, chẳng hạn `run_unit_tests` hoặc `verify_artifact_signature`.
2. **Giới hạn phạm vi:** mỗi job chỉ nhận quyền, secret và kết nối mạng cần cho nhiệm vụ của nó.
3. **Giữ lệnh ổn định:** câu lệnh và chương trình thực thi nên được xác định trong repository hoặc một nguồn đã được kiểm soát, thay vì ghép từ chuỗi đầu vào tùy ý.
4. **Tách dữ liệu khỏi mã:** truyền tham số qua cơ chế dữ liệu, không nội suy trực tiếp vào đoạn mã hoặc shell command.
5. **Điều kiện đơn giản:** biểu thức quyết định phát hành nên ngắn, dễ đọc và có thể kiểm thử theo từng trường hợp.
6. **Phụ thuộc có thể truy nguyên:** ghim phiên bản action, plugin, image và workflow dùng chung theo định danh bất biến hoặc revision đã xác minh.
7. **Giảm bất ngờ:** tránh bước có tác dụng phụ ẩn, lệnh tải và chạy mã không rõ nguồn hoặc script tự sửa cấu hình đang thực thi.
8. **Có thể tái lập:** ghi nhận phiên bản công cụ, đầu vào và artifact digest để giải thích kết quả của một lần chạy.

Tên bước nên mô tả điều xảy ra thay vì chỉ ghi một từ chung như `run`, `process` hoặc `deploy`. Nếu một bước làm nhiều việc có quyền khác nhau, hãy cân nhắc tách thành các bước hoặc job để ranh giới quyền và bằng chứng rõ hơn.

## 3. Giữ luồng điều khiển tường minh

Luồng điều khiển của pipeline gồm trigger, điều kiện, phụ thuộc giữa job, ma trận chạy và các bước kết thúc. Cấu hình nên làm rõ đường đi từ kiểm tra mã đến build, xác minh và triển khai. Tránh để một biến hoặc biểu thức không rõ nguồn tự quyết định toàn bộ luồng phát hành.

Ví dụ mô hình khái quát:

```mermaid
flowchart TD
    A[Commit hoặc pull request] --> B{Sự kiện được phép?}
    B -- Không --> X[Kết thúc không phát hành]
    B -- Có --> C[Kiểm tra mã và workflow]
    C --> D{Các kiểm tra bắt buộc đạt?}
    D -- Không --> X
    D -- Có --> E[Build từ commit đã xác định]
    E --> F[Xác minh artifact và provenance]
    F --> G{Đạt chính sách phát hành?}
    G -- Không --> X
    G -- Có --> H[Phê duyệt môi trường]
    H --> I[Triển khai đúng digest]
```

Điều kiện trigger và điều kiện triển khai cần được phân biệt. Một pull request có thể được phép chạy test nhưng không được phép nhận secret phát hành hoặc deploy production. Job triển khai cần kiểm tra trạng thái nhánh, sự kiện, môi trường và phê duyệt theo chính sách. Không nên dùng một cờ do job trước tự đặt như `deploy=true` làm căn cứ duy nhất để cấp quyền triển khai.

Khi điều kiện có nhiều nhánh, hãy trình bày rõ từng trường hợp. Với logic phức tạp, tách điều kiện thành job xác minh hoặc policy check có tên rõ ràng, tạo đầu ra có kiểu và lưu kết quả. Không gom nhiều quyết định bảo mật vào một biểu thức dài khiến reviewer không thể dễ dàng xác định trường hợp biên.

## 4. Tránh sinh lệnh shell từ dữ liệu đầu vào

Rủi ro phổ biến nhất của lệnh động là dữ liệu được hiểu như một phần của cú pháp thực thi. Các giá trị có thể đến từ tên nhánh, tên tag, commit message, input của workflow, file manifest, artifact hoặc đầu ra của công cụ. Ngay cả dữ liệu có vẻ vô hại như tên package hay đường dẫn cũng cần được xử lý theo đúng ngữ cảnh.

Ví dụ không an toàn:

```sh
# Không an toàn: ghép dữ liệu vào lệnh rồi yêu cầu shell diễn giải lại
eval "deploy-tool --environment $TARGET_ENV --package $PACKAGE_NAME"
```

Trong trường hợp này, `TARGET_ENV` hoặc `PACKAGE_NAME` có thể chứa ký tự làm thay đổi cấu trúc lệnh. `eval` buộc shell phân tích chuỗi thêm một lần, khiến việc trích dẫn và kiểm soát dữ liệu trở nên khó khăn.

Hãy truyền giá trị bằng tham số riêng và kiểm tra theo allowlist:

```sh
#!/bin/sh
set -eu

case "$TARGET_ENV" in
  staging|production) ;;
  *)
    printf '%s\n' 'Environment is not allowed' >&2
    exit 2
    ;;
esac

case "$PACKAGE_NAME" in
  service-api|service-web) ;;
  *)
    printf '%s\n' 'Package is not allowed' >&2
    exit 2
    ;;
esac

deploy-tool --environment "$TARGET_ENV" --package "$PACKAGE_NAME"
```

Ví dụ này minh họa cách tách tham số và giới hạn giá trị. Trong triển khai thật, allowlist cần lấy từ chính sách đã được review hoặc cấu hình tin cậy; không lấy danh sách cho phép từ cùng một đầu vào đang cần xác minh. Nếu công cụ hỗ trợ API hoặc tham số có kiểu, ưu tiên giao diện đó thay vì xây dựng chuỗi lệnh.

Các quy tắc cần nhớ:

- Không dùng `eval`, `source` hoặc thực thi nội dung của biến như mã.
- Không ghép trực tiếp dữ liệu không tin cậy vào lệnh, script, biểu thức template hoặc tên file thực thi.
- Dùng tham số riêng, trích dẫn đúng và kiểm tra kiểu/giá trị trước khi gọi chương trình.
- Giới hạn giá trị theo danh sách được phép khi phạm vi đầu vào đã biết, chẳng hạn tên môi trường hoặc tên package.
- Với đường dẫn, chuẩn hóa và xác nhận đường dẫn nằm trong thư mục dự kiến; từ chối traversal và đường dẫn không được phép.
- Với URL, giới hạn scheme và host; tránh tải mã thực thi từ địa chỉ do người dùng kiểm soát.
- Ghi log giá trị đã chuẩn hóa ở mức cần thiết, không ghi secret hoặc nội dung nhạy cảm.

Trích dẫn shell đúng không tự thay thế kiểm tra nghiệp vụ. Một giá trị được truyền an toàn vẫn có thể là môi trường hoặc package mà job không được phép sử dụng. Cần cả hai lớp: truyền dữ liệu đúng cách và xác thực giá trị theo chính sách.

## 5. Dùng tham số hóa mà không làm mất khả năng review

Tham số hóa giúp tái sử dụng workflow, nhưng tham số có thể thay đổi lệnh, quyền hoặc đường triển khai. Cần phân biệt tham số dữ liệu với tham số có thể làm thay đổi hành vi bảo mật.

| Loại tham số | Ví dụ | Cách kiểm soát |
|---|---|---|
| Giá trị dữ liệu | Phiên bản package, tên báo cáo, cờ chế độ test | Kiểm tra kiểu, độ dài, định dạng và giá trị cho phép |
| Lựa chọn có giới hạn | Môi trường `staging` hoặc `production` | Allowlist; điều kiện phê duyệt và quyền riêng theo môi trường |
| Tham số ảnh hưởng quyền | Có cấp token, quyền ghi registry hoặc deploy không | Không cho caller tùy ý bật; cố định trong workflow tin cậy và policy |
| Tham số chọn chương trình | Tên script, action, plugin hoặc image | Chọn từ danh sách đã review, ghim revision/digest và xác minh nguồn |
| Tham số thay đổi luồng | Danh sách job, lệnh, bước hoặc ma trận được tạo động | Giới hạn schema, kích thước, miền giá trị và điều kiện; review logic sinh ra |

Một workflow dùng chung nên khai báo rõ input bắt buộc, mặc định an toàn, kiểu dữ liệu và tập giá trị hợp lệ. Không cho người gọi truyền một chuỗi shell tùy ý hoặc đường dẫn script bất kỳ nếu workflow có thể chạy chuỗi đó với quyền cao. Nếu cần lựa chọn hành vi, dùng enum hoặc các nhánh có tên cố định.

Ví dụ pseudocode về tham số có giới hạn:

```yaml
workflow: deploy_service
inputs:
  environment:
    type: enum
    values: [staging, production]
  service:
    type: enum
    values: [api, web]
  artifact_digest:
    type: string
    required: true

policy:
  production_requires_approval: true
  deploy_command: fixed
  artifact_source: verified_registry
```

Đây là ví dụ mô tả, không phải cú pháp của một nền tảng cụ thể. Ý nghĩa là caller chỉ chọn trong các lựa chọn đã được xác định. Quyền production, nguồn artifact và lệnh triển khai vẫn do workflow cùng chính sách tin cậy kiểm soát.

## 6. Cẩn trọng với ma trận và cấu hình sinh động

Ma trận build hữu ích khi cần kiểm tra nhiều phiên bản runtime, hệ điều hành hoặc cấu hình. Tuy nhiên, nếu ma trận được tạo từ nội dung không tin cậy, số lượng job và giá trị đầu vào có thể tăng ngoài dự kiến, dẫn đến tiêu tốn tài nguyên, chạy trên runner không phù hợp hoặc mở rộng phạm vi kiểm tra.

Khi dùng ma trận:

- Xác định danh sách giá trị hợp lệ trong cấu hình tin cậy hoặc trong file được review.
- Giới hạn số tổ hợp tối đa và loại trừ tổ hợp không hỗ trợ.
- Không cho dữ liệu từ pull request tự thêm runner label, quyền, secret hoặc môi trường triển khai.
- Phân biệt ma trận kiểm thử với ma trận phát hành; ma trận phát hành phải được kiểm soát chặt hơn.
- Ghi rõ nguồn dữ liệu tạo ma trận và kiểm tra schema trước khi mở rộng thành job.
- Xử lý trường hợp danh sách rỗng, trùng lặp hoặc có giá trị bất thường theo cách xác định.

Nếu một file cấu hình do người đóng góp sửa có thể thêm job, hãy review file đó như mã thực thi. Không dùng kết quả sinh ma trận từ job không tin cậy để quyết định job đặc quyền sẽ chạy lệnh hoặc chọn môi trường nào.

## 7. Kiểm soát script, action, plugin và workflow dùng chung

Mỗi thành phần được gọi từ pipeline có thể thực thi mã trong phạm vi quyền của job. Vì vậy, cần biết nguồn và revision của action, plugin, container image, script tải ngoài và workflow tái sử dụng.

Thực hành cần có:

- Ghim action hoặc plugin vào commit/revision bất biến khi nền tảng hỗ trợ; không dựa vào nhãn thay đổi được cho các bước nhạy cảm.
- Ghim image bằng digest thay vì chỉ dùng tag có thể bị cập nhật.
- Review mã hoặc nguồn phát hành của script dùng chung; xác định chủ sở hữu và quy trình cập nhật.
- Lưu workflow dùng chung trong repository được bảo vệ, áp dụng review bắt buộc và versioning.
- Tránh tải script từ URL dạng `latest` rồi thực thi. Nếu phải tải công cụ, xác minh chữ ký hoặc checksum từ nguồn độc lập đáng tin và ghim phiên bản.
- Giới hạn quyền job khi gọi thành phần bên ngoài; không cấp secret sản xuất cho action chỉ để chạy kiểm tra thông thường.
- Kiểm tra thay đổi quyền hoặc hành vi khi nâng cấp dependency của workflow.

Một workflow dùng chung không nên ẩn hành vi nhạy cảm sau một input mơ hồ. Tên input, giá trị mặc định và tác dụng của nó cần được tài liệu hóa. Khi workflow dùng chung có quyền triển khai, repository gọi nó phải biết chính xác revision và policy nào được áp dụng.

## 8. Tách cấu hình, script và dữ liệu

Một cấu hình dễ review thường tách ba phần: khai báo luồng, script thực thi và dữ liệu đầu vào. Phần khai báo cho biết khi nào bước chạy và quyền nào được cấp. Script nằm trong repository được bảo vệ để có thể review như mã nguồn. Dữ liệu được truyền qua tham số hoặc file có schema, được xác minh trước khi dùng.

Ví dụ cấu trúc đơn giản:

```text
repository/
  .ci/
    workflows/
      verify.yml
      release.yml
    scripts/
      run-tests.sh
      verify-artifact.sh
      deploy-approved-digest.sh
    schemas/
      release-manifest.schema.json
```

Đường dẫn chỉ mang tính minh họa. Lợi ích của cách tổ chức này là reviewer có thể kiểm tra riêng workflow, script và schema. Khi script thay đổi, diff cho thấy lệnh thực thi thay đổi. Khi schema thay đổi, diff cho thấy hợp đồng dữ liệu thay đổi. Khi workflow thay đổi, reviewer có thể tập trung vào trigger, quyền và điều kiện.

Tránh sinh ra một script mới bằng cách nối nhiều đoạn chuỗi từ biến workflow nếu script có thể được lưu thành file và review trước. Nếu phải tạo file cấu hình hoặc script trong lúc chạy, chỉ tạo từ template cố định, dùng dữ liệu đã kiểm tra, giới hạn quyền file và không thực thi nội dung sinh ra nếu nguồn đầu vào chưa được tin cậy.

## 9. Xử lý đầu vào và biểu thức của nền tảng CI

Các nền tảng CI có cú pháp riêng cho biểu thức, biến môi trường và nội suy. Một giá trị an toàn trong YAML có thể trở nên nguy hiểm khi được chèn vào shell, template hoặc lệnh của một công cụ khác. Cần xác định chính xác giai đoạn mà biểu thức được đánh giá và ngữ cảnh mà giá trị được đưa vào.

Một số nguyên tắc chung:

- Đọc tài liệu nền tảng về cách biểu thức được mở rộng, cách truyền output và cách xử lý ký tự đặc biệt.
- Ưu tiên chuyển giá trị qua biến môi trường hoặc input có kiểu, rồi đọc như dữ liệu trong script; vẫn phải kiểm tra giá trị.
- Không đặt trực tiếp biểu thức có thể bị người dùng kiểm soát vào nội dung shell.
- Không sử dụng nội dung commit, tên branch hoặc input tùy ý làm một phần của biểu thức điều kiện đặc quyền nếu không chuẩn hóa và kiểm tra.
- Với file JSON/YAML được sinh, dùng serializer chuẩn thay vì tự nối chuỗi để tránh lỗi escaping và cấu trúc.
- Kiểm tra kết quả sau khi render template hoặc sinh cấu hình bằng parser và policy checker phù hợp.

Ví dụ minh họa rủi ro khi nội suy trực tiếp:

```yaml
# Pseudocode không an toàn: đầu vào có thể được mở rộng ngay trong shell
steps:
  - run: deploy-tool --ref "${{ untrusted_input }}"
```

Mẫu an toàn hơn là chuyển đầu vào vào biến môi trường, rồi xác thực và truyền như một tham số riêng trong script:

```yaml
# Pseudocode: cần kiểm tra cú pháp và cơ chế env theo nền tảng đang dùng
steps:
  - env:
      REQUESTED_REF: ${{ untrusted_input }}
    run: ./ci/verify-and-use-ref.sh
```

Script `verify-and-use-ref.sh` phải kiểm tra định dạng và chính sách của `REQUESTED_REF`, sau đó truyền giá trị như tham số dữ liệu. Chỉ chuyển sang biến môi trường không tự loại bỏ mọi rủi ro; giá trị vẫn cần được xác thực và không được đưa vào `eval` hoặc nội suy mã.

## 10. Kiểm tra cấu hình trước khi thực thi

Pipeline nên có bước kiểm tra cấu hình và script trước khi cho phép thay đổi đi vào nhánh được bảo vệ. Các kiểm tra này có thể gồm:

- Phân tích cú pháp YAML/JSON và kiểm tra schema.
- Lint workflow để phát hiện trường không hợp lệ, quyền quá rộng hoặc cách dùng nguy hiểm.
- Phát hiện lệnh có `eval`, tải và chạy script động, hoặc tham chiếu action không ghim revision.
- Kiểm tra quyền token, secret mapping, trigger và điều kiện môi trường.
- Kiểm tra đường dẫn script, nguồn image và phiên bản công cụ.
- So sánh cấu hình đã render với policy được phê duyệt.
- Chạy test cho script và policy check bằng dữ liệu hợp lệ, dữ liệu sai định dạng và dữ liệu biên.

Lint và policy check cũng có giới hạn. Một cảnh báo không tự cho biết toàn bộ hành vi, và một cấu hình vượt qua lint không chứng minh pipeline an toàn. Reviewer vẫn cần hiểu các bước đặc quyền, luồng dữ liệu và nguồn thành phần được gọi. Các kiểm tra tự động nên bổ sung cho review thủ công và kiểm toán quyền.

## 11. Review thay đổi pipeline theo rủi ro

Thay đổi workflow cần được review như thay đổi mã có thể điều khiển hệ thống. Mức độ review nên tăng khi thay đổi có thể tác động đến secret, quyền, artifact, registry hoặc môi trường triển khai.

Các thay đổi cần chú ý đặc biệt:

- Thêm hoặc thay đổi trigger, điều kiện và phụ thuộc giữa job.
- Mở rộng quyền token, thêm secret hoặc thay đổi danh tính OIDC.
- Đổi runner, image, network hoặc cách chia sẻ workspace/cache.
- Thêm action, plugin, script tải ngoài hoặc workflow dùng chung.
- Thay đổi cách tạo lệnh, xử lý input, sinh ma trận hoặc tạo file cấu hình.
- Bỏ qua, làm mềm hoặc thay đổi security gate.
- Thay đổi artifact source, digest, chữ ký, provenance hoặc bước triển khai.

Nên có chủ sở hữu cho workflow và quy định reviewer phù hợp. Thay đổi quyền hoặc đường phát hành có thể cần reviewer từ nhóm bảo mật hoặc nhóm vận hành nền tảng. Người tạo thay đổi không nên tự phê duyệt ngoại lệ bảo mật cho thay đổi của chính mình.

Một pull request tốt giải thích mục đích, hành vi trước và sau, nguồn đầu vào mới, quyền thay đổi, rủi ro và cách kiểm tra. Diff nên giữ phạm vi nhỏ để reviewer có thể xác định chính xác thay đổi. Nếu một template hoặc workflow dùng chung thay đổi, cần xác định những consumer bị ảnh hưởng và cách kiểm thử tương thích.

## 12. Ví dụ tổng hợp về cấu hình dễ review

Ví dụ dưới đây là pseudocode, nhằm thể hiện cách đặt tên, phân quyền và giữ lệnh ổn định. Cú pháp thực tế phải được điều chỉnh theo nền tảng CI/CD.

```yaml
jobs:
  validate:
    name: Validate source and workflow
    permissions:
      source: read
    runner: ephemeral-untrusted
    secrets: none
    steps:
      - name: Check workflow policy
        run: ./ci/check-workflow-policy.sh
      - name: Run tests
        run: ./ci/run-tests.sh

  build:
    name: Build reviewed commit
    needs: [validate]
    if: protected_source_event
    permissions:
      source: read
      artifact_registry: write_scoped
    runner: ephemeral-build
    steps:
      - name: Resolve locked dependencies
        run: ./ci/resolve-dependencies.sh
      - name: Build package
        run: ./ci/build-package.sh
      - name: Generate provenance
        run: ./ci/generate-provenance.sh

  deploy:
    name: Deploy verified artifact
    needs: [build]
    if: approved_release
    environment: production
    permissions:
      artifact_registry: read_scoped
      production_deploy: environment_scoped
    approval: required
    steps:
      - name: Verify artifact
        run: ./ci/verify-artifact.sh
      - name: Deploy exact digest
        run: ./ci/deploy-approved-digest.sh
```

Các lệnh được lưu thành script có thể review, còn workflow cho biết thứ tự, điều kiện và quyền. Trong hệ thống thực tế, `protected_source_event` và `approved_release` phải là điều kiện được định nghĩa bằng thuộc tính tin cậy của nền tảng và policy; không phải chuỗi tự do do caller truyền vào. Các script cần nhận tham số đã xác thực và không tự cấp thêm quyền.

## 13. Các dấu hiệu cấu hình cần được xem xét kỹ

Trong review, những mẫu sau là tín hiệu cần tìm hiểu:

| Dấu hiệu | Vì sao cần xem xét | Hướng xử lý |
|---|---|---|
| `eval` hoặc `source` trên biến | Dữ liệu có thể trở thành mã thực thi | Thay bằng tham số dữ liệu hoặc script cố định |
| `curl`/`wget` rồi thực thi ngay | Nội dung có thể thay đổi theo nguồn hoặc thời điểm | Ghim phiên bản, xác minh checksum/chữ ký, review nguồn |
| Lệnh ghép từ input | Nguy cơ injection hoặc chọn mục tiêu ngoài ý muốn | Kiểm tra allowlist, truyền tham số riêng |
| Tag `latest` cho image/action | Thành phần có thể thay đổi mà diff không thể hiện rõ | Ghim digest hoặc revision bất biến |
| Biểu thức điều kiện rất dài | Khó xác định trường hợp được phép chạy | Tách thành policy check có tên rõ |
| Ma trận lấy trực tiếp từ artifact | Dữ liệu có thể mở rộng phạm vi job | Kiểm tra schema, giới hạn số tổ hợp và nguồn |
| Workflow dùng chung có quyền ẩn | Caller khó đánh giá quyền thực tế | Tài liệu hóa input/quyền và ghim revision |
| Bỏ qua lỗi hoặc luôn tiếp tục | Gate có thể mất hiệu lực | Quy định trạng thái fail-closed cho kiểm tra bắt buộc |

Một dấu hiệu riêng lẻ chưa chứng minh cấu hình có lỗ hổng. Ví dụ, `curl` có thể dùng để tải dữ liệu không thực thi; một biểu thức dài có thể vẫn đúng. Reviewer cần xác định nguồn dữ liệu, ngữ cảnh sử dụng, quyền của job và bằng chứng xác minh trước khi kết luận.

## 14. Kiểm toán và duy trì tính dễ xem xét

Sau khi pipeline đi vào vận hành, cấu hình cần được rà soát định kỳ vì workflow dùng chung, action, plugin, image và chính sách có thể thay đổi. Nên theo dõi:

- Ai đã thay đổi workflow, script và policy; ai review và phê duyệt.
- Revision của workflow, action, plugin, image và công cụ đã thực thi.
- Trigger, điều kiện, job, runner và quyền thực tế trong từng run.
- Những input và tham số ảnh hưởng đến lựa chọn môi trường hoặc artifact.
- Security gate nào đã chạy, kết quả ra sao và ngoại lệ nào được chấp thuận.
- Artifact digest, provenance và môi trường mà pipeline đã triển khai.

Log nên ghi đủ để truy nguyên nhưng không lưu secret hoặc nội dung nhạy cảm không cần thiết. Khi cấu hình thay đổi, cần biết thay đổi đó có làm tăng quyền, mở rộng nguồn dữ liệu hoặc thay đổi hành vi lệnh hay không. Nếu một workflow dùng chung được cập nhật, đánh giá lại các repository đang gọi nó theo revision mới.

Một số chỉ số có thể dùng để theo dõi chất lượng cấu hình gồm tỷ lệ workflow được ghim dependency, tỷ lệ thay đổi quyền có reviewer phù hợp, số job dùng quyền rộng hơn nhiệm vụ, số bước tải và thực thi mã ngoài, tỷ lệ security gate có kết quả được lưu và thời gian xử lý phát hiện cấu hình rủi ro. Các chỉ số này cần gắn với kiểm tra thực tế; không nên coi việc không có cảnh báo là bằng chứng tuyệt đối.

## 15. Danh sách rà soát trước khi hợp nhất cấu hình

Trước khi hợp nhất thay đổi pipeline, hãy xác nhận:

- [ ] Trigger và điều kiện của từng job được mô tả rõ, có thể giải thích và kiểm thử.
- [ ] Job có quyền tối thiểu; secret chỉ được cấp cho job và môi trường cần thiết.
- [ ] Lệnh thực thi ổn định, được lưu trong nguồn đã review và không được sinh từ chuỗi đầu vào tùy ý.
- [ ] Dữ liệu được truyền như tham số hoặc file có schema; không dùng `eval` hay `source` để diễn giải dữ liệu thành mã.
- [ ] Giá trị môi trường, package, đường dẫn, URL và tên artifact được xác thực theo chính sách.
- [ ] Ma trận và danh sách job có giới hạn kích thước, nguồn rõ ràng và không nhận quyền từ dữ liệu không tin cậy.
- [ ] Action, plugin, image và workflow dùng chung được ghim vào revision hoặc digest có thể xác minh.
- [ ] Script tải ngoài được xác minh trước khi dùng và không thực thi nội dung không rõ nguồn.
- [ ] Cấu hình được parse, lint và kiểm tra policy; thay đổi đặc quyền được review phù hợp.
- [ ] Kết quả gate, artifact digest, provenance và sự kiện triển khai có thể truy nguyên.
- [ ] Trạng thái lỗi hoặc thiếu kết quả của kiểm tra bắt buộc được xử lý theo chính sách rõ ràng.

## 16. Nguyên tắc áp dụng

Hãy viết cấu hình pipeline sao cho reviewer có thể lần theo trigger, điều kiện, quyền, dữ liệu và lệnh thực thi mà không phải đoán hành vi ẩn. Dùng workflow và script có phiên bản được kiểm soát để tái sử dụng; giới hạn tham số vào các giá trị có kiểu và được phép; truyền dữ liệu như dữ liệu; xác minh đầu vào trước khi sử dụng; và giữ lại bằng chứng về phiên bản cùng kết quả thực thi.

Khi một bước có thể tạo lệnh hoặc luồng thực thi từ đầu vào, hãy xem đó là một ranh giới tin cậy. Kiểm tra nguồn đầu vào, giới hạn khả năng lựa chọn, tránh diễn giải chuỗi thành mã và xác nhận quyền của job phù hợp với tác động có thể xảy ra. Cấu hình càng dễ hiểu thì thay đổi nguy hiểm càng dễ được phát hiện trước khi pipeline chạm đến artifact phát hành hoặc môi trường production.
