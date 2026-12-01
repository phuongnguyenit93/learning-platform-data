# Child pipeline động từ cấu hình được tạo thành artifact

Bài học thuộc chương **Pipeline phân cấp** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Trong pipeline thông thường, cấu hình job được đọc từ các file YAML đã biết trước khi pipeline chạy. Với một monorepo hoặc hệ thống có nhiều thành phần, danh sách job cần chạy đôi khi chỉ xác định được sau khi phân tích source, manifest hoặc kết quả phát hiện thay đổi. GitLab hỗ trợ **dynamic child pipeline**: một job tạo ra file cấu hình YAML, lưu file đó thành artifact, sau đó một trigger job dùng artifact để tạo child pipeline.

Luồng này cho phép pipeline cha quyết định cấu trúc pipeline con ở thời điểm chạy. Ví dụ, một script có thể đọc danh sách service bị thay đổi rồi sinh ra một job kiểm thử riêng cho mỗi service. Pipeline cha chịu trách nhiệm phát hiện và tạo cấu hình; child pipeline thực thi các job được sinh ra.

Sau bài học, bạn có thể:

- Giải thích vì sao cần sinh cấu hình child pipeline trong lúc chạy.
- Tạo file YAML động trong một job và lưu file bằng **artifacts:paths**.
- Dùng **trigger:include:artifact** kết hợp **job** để khởi chạy child pipeline từ artifact.
- Thiết kế generator tạo job theo danh sách component hoặc kết quả phân tích repository.
- Kiểm tra cấu hình sinh ra trước khi trigger và xử lý artifact hết hạn hoặc sai đường dẫn.
- Nhận biết giới hạn nội suy biến trong phần **include** của dynamic child pipeline.
- Bảo vệ pipeline khỏi cấu hình YAML không tin cậy hoặc đầu vào có thể chèn lệnh.

## 1. Dynamic child pipeline giải quyết bài toán nào?

Giả sử repository có các thành phần api, web, worker và docs. Khi chỉ api và worker thay đổi, pipeline có thể chỉ cần tạo job kiểm thử cho hai thành phần đó. Nếu viết sẵn mọi job trong .gitlab-ci.yml, cấu hình sẽ chứa nhiều job không cần thiết hoặc phải duy trì nhiều điều kiện phức tạp.

Dynamic child pipeline tách công việc thành hai phần:

1. **Pipeline cha** chạy một generator để xác định các job cần có và tạo file YAML.
2. **Child pipeline** được tạo từ file YAML đã lưu thành artifact và thực thi các job vừa sinh.

~~~mermaid
flowchart TD
    A[Pipeline cha bắt đầu] --> B[Job phân tích repository]
    B --> C[Generator tạo child-config.yml]
    C --> D[Upload file YAML thành artifact]
    D --> E[Trigger job tham chiếu artifact]
    E --> F[GitLab đọc cấu hình artifact]
    F --> G[Tạo child pipeline]
    G --> H[Child pipeline chạy các job được sinh]
~~~

Khác biệt quan trọng là cấu hình child được tạo trong lúc pipeline cha chạy. GitLab không cần biết trước danh sách job cụ thể; nó chỉ cần biết job nào tạo artifact và artifact nào được dùng để khởi chạy child pipeline.

Các tình huống phù hợp:

- Monorepo có nhiều service, chỉ muốn tạo job cho service bị thay đổi.
- Pipeline cần tạo một job cho mỗi module, package hoặc tenant được liệt kê trong manifest.
- Một công cụ phân tích sinh ra ma trận kiểm thử theo nền tảng, phiên bản hoặc loại workload.
- Hệ thống build sinh ra cấu hình triển khai cho tập thành phần được chọn sau khi kiểm tra đầu vào.

Nếu số lượng job và điều kiện đã cố định, pipeline tĩnh với **rules**, **parallel:matrix** hoặc **needs** thường dễ đọc hơn. Hãy dùng dynamic child pipeline khi cấu trúc pipeline thực sự phụ thuộc vào dữ liệu chỉ có sau khi job chạy.

## 2. Hợp đồng giữa job tạo cấu hình và trigger job

Dynamic child pipeline dựa trên một hợp đồng đơn giản:

- Job generator tạo file YAML, ví dụ generated-child.yml.
- Job generator khai báo file này trong **artifacts:paths**.
- Trigger job tham chiếu đúng tên artifact và tên job tạo artifact.
- GitLab đọc file artifact rồi dùng nội dung YAML đó làm cấu hình child pipeline.

Cấu trúc tối thiểu:

~~~yaml
generate_child_config:
  stage: prepare
  script:
    - ./ci/generate-child-config.sh
  artifacts:
    paths:
      - generated-child.yml
    expire_in: 1 day

run_child_pipeline:
  stage: trigger
  trigger:
    include:
      - artifact: generated-child.yml
        job: generate_child_config
    strategy: depend
~~~

Trong cấu hình:

- **artifact** là đường dẫn file YAML nằm trong artifact của job generator.
- **job** là tên chính xác của job đã upload artifact đó.
- **strategy: depend** khiến trigger job chờ child pipeline hoàn thành và phản ánh kết quả của child.

GitLab cần lấy artifact để đọc cấu hình trước khi tạo child pipeline. Vì vậy, job generator phải hoàn thành thành công và artifact phải tồn tại khi trigger job xử lý. Nếu tên job hoặc đường dẫn artifact sai, child pipeline không thể được tạo.

### Đường dẫn artifact được GitLab phân giải

Đường dẫn trong **trigger:include:artifact** được GitLab server phân giải khi lấy artifact, không phải do shell của Runner đọc. Vì vậy:

- Tên file phải khớp chính xác với đường dẫn trong **artifacts:paths**.
- Dùng dấu gạch chéo xuôi / cho đường dẫn artifact, kể cả khi job generator chạy trên Windows Runner nhưng GitLab server chạy Linux.
- Nếu file nằm trong thư mục con, ghi cùng đường dẫn tương đối, ví dụ generated/child-config.yml.
- Tránh tạo file ngoài workspace vì Runner không thể upload file đó bằng artifacts:paths thông thường.

Để ví dụ dễ kiểm tra, bài học dùng file generated-child.yml ở thư mục gốc của repository.

## 3. Tạo cấu hình child pipeline trong một job

Generator có thể là shell script, chương trình Python/Node.js, công cụ nội bộ hoặc bước phân tích manifest. Điều quan trọng là kết quả phải là YAML hợp lệ theo cú pháp GitLab CI/CD.

Ví dụ đơn giản với shell, tạo cấu hình có hai job:

~~~sh
cat > generated-child.yml <<'YAML'
stages:
  - test

test-api:
  stage: test
  script:
    - ./ci/test-component.sh api

test-web:
  stage: test
  script:
    - ./ci/test-component.sh web
YAML
~~~

File được tạo có nội dung:

~~~yaml
stages:
  - test

test-api:
  stage: test
  script:
    - ./ci/test-component.sh api

test-web:
  stage: test
  script:
    - ./ci/test-component.sh web
~~~

Generator thực tế thường đọc dữ liệu để xác định job nào cần có. Ví dụ dưới đây minh họa cách tạo YAML từ danh sách component được quản lý trong repository. Chương trình dùng bộ tuần tự hóa YAML để ghi cấu trúc dữ liệu, thay vì ghép chuỗi YAML tùy tiện:

~~~python
import json
import re
import shlex
from pathlib import Path

import yaml

components = json.loads(Path("ci/components.json").read_text(encoding="utf-8"))
jobs = {}

for component in components:
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", component):
        raise ValueError(f"Invalid component name: {component}")

    job_name = f"test-{component}"
    argument = shlex.quote(component)
    jobs[job_name] = {
        "stage": "test",
        "script": [f"./ci/test-component.sh {argument}"],
    }

config = {"stages": ["test"], **jobs}
Path("generated-child.yml").write_text(
    yaml.safe_dump(config, sort_keys=False),
    encoding="utf-8",
)
~~~

Đoạn mã là ví dụ minh họa; image chạy generator cần có thư viện YAML. Danh sách component được đọc từ file do repository quản lý. Generator kiểm tra tên component theo allowlist ký tự trước khi đưa vào tên job và câu lệnh. Nếu dữ liệu đến từ nguồn bên ngoài, cần xác thực chặt chẽ hơn và không cho phép dữ liệu tự quyết định lệnh shell, image hoặc runner tag tùy ý.

### Generator phải tạo được pipeline hợp lệ

File YAML được tạo không chỉ cần đúng cú pháp YAML. Nó còn phải thỏa các quy tắc GitLab CI/CD:

- Mỗi job phải có cấu hình hợp lệ như **script**, **run** hoặc **trigger** theo loại job.
- Giá trị **stage** phải tồn tại trong danh sách **stages**, hoặc dùng stage mặc định hợp lệ.
- Tên job không được trùng nhau.
- Các job trong **needs** phải tồn tại và quan hệ phụ thuộc phải hợp lệ.
- Các trường **image**, **services**, **tags**, **rules**, **variables** và **include** phải dùng đúng cú pháp.
- Nếu generator không tìm thấy component nào, hãy quyết định rõ child pipeline sẽ chứa một job thông báo "không có việc cần chạy" hay pipeline cha bỏ qua trigger job.

Không tạo file rỗng hoặc chỉ chứa comment rồi kỳ vọng GitLab tự bỏ qua. Một child pipeline cần có cấu hình job hợp lệ. Với trường hợp không có component thay đổi, generator có thể tạo một job nhẹ xác nhận không có việc cần chạy.

## 4. Pipeline cha hoàn chỉnh: tạo artifact rồi trigger child

Ví dụ dưới đây dùng một script generator đã có trong repository. Job generate_child_config tạo file YAML và upload artifact; job run_generated_child dùng file đó để tạo pipeline con:

~~~yaml
stages:
  - prepare
  - trigger

generate_child_config:
  stage: prepare
  image: python:3.12
  script:
    - python -m pip install --disable-pip-version-check PyYAML==6.0.2
    - python ci/generate-child-config.py
    - test -s generated-child.yml
  artifacts:
    paths:
      - generated-child.yml
    expire_in: 1 day

run_generated_child:
  stage: trigger
  trigger:
    include:
      - artifact: generated-child.yml
        job: generate_child_config
    strategy: depend
~~~

Thứ tự thực thi:

1. GitLab chạy generate_child_config.
2. Script ghi generated-child.yml vào thư mục làm việc của dự án.
3. Lệnh test -s xác nhận file tồn tại và không rỗng.
4. Runner upload file thành artifact khi job hoàn thành.
5. run_generated_child yêu cầu GitLab đọc artifact do generate_child_config tạo.
6. GitLab phân tích YAML và tạo child pipeline.
7. Trigger job chờ child pipeline hoàn thành vì dùng strategy: depend.

Hai job ở hai stage khác nhau nên trigger job chỉ chạy sau khi stage prepare hoàn thành thành công. Nếu dùng needs để thay đổi thứ tự hoặc chạy song song, cần bảo đảm trigger job chỉ bắt đầu sau khi artifact generator đã được tạo và upload.

### Trạng thái của trigger job

Nếu không chỉ định strategy, trigger job có thể kết thúc sau khi child pipeline được tạo, không chờ toàn bộ child hoàn tất. Khi cần trạng thái pipeline cha phản ánh kết quả của child, hãy cấu hình strategy:

- **depend**: trigger job chờ child pipeline và trả kết quả theo child pipeline.
- **mirror**: trên phiên bản GitLab hỗ trợ, trigger job phản ánh trạng thái child pipeline trực tiếp và là lựa chọn nên cân nhắc cho cấu hình mới.

Hãy kiểm tra phiên bản GitLab đang sử dụng trước khi chọn mirror. Với hệ thống cần tương thích rộng hơn, depend vẫn là cách thường gặp.

## 5. Kết hợp nhiều nguồn cấu hình cho child pipeline

Một child pipeline có thể cần cả file cấu hình được sinh động và các file cấu hình dùng chung đã có sẵn. GitLab cho phép khai báo nhiều mục trong trigger:include; GitLab hợp nhất các cấu hình được chỉ định để tạo child pipeline.

Ví dụ:

~~~yaml
run_generated_child:
  stage: trigger
  trigger:
    include:
      - local: ci/common-child-defaults.yml
      - artifact: generated-child.yml
        job: generate_child_config
    strategy: depend
~~~

Trong ví dụ, file tĩnh chứa cấu hình chung, còn artifact cung cấp các job được tạo theo dữ liệu của lần chạy hiện tại. Cần thiết kế rõ quy tắc hợp nhất để tránh hai file khai báo trùng job hoặc ghi đè cấu hình ngoài dự kiến.

### Giới hạn biến trong phần include của dynamic child config

GitLab không hỗ trợ dùng CI/CD variables trong phần include của cấu hình dynamic child pipeline được sinh từ artifact. Điều này có nghĩa là không thể dựa vào một biến runtime để thay đổi đường dẫn include:project, include:file hoặc các giá trị include tương tự trong file YAML động.

Nếu child pipeline cần một file cấu hình khác:

- Dùng đường dẫn tĩnh được kiểm soát trong generator.
- Hoặc đưa nội dung cấu hình cần thiết vào chính artifact được sinh.
- Nếu cần chọn giữa các cấu hình, hãy thực hiện lựa chọn trong generator và chỉ xuất ra một cấu hình đã được xác thực.

Không nhầm giới hạn này với việc dùng biến trong script của job con. Job trong child pipeline vẫn có thể dùng CI/CD variables theo quy tắc phạm vi và truyền biến của GitLab; giới hạn nằm ở phần include của cấu hình dynamic được tạo.

## 6. Artifact cấu hình cần tồn tại đủ lâu

File YAML động được lưu dưới dạng artifact. Artifact cần còn tồn tại khi trigger job yêu cầu GitLab lấy nó.

Ví dụ:

~~~yaml
generate_child_config:
  stage: prepare
  script:
    - ./ci/generate-child-config.sh
  artifacts:
    paths:
      - generated-child.yml
    expire_in: 1 day
~~~

Chọn expire_in dựa trên thời gian pipeline có thể chờ trong hàng đợi và thời gian trigger job bắt đầu. Thời hạn quá ngắn có thể khiến artifact hết hạn trước khi GitLab đọc được cấu hình. Thời hạn quá dài giữ nhiều file cấu hình không cần thiết trong storage.

Các điểm cần kiểm tra:

- File được tạo trước khi job kết thúc.
- artifacts:paths trỏ đúng file.
- Trigger job tham chiếu đúng tên job generator.
- Artifact chưa hết hạn hoặc bị xóa theo chính sách lưu trữ.
- Quyền truy cập artifact và pipeline phù hợp với cấu hình dự án.

Artifact cấu hình chỉ cần tồn tại đủ để GitLab tạo child pipeline. Khi child pipeline đã được tạo, cấu hình đã được nạp cho lần chạy đó; việc lưu artifact lâu hơn không làm child pipeline tự thay đổi.

## 7. Dữ liệu đầu vào và an toàn khi sinh YAML

Dynamic child pipeline có sức mạnh lớn vì YAML sinh ra có thể khai báo lệnh script, image, runner tags, services, variables, environments, trigger và quyền truy cập tài nguyên. Vì vậy, file cấu hình động phải được xem như mã thực thi pipeline.

Các nguyên tắc cần áp dụng:

1. Chỉ đọc dữ liệu từ nguồn đã xác định và có quyền kiểm soát.
2. Kiểm tra tên component, đường dẫn, phiên bản và các giá trị được phép trước khi đưa vào YAML.
3. Dùng YAML serializer an toàn thay vì nối chuỗi đầu vào trực tiếp thành cấu hình.
4. Không để dữ liệu người dùng quyết định tùy ý script, image, tags, services hoặc include.
5. Không đưa password, token, private key hoặc credential vào file YAML artifact.
6. Giữ generator trong repository và review thay đổi như mã pipeline.
7. Giới hạn quyền Runner và quyền registry/environment mà child pipeline có thể sử dụng.
8. Không trigger cấu hình được sinh từ mã không tin cậy trên Runner privileged hoặc job có secrets production.

### Vì sao YAML serializer chưa đủ?

Serializer giúp tạo YAML có cấu trúc đúng và tránh lỗi escape/syntax do ghép chuỗi. Tuy nhiên, serializer không quyết định nội dung cấu hình có an toàn hay không. Ví dụ, một giá trị được serialize hợp lệ vẫn có thể là lệnh nguy hiểm trong trường script.

Vì vậy, cần cả hai lớp:

- **Xác thực dữ liệu:** chỉ chấp nhận tên component và lựa chọn nằm trong allowlist.
- **Kiểm soát cấu hình sinh ra:** kiểm tra trường nào generator được phép tạo, lệnh nào được phép chạy và Runner nào có thể nhận job.

Nếu dữ liệu đầu vào đến từ merge request hoặc file do người dùng sửa, hãy đánh giá mức tin cậy của dữ liệu đó trước khi cấp quyền tạo child pipeline có thể deploy hoặc push image.

## 8. Quy tắc, biến và ngữ cảnh pipeline con

Child pipeline là một pipeline riêng được liên kết với pipeline cha. Nó có pipeline ID, job, log và trạng thái riêng. Child pipeline chạy trong cùng project, ref và commit SHA với pipeline cha.

Một số điểm cần nhớ:

- Các job trong child pipeline dùng cấu hình do artifact cung cấp.
- Các biến CI/CD có sẵn vẫn tuân theo quy tắc phạm vi và ưu tiên của GitLab.
- Biến được truyền qua trigger job và trigger:forward cần được cấu hình rõ ràng; không giả định mọi biến tùy chỉnh của pipeline cha tự động trở thành biến của child.
- Child pipeline có thể tạo child pipeline khác nếu thiết kế cho phép, nhưng nên giới hạn độ sâu và số lượng để tránh cấu trúc khó vận hành.
- rules trong child pipeline được đánh giá trong ngữ cảnh pipeline con; cần hiểu nguồn pipeline và các biến có sẵn trước khi viết điều kiện.

Ví dụ trigger job có thể truyền một biến rõ ràng:

~~~yaml
run_generated_child:
  stage: trigger
  variables:
    COMPONENT_GROUP: backend
  trigger:
    include:
      - artifact: generated-child.yml
        job: generate_child_config
    strategy: depend
    forward:
      yaml_variables: true
      pipeline_variables: false
~~~

Trong ví dụ, biến YAML được khai báo ở trigger job được forward theo cấu hình. Các biến được nhập ở cấp pipeline có thể được forward riêng bằng pipeline_variables; chỉ bật khi child thực sự cần và quyền/giá trị đã được đánh giá. Không truyền secrets rộng hơn phạm vi cần thiết.

## 9. Xử lý trường hợp không có job cần sinh

Generator có thể phát hiện không có component nào thay đổi. Hãy chọn hành vi có chủ đích:

**Cách 1: Tạo child pipeline có job thông báo.**

~~~yaml
stages:
  - verify

no_component_changed:
  stage: verify
  script:
    - echo "No component requires validation."
~~~

Cách này giữ cấu trúc pipeline nhất quán và trigger job vẫn tạo child pipeline hợp lệ.

**Cách 2: Bỏ qua trigger job khi đã biết điều kiện từ lúc tạo pipeline.**

Nếu điều kiện không chạy child đã biết từ ref, nguồn pipeline hoặc biến được cung cấp trước khi pipeline được tạo, có thể dùng rules ở trigger job để bỏ qua nó. Tuy nhiên, rules được đánh giá khi GitLab tạo pipeline cha; chúng không đọc được kết quả do job generator tạo ra sau đó. Nếu chỉ biết danh sách component sau khi phân tích source trong runtime, hãy để generator tạo một child pipeline hợp lệ với job no-op.

Không tạo YAML chỉ có stages mà không có job nếu cấu hình đó không được GitLab chấp nhận trong phiên bản hoặc ngữ cảnh đang dùng. Cách đơn giản, dễ quan sát nhất thường là sinh một job no-op có thông báo rõ ràng.

## 10. Chẩn đoán lỗi dynamic child pipeline

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Trigger job báo không tìm thấy artifact. | Artifact path sai, generator job chưa upload hoặc artifact hết hạn. | Kiểm tra artifacts:paths, tên job trong include và expire_in. |
| GitLab báo không thể đọc child configuration. | File không phải YAML hợp lệ hoặc cấu hình GitLab không hợp lệ. | Đọc lại file artifact, parse YAML và kiểm tra bằng CI Lint. |
| Child pipeline không có job. | Generator tạo cấu hình rỗng hoặc các job bị loại bởi rules. | In danh sách job được sinh, tạo job no-op khi không có component. |
| Một component bị thiếu job. | Generator bỏ sót dữ liệu, tên component không hợp lệ hoặc lọc sai. | Kiểm tra đầu vào, allowlist và log quyết định sinh job. |
| Trigger báo sai đường dẫn artifact trên Windows Runner. | Dùng dấu gạch chéo ngược trong path hoặc nhầm đường dẫn server/Runner. | Dùng / và khớp đường dẫn tương đối đã upload. |
| Child pipeline không đọc được biến cần thiết. | Biến không được forward hoặc không thuộc phạm vi child. | Cấu hình trigger:forward rõ ràng và kiểm tra thứ tự ưu tiên biến. |
| Include động không thay đổi theo biến runtime. | GitLab không hỗ trợ CI/CD variables trong phần include của dynamic child config. | Chọn include trong generator hoặc sinh nội dung cấu hình cần dùng trực tiếp. |
| Child pipeline thất bại nhưng pipeline cha thành công. | Trigger job không chờ child hoàn tất. | Dùng strategy: depend hoặc mirror nếu phiên bản hỗ trợ. |
| Child pipeline chạy lệnh ngoài dự kiến. | Đầu vào không được xác thực hoặc generator cho phép script tùy ý. | Giới hạn allowlist, kiểm soát cấu hình và review generator. |
| Artifact hết hạn trước trigger job. | expire_in ngắn hơn thời gian chờ pipeline. | Tăng thời hạn lưu hoặc giảm thời gian chờ trigger job. |

Khi điều tra, kiểm tra theo thứ tự: log generator, file YAML trước upload, danh sách artifact của job, tên job và artifact trong trigger, sau đó là lỗi validation của child pipeline. Không chỉ nhìn trạng thái trigger job; mở log để xác định GitLab dừng ở bước lấy artifact, parse YAML hay tạo job.

## 11. Quy trình thiết kế và kiểm tra

Khi triển khai dynamic child pipeline:

1. **Xác định lý do cần cấu hình động:** danh sách job phải phụ thuộc vào dữ liệu chỉ biết được khi pipeline chạy.
2. **Xác định nguồn dữ liệu:** manifest, danh sách component, kết quả phân tích thay đổi hoặc ma trận kiểm thử.
3. **Thiết kế generator:** đầu vào rõ ràng, đầu ra ổn định và có thể tái lập.
4. **Xác thực đầu vào:** giới hạn tên component, đường dẫn và lựa chọn theo allowlist.
5. **Sinh YAML an toàn:** dùng serializer, không ghép lệnh hoặc trường pipeline từ dữ liệu tùy ý.
6. **Kiểm tra đầu ra:** xác nhận file không rỗng, parse được và có cấu trúc GitLab hợp lệ.
7. **Upload artifact:** khai báo đúng path và thời hạn lưu đủ dài.
8. **Khai báo trigger:** trỏ đúng artifact và job generator; chọn strategy phù hợp.
9. **Kiểm tra kết quả child:** bảo đảm pipeline cha phản ánh trạng thái child theo yêu cầu.
10. **Thử các trường hợp biên:** danh sách rỗng, một component, nhiều component, tên sai định dạng và artifact không tồn tại.
11. **Kiểm tra bảo mật:** xác nhận cấu hình sinh ra không chứa secrets, không cấp quyền vượt nhu cầu và không chạy mã không tin cậy trên Runner đặc quyền.

## 12. Tự kiểm tra

**Tình huống 1:** Job generator tạo generated-child.yml, nhưng trigger job báo không tìm thấy file. Bạn kiểm tra những gì?

Đáp án: kiểm tra file có được tạo trong workspace trước khi job kết thúc, có nằm trong artifacts:paths, trigger có dùng đúng tên job generator và đường dẫn artifact có khớp chính xác hay không. Kiểm tra thêm artifact đã hết hạn chưa.

**Tình huống 2:** Tại sao dynamic child pipeline cần artifact thay vì chỉ ghi YAML ra stdout của generator?

Đáp án: GitLab cần một file cấu hình có thể truy xuất sau khi job generator kết thúc. Artifact lưu file đó và cho phép trigger job tham chiếu rõ ràng qua artifact và job.

**Tình huống 3:** Generator đọc danh sách component từ một file do người dùng có thể chỉnh sửa. Rủi ro nào cần xử lý?

Đáp án: tên component hoặc dữ liệu có thể được đưa vào job name, script, image hay runner tags. Cần allowlist và xác thực dữ liệu, serialize YAML an toàn và không cho dữ liệu tùy ý quyết định lệnh thực thi.

**Tình huống 4:** Vì sao đường dẫn trong trigger:include:artifact nên dùng dấu / ngay cả khi Runner chạy Windows?

Đáp án: GitLab server phân giải đường dẫn artifact khi lấy cấu hình child, nên cú pháp đường dẫn phải phù hợp với hệ điều hành của GitLab server, không phải shell của Runner.

**Tình huống 5:** Một child pipeline đã được tạo nhưng trigger job kết thúc trước khi child hoàn tất. Cần cấu hình gì để pipeline cha chờ kết quả?

Đáp án: đặt strategy depend hoặc mirror nếu phiên bản GitLab hỗ trợ. Khi đó trigger job chờ child pipeline và phản ánh kết quả theo strategy đã chọn.

**Tình huống 6:** File YAML động chứa include cần dùng biến CI/CD để chọn project. Vì sao cấu hình không hoạt động?

Đáp án: GitLab không hỗ trợ CI/CD variables trong phần include của dynamic child pipeline config. Hãy quyết định include trong generator bằng dữ liệu đã xác thực hoặc sinh nội dung cấu hình cần thiết trực tiếp vào artifact.

Dynamic child pipeline cho phép pipeline cha sinh ra cấu trúc pipeline con từ dữ liệu của lần chạy hiện tại. Job generator tạo YAML và lưu thành artifact; trigger job tham chiếu artifact để GitLab tạo child pipeline. Khi kiểm soát đầu vào, xác thực cấu hình và quản lý artifact đúng cách, mô hình này phù hợp với monorepo và hệ thống có tập công việc thay đổi theo source.

## Tài liệu tham khảo

- [GitLab: Dynamic child pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/#dynamic-child-pipelines)
- [GitLab CI/CD YAML syntax: trigger](https://docs.gitlab.com/ci/yaml/#trigger)
- [GitLab CI/CD job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [GitLab CI Lint](https://docs.gitlab.com/ci/yaml/lint/)
