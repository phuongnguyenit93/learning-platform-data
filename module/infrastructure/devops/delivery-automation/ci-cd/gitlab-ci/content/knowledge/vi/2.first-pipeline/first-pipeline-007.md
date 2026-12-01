# Kiểm tra cú pháp bằng CI Lint và công cụ chỉnh sửa pipeline

Một tệp cấu hình pipeline có thể trông hợp lý khi đọc bằng mắt nhưng vẫn khiến GitLab từ chối tạo pipeline. Một dấu thụt lề sai, tên stage không khớp hoặc một quy tắc chạy không phù hợp với loại sự kiện có thể làm job biến mất hoặc khiến pipeline không được tạo. Vì vậy, sau khi viết hoặc sửa cấu hình GitLab CI/CD, nhóm cần kiểm tra cấu hình trước khi dựa vào kết quả chạy thật.

GitLab cung cấp CI Lint để phân tích và xác thực cấu hình CI/CD. Pipeline Editor hỗ trợ chỉnh sửa tệp cấu hình, xem cấu hình sau khi ghép các tệp được include, kiểm tra bằng CI Lint và quan sát sơ đồ pipeline. Kết hợp hai công cụ này giúp người phát triển phát hiện lỗi sớm, hiểu vì sao job xuất hiện hoặc không xuất hiện, và giảm số lần thử sai khi xây dựng pipeline đầu tiên.

Bài học này thuộc module thực hành thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml. Nội dung tập trung vào cách kiểm tra cú pháp và logic cấu hình, cách sử dụng công cụ chỉnh sửa pipeline, cách đọc kết quả xác thực và giới hạn của việc lint trước khi chạy job thực tế.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích CI Lint kiểm tra những khía cạnh nào của cấu hình GitLab CI/CD.
- Phân biệt lỗi cú pháp YAML, lỗi cấu hình GitLab, lỗi logic tạo pipeline và lỗi khi job thực thi.
- Sử dụng Pipeline Editor để chỉnh sửa, xác thực và trực quan hóa pipeline.
- Đọc kết quả CI Lint, xác định vị trí lỗi và sửa cấu hình theo nguyên nhân.
- Kiểm tra ảnh hưởng của workflow rules, job rules và include đến pipeline được tạo.
- Chọn được bước xác minh tiếp theo sau khi cấu hình vượt qua CI Lint.

## Vì sao cần kiểm tra cấu hình trước khi chạy pipeline?

GitLab đọc .gitlab-ci.yml để biết cần tạo pipeline như thế nào. Đây là dữ liệu cấu hình có cấu trúc, vì vậy chỉ một lỗi nhỏ cũng có thể khiến GitLab không hiểu được ý định của người viết.

Hãy xét một tình huống: nhóm thêm job kiểm thử vào pipeline. Job được đặt trong stage test, nhưng danh sách stages chỉ khai báo verify và package. YAML vẫn có thể hợp lệ về mặt cú pháp, tuy nhiên cấu hình GitLab không hợp lệ vì job tham chiếu đến một stage chưa được khai báo. Một tình huống khác là cấu hình hoàn toàn hợp lệ nhưng rules không khớp với branch đang kiểm tra, khiến job không được thêm vào pipeline.

Có thể phân biệt bốn lớp kiểm tra:

| Lớp kiểm tra | Câu hỏi cần trả lời | Ví dụ lỗi |
|---|---|---|
| Cú pháp YAML | Tệp có được phân tích thành cấu trúc YAML hợp lệ không? | Thụt lề sai, thiếu dấu nháy đóng, dấu hai chấm gây hiểu nhầm |
| Cấu hình GitLab CI/CD | Các khóa và giá trị có được GitLab hỗ trợ và dùng đúng vị trí không? | Job tham chiếu stage chưa khai báo, cấu trúc job không hợp lệ |
| Logic tạo pipeline | Với sự kiện và ref cụ thể, pipeline và những job nào sẽ được tạo? | workflow rules loại toàn bộ pipeline, job rules không khớp |
| Thực thi khi chạy | Runner có thực thi được script và hoàn thành công việc không? | Thiếu Runner, thiếu quyền truy cập, lệnh build thất bại |

CI Lint giúp kiểm tra cấu trúc và cấu hình trước khi chạy. Khi sử dụng chế độ mô phỏng tạo pipeline với một ref phù hợp, người viết còn có thể kiểm tra kết quả áp dụng các quy tắc tạo pipeline. Việc xác thực này không thực thi toàn bộ lệnh build hoặc kiểm thử trong job, nên vẫn cần chạy pipeline thực tế sau khi lưu thay đổi.

## CI Lint là gì?

CI Lint là công cụ của GitLab dùng để kiểm tra cấu hình CI/CD. Công cụ phân tích nội dung YAML và xác thực cấu hình theo các quy tắc GitLab áp dụng cho pipeline. Kết quả thường cho biết cấu hình hợp lệ hay không và cung cấp thông tin lỗi để người viết tìm vị trí cần sửa.

Khi cấu hình sử dụng include, extends hoặc các thành phần được ghép từ nhiều tệp, việc kiểm tra cấu hình đã được GitLab tổng hợp giúp phát hiện vấn đề nằm ngoài tệp chính. Tùy cách mở công cụ và phiên bản GitLab, người dùng có thể xem cấu hình đã hợp nhất hoặc chạy mô phỏng tạo pipeline theo ref được chọn.

CI Lint hữu ích trong các trường hợp:

- Vừa tạo tệp .gitlab-ci.yml mới và muốn xác nhận cấu trúc cơ bản.
- Thêm hoặc sửa job, stage, rules, needs hay workflow.
- Sử dụng include để tái sử dụng cấu hình từ tệp khác hoặc template.
- Điều tra vì sao GitLab báo cấu hình không hợp lệ hoặc không tạo được pipeline.
- Kiểm tra cấu hình trước khi commit hoặc mở merge request.

CI Lint không chứng minh ứng dụng build thành công, kiểm thử đúng, Runner sẵn sàng hay thông tin xác thực có thể sử dụng. Nó kiểm tra cấu hình mà GitLab có thể phân tích và tạo pipeline theo ngữ cảnh kiểm tra.

## Pipeline Editor và các khu vực làm việc

Pipeline Editor là công cụ trong giao diện dự án GitLab để làm việc với cấu hình CI/CD. Trong nhiều phiên bản giao diện, có thể mở công cụ từ mục Build rồi chọn Pipeline editor. Tên hoặc vị trí menu có thể thay đổi theo phiên bản và cách cấu hình giao diện của GitLab.

Pipeline Editor thường cung cấp các khu vực làm việc sau:

### Edit — chỉnh sửa cấu hình

Khu vực chỉnh sửa hiển thị nội dung tệp .gitlab-ci.yml. Người dùng có thể viết hoặc sửa các khóa như stages, variables, workflow, include và các job. Trình soạn thảo hỗ trợ làm việc với cấu hình YAML; khả năng tô sáng cú pháp hoặc gợi ý khóa phụ thuộc phiên bản GitLab.

Khi sửa trực tiếp trên giao diện, cần chú ý đang chỉnh sửa đúng project và branch. Thay đổi chỉ trở thành cấu hình của repository sau khi được lưu hoặc commit theo thao tác của giao diện. Nếu làm việc trên nhánh chính, lỗi cấu hình có thể ảnh hưởng đến pipeline của cả nhóm; vì vậy nên thực hiện thay đổi trên branch phù hợp và đưa qua merge request theo quy trình dự án.

### Validate — xác thực cấu hình

Khu vực Validate sử dụng CI Lint để kiểm tra cấu hình. Người dùng có thể chạy xác thực, đọc trạng thái và thông báo lỗi, rồi quay lại phần chỉnh sửa để khắc phục. Nếu công cụ cung cấp tùy chọn mô phỏng tạo pipeline, hãy chọn ref phản ánh đúng tình huống cần kiểm tra, ví dụ branch đang phát triển hoặc nhánh mặc định.

Việc chọn ref quan trọng vì các biểu thức rules có thể phụ thuộc vào tên branch, tag, loại pipeline hoặc biến CI/CD. Một cấu hình có thể tạo pipeline cho branch mặc định nhưng không tạo pipeline cho tag; kết quả mô phỏng phải được hiểu trong đúng ngữ cảnh đã chọn.

### Visualize — xem sơ đồ pipeline

Khu vực Visualize biểu diễn các stage và job thành sơ đồ để người dùng quan sát cấu trúc luồng công việc. Sơ đồ giúp nhận ra thứ tự stage, những job nằm trong cùng giai đoạn và một số quan hệ phụ thuộc được cấu hình.

Nếu một job không xuất hiện, hãy kiểm tra xem job có được định nghĩa hay không, stage có hợp lệ không, rules có loại job khỏi pipeline không và workflow có cho phép tạo pipeline trong ngữ cảnh đó không. Sơ đồ chỉ thể hiện cấu trúc được phân tích; nó không chứng minh các lệnh bên trong job sẽ chạy thành công.

### Cấu hình đã hợp nhất

Một pipeline có thể lấy cấu hình từ nhiều tệp thông qua include, rồi kế thừa hoặc kết hợp cấu hình bằng extends và các cơ chế YAML. Khi dự án dùng cấu hình phân tách, chỉ đọc tệp .gitlab-ci.yml chính có thể chưa đủ để hiểu job cuối cùng.

Nếu giao diện cung cấp chức năng xem merged YAML hoặc cấu hình đã hợp nhất, hãy dùng nó để kiểm tra nội dung GitLab nhận được sau khi xử lý các phần include và kế thừa. Đây là cách hữu ích để xác định một giá trị đến từ tệp nào và vì sao job có cấu hình cuối cùng như vậy. Nếu một tệp include không truy cập được hoặc tham chiếu sai, cần sửa nguồn include hoặc quyền truy cập trước khi tiếp tục.

## Quy trình kiểm tra bằng CI Lint

Một quy trình kiểm tra có thể thực hiện theo các bước sau:

1. **Xác định ngữ cảnh thay đổi.** Chọn project, branch và tệp cấu hình cần kiểm tra. Xác nhận tệp .gitlab-ci.yml nằm ở vị trí GitLab sử dụng cho pipeline của project.
2. **Chỉnh sửa cấu hình.** Mở Pipeline Editor hoặc trình soạn thảo mã nguồn đang dùng. Kiểm tra cấu trúc YAML, tên job, stage, rules và các tham chiếu đến tệp khác.
3. **Chạy Validate.** Mở khu vực Validate hoặc CI Lint và thực hiện kiểm tra. Đọc toàn bộ thông báo, đặc biệt là tên khóa, tên job, dòng hoặc đoạn cấu hình được nêu.
4. **Sửa theo nguyên nhân.** Quay lại Edit, sửa lỗi được chỉ ra. Không nên xóa tùy tiện một khóa chỉ để thông báo lỗi biến mất vì khóa đó có thể cần thiết cho luồng công việc.
5. **Xác thực lại.** Chạy CI Lint sau mỗi nhóm sửa đổi cho đến khi cấu hình được chấp nhận.
6. **Kiểm tra logic tạo pipeline.** Nếu có mô phỏng, chọn ref và ngữ cảnh phù hợp để xem pipeline cùng các job nào được tạo. Kiểm tra workflow rules và rules của từng job.
7. **Quan sát sơ đồ.** Mở Visualize để xác nhận các stage, job và quan hệ phụ thuộc phù hợp với thiết kế dự kiến.
8. **Lưu và chạy pipeline thực tế.** Commit thay đổi lên branch phù hợp, sau đó chạy pipeline thông qua sự kiện tương ứng như push hoặc merge request. Theo dõi log và trạng thái job để xác nhận hành vi khi thực thi.

Quy trình này giúp tách lỗi cấu hình khỏi lỗi trong môi trường thực thi. Khi CI Lint báo lỗi, hãy xử lý cấu hình trước. Khi lint thành công nhưng job thất bại, chuyển sang đọc log và kiểm tra Runner, script, biến môi trường hoặc dịch vụ phụ thuộc.

## Ví dụ cấu hình để kiểm tra

Đoạn cấu hình dưới đây minh họa một pipeline nhỏ gồm ba stage. Nó có thể chạy trong pipeline branch và merge request, với điều kiện project có Runner phù hợp hỗ trợ container image.

~~~yaml
stages:
  - validate
  - test
  - package

workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH'

validate_config:
  stage: validate
  image: alpine:3.20
  script:
    - echo "Configuration accepted"

unit_test:
  stage: test
  image: alpine:3.20
  script:
    - echo "Run unit tests"

package:
  stage: package
  image: alpine:3.20
  script:
    - mkdir -p dist
    - printf 'Sample build output\n' > dist/build.txt
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
~~~

Có thể dùng ví dụ để quan sát các phần sau:

- stages khai báo thứ tự ba giai đoạn validate, test và package.
- workflow rules quyết định pipeline được tạo cho sự kiện nào. Quy tắc đầu tiên cho phép pipeline merge request; quy tắc thứ hai cho phép pipeline branch khi biến branch có giá trị.
- validate_config, unit_test và package là ba job. Mỗi job tham chiếu một stage đã được khai báo.
- image chọn môi trường container cho job. Runner phải hỗ trợ executor tương ứng và có thể tải image.
- artifacts lưu thư mục dist do job package tạo ra để người dùng hoặc job tiếp theo có thể sử dụng trong thời hạn cấu hình.

Các lệnh echo trong ví dụ chỉ minh họa cấu trúc job; chúng chưa thực hiện kiểm tra cấu hình hay kiểm thử ứng dụng thật. Tệp dist/build.txt cũng chỉ là đầu ra mẫu. Khi dùng trong dự án, hãy thay lệnh minh họa bằng công cụ kiểm tra, lệnh test và quy trình đóng gói của ứng dụng.

Sau khi nhập cấu hình vào Pipeline Editor, chạy Validate. Nếu cấu hình được chấp nhận, hãy xem sơ đồ để xác nhận ba stage xuất hiện theo thứ tự. Tiếp đó, kiểm tra với branch và merge request context nếu công cụ hỗ trợ mô phỏng. Với ngữ cảnh tag, hai quy tắc workflow ở ví dụ không cho phép tạo pipeline vì CI_COMMIT_BRANCH không được đặt cho tag pipeline; đây là hành vi có chủ đích của cấu hình mẫu và cần được thay đổi nếu dự án muốn phát hành theo tag.

## Nhận biết và sửa các lỗi thường gặp

### YAML không hợp lệ

YAML dùng khoảng trắng để biểu diễn cấu trúc. Các cấp thụt lề cần nhất quán; không dùng tab để thụt lề. Một chuỗi chứa dấu hai chấm hoặc ký tự đặc biệt có thể cần đặt trong dấu nháy để tránh bị YAML diễn giải sai.

Ví dụ dưới đây có lỗi vì danh sách lệnh script không được đặt đúng cấp bên dưới job:

~~~yaml
check:
  stage: validate
 script:
   - echo "Check configuration"
~~~

Cấu hình sửa lại:

~~~yaml
check:
  stage: validate
  script:
    - echo "Check configuration"
~~~

Khi CI Lint báo lỗi phân tích YAML, hãy kiểm tra dòng được chỉ ra và các dòng ngay phía trên. Lỗi thực tế đôi khi nằm ở dấu nháy hoặc dấu hai chấm của dòng trước đó, khiến parser chỉ phát hiện được khi đọc đến dòng tiếp theo.

### Job tham chiếu stage không tồn tại

Một job có thể có cú pháp YAML hợp lệ nhưng tham chiếu stage không nằm trong danh sách stages. Ví dụ, job được khai báo với stage integration trong khi stages chỉ có validate và test. Hãy thêm stage còn thiếu nếu đó là giai đoạn thực sự cần thiết, hoặc sửa stage của job để khớp với thiết kế.

Nếu không khai báo stages, GitLab dùng các stage mặc định của mình. Tuy nhiên, khi pipeline có nhiều giai đoạn riêng, nên khai báo rõ ràng để người đọc hiểu thứ tự và tránh tham chiếu nhầm tên.

### Pipeline hoặc job không xuất hiện

Khi CI Lint chấp nhận cấu hình nhưng pipeline mô phỏng không có job mong đợi, hãy kiểm tra các quy tắc điều khiển:

- workflow rules điều khiển việc tạo pipeline tổng thể. Nếu không có quy tắc nào khớp, pipeline có thể không được tạo.
- rules của job điều khiển việc job được đưa vào pipeline và các thuộc tính chạy của job. Nếu không có quy tắc nào khớp, job có thể bị bỏ qua.
- Các biểu thức có thể phụ thuộc vào CI_PIPELINE_SOURCE, CI_COMMIT_BRANCH, CI_COMMIT_TAG hoặc các biến khác. Mỗi loại pipeline có tập biến khả dụng khác nhau.
- Các điều kiện changes hoặc exists phụ thuộc vào repository và ngữ cảnh so sánh. Cần mô phỏng trên ref phù hợp và kiểm tra trạng thái tệp liên quan.

Không nên kết luận rules sai chỉ vì một job không xuất hiện trong một lần mô phỏng. Trước hết, xác nhận ref và loại pipeline mà công cụ đang dùng có đúng với tình huống dự án cần hay không.

### Không tải được cấu hình include

Nếu CI Lint báo không tìm thấy hoặc không truy cập được tệp include, hãy kiểm tra đường dẫn, tên project, ref, tên tệp và quyền đọc. Với include từ project khác hoặc nguồn bên ngoài, việc cấu hình hợp lệ còn phụ thuộc vào nguồn đó có tồn tại và có thể truy cập trong thời điểm xác thực hay không.

Khi sử dụng merged YAML, kiểm tra cấu hình sau khi ghép để xác nhận nội dung cuối cùng. Nếu nguồn include thay đổi theo ref, hãy bảo đảm đang kiểm tra đúng ref mà pipeline thực tế sẽ sử dụng.

### Lint thành công nhưng job vẫn thất bại

Đây là nhóm lỗi xảy ra trong lúc thực thi, chẳng hạn:

- Không có Runner phù hợp với tag hoặc yêu cầu executor của job.
- Runner không tải được image hoặc không truy cập được registry.
- Lệnh trong script trả về mã thoát khác 0.
- Biến CI/CD chưa được khai báo, không có trong phạm vi branch hiện tại hoặc không được cấp cho pipeline đó.
- Token, mật khẩu hoặc quyền truy cập dịch vụ không hợp lệ.
- Dịch vụ phụ thuộc chưa sẵn sàng hoặc môi trường chạy thiếu công cụ cần thiết.

Trong các trường hợp này, đọc log của job để xác định lệnh và bước thất bại. CI Lint không chạy script, không xác nhận dịch vụ bên ngoài hoạt động và không kiểm tra giá trị bí mật có thể sử dụng thành công.

## Nguyên tắc làm việc an toàn với Pipeline Editor và CI Lint

- Thực hiện thay đổi trên branch phù hợp, rồi dùng merge request để review cấu hình pipeline như các thay đổi mã nguồn khác.
- Chạy CI Lint sau khi sửa cấu trúc hoặc quy tắc quan trọng, đặc biệt khi thêm include, extends, rules, needs hay workflow.
- Chọn đúng ref và loại pipeline khi mô phỏng. Kết quả xác thực chỉ có ý nghĩa với ngữ cảnh đã chọn.
- Xem merged YAML khi cấu hình được chia thành nhiều tệp để hiểu các giá trị và job cuối cùng.
- Không đưa mật khẩu, token, khóa riêng hoặc dữ liệu nhạy cảm trực tiếp vào nội dung cấu hình dùng để lint. Quản lý secrets qua CI/CD variables với phạm vi và quyền truy cập phù hợp.
- Sau khi lint thành công, vẫn chạy pipeline thực tế và xem log từng job. Chỉ trạng thái thực thi mới cho biết Runner và các lệnh đã hoạt động trong môi trường dự án.
- Lưu lại thông báo lỗi có ích trong merge request hoặc trao đổi nhóm để những người khác hiểu lý do thay đổi cấu hình.

## Ghi nhớ

- CI Lint xác thực cấu hình GitLab CI/CD và giúp phát hiện lỗi trước khi chạy pipeline.
- YAML hợp lệ chưa chắc cấu hình GitLab hợp lệ; cấu hình hợp lệ cũng chưa chắc tạo pipeline trong mọi loại sự kiện.
- Pipeline Editor hỗ trợ chỉnh sửa, xác thực và trực quan hóa pipeline; merged YAML giúp kiểm tra cấu hình được tổng hợp từ nhiều nguồn.
- workflow rules quyết định pipeline có được tạo hay không; rules của job quyết định job có được đưa vào pipeline hay không.
- Mô phỏng tạo pipeline giúp kiểm tra điều kiện theo ref, nhưng không thực thi script của job.
- Sau khi lint thành công, cần lưu cấu hình, chạy pipeline thực tế và kiểm tra log để xác nhận hoạt động của Runner, script, biến và dịch vụ phụ thuộc.

## Câu hỏi tự kiểm tra

1. Vì sao một tệp YAML có thể hợp lệ nhưng CI Lint vẫn báo cấu hình GitLab CI/CD không hợp lệ?
2. CI Lint và việc chạy pipeline thực tế khác nhau ở điểm nào?
3. workflow rules và rules của một job có phạm vi tác động khác nhau như thế nào?
4. Một job không xuất hiện trong sơ đồ pipeline. Bạn sẽ kiểm tra những điều kiện nào trước khi sửa cấu hình?
5. CI Lint thành công nhưng job triển khai thất bại vì thiếu token. Vì sao lỗi này không được phát hiện trong bước lint?

