# Entrypoint và lệnh khởi tạo ảnh hưởng đến script

Bài học thuộc chương **Image và services** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Một job có thể dùng đúng image nhưng script vẫn không chạy như mong đợi. Nguyên nhân thường nằm ở cách image khởi động: Docker ENTRYPOINT, CMD, shell mặc định, thư mục làm việc hoặc người dùng mặc định. GitLab Runner cần đưa script do nó tạo vào môi trường của job. Nếu chương trình khởi động của image không tiếp nhận lệnh đó, job có thể dừng trước khi đến dòng script đầu tiên. Với service container, entrypoint và command còn quyết định dịch vụ nào được khởi chạy và liệu dịch vụ có sẵn sàng cho job hay không.

Sau bài học, bạn có thể:

- Phân biệt vai trò của ENTRYPOINT và CMD trong image Docker.
- Giải thích cách Docker executor khởi chạy image và đưa script của job vào container.
- Ghi đè entrypoint của image bằng cấu hình image trong .gitlab-ci.yml.
- Phân biệt entrypoint của job container với entrypoint và command của service container.
- Nhận biết ảnh hưởng của shell, WORKDIR, USER và biến môi trường mặc định đến script.
- Chẩn đoán lỗi job không khởi động, thiếu shell, sai quyền hoặc service chưa sẵn sàng.

## 1. Image là môi trường có hành vi khởi động riêng

Container image không chỉ chứa các chương trình mà job cần. Image còn mang theo metadata quyết định cách container bắt đầu, gồm:

- **ENTRYPOINT:** chương trình chính được khởi chạy khi container bắt đầu.
- **CMD:** lệnh mặc định hoặc các đối số mặc định cho ENTRYPOINT khi không có lệnh khác được cung cấp.
- **WORKDIR:** thư mục làm việc mặc định của tiến trình trong container.
- **USER:** người dùng mặc định chạy tiến trình.
- **ENV:** các biến môi trường mặc định được đặt trong image.

Các thiết lập này được tạo trong Dockerfile và trở thành một phần của image. Khi job dùng image, Runner tạo môi trường từ image đó. Vì vậy, một image được thiết kế để chạy ứng dụng như web server có thể không phù hợp để chạy script CI nếu entrypoint chỉ khởi động server và không tiếp nhận lệnh của Runner.

Ví dụ Dockerfile:

~~~dockerfile
FROM alpine:3.20

WORKDIR /workspace
ENV APP_MODE=ci
COPY ci-entrypoint.sh /usr/local/bin/ci-entrypoint
RUN chmod +x /usr/local/bin/ci-entrypoint
USER root

ENTRYPOINT ["/usr/local/bin/ci-entrypoint"]
CMD ["/bin/sh"]
~~~

Trong ví dụ:

- WORKDIR đặt thư mục làm việc mặc định là /workspace.
- APP_MODE có giá trị mặc định là ci.
- USER chọn tài khoản root cho tiến trình.
- ENTRYPOINT chỉ định chương trình khởi động của container.
- CMD cung cấp lệnh mặc định nếu runtime không truyền lệnh khác.

Trong môi trường CI thật, nên dùng tài khoản không có quyền cao nếu workload cho phép, đồng thời bảo đảm thư mục làm việc và quyền ghi phù hợp với Runner.

## 2. Phân biệt ENTRYPOINT và CMD

ENTRYPOINT xác định chương trình chính của container. CMD cung cấp lệnh mặc định hoặc tham số mặc định cho chương trình đó. Khi runtime truyền lệnh mới, CMD mặc định có thể bị thay thế; ENTRYPOINT thường vẫn được giữ lại trừ khi cấu hình runtime ghi đè nó.

Hai kiểu khai báo phổ biến trong Dockerfile:

~~~dockerfile
# Exec form: chương trình được gọi trực tiếp
ENTRYPOINT ["/usr/local/bin/ci-entrypoint"]
CMD ["--mode", "ci"]
~~~

~~~dockerfile
# Shell form: lệnh được chạy thông qua shell mặc định của image
ENTRYPOINT /usr/local/bin/ci-entrypoint
~~~

Với image dành cho CI, exec form thường dễ kiểm soát hơn. Nó tránh lớp shell trung gian ngoài ý muốn và giúp tiến trình nhận tín hiệu dừng trực tiếp hơn. Shell form chạy lệnh qua /bin/sh -c; ở dạng này, Docker không chuyển tiếp đối số CMD hoặc lệnh runtime theo cách của exec form. Vì vậy, một shell-form ENTRYPOINT có thể bỏ qua lệnh do Runner truyền vào. Shell form cũng có thể khiến tiến trình chạy dưới dạng tiến trình con của shell, ảnh hưởng đến tín hiệu và việc dọn dẹp khi container kết thúc.

Hãy hình dung image có:

~~~dockerfile
ENTRYPOINT ["/usr/local/bin/ci-entrypoint"]
CMD ["serve"]
~~~

Khi chạy ứng dụng bình thường, container có thể khởi động ci-entrypoint với đối số serve. Trong job CI, Runner cung cấp lệnh để thực thi script. Nếu entrypoint không được thiết kế để nhận và chuyển tiếp lệnh do Runner cung cấp, nó có thể tiếp tục chạy ứng dụng, hiểu sai đối số hoặc thoát với lỗi. Khi đó, script của job không được thực thi như dự kiến.

Điểm quan trọng: ENTRYPOINT không phải trường script của GitLab. ENTRYPOINT là hành vi khởi động của image. Runner vẫn chịu trách nhiệm chuẩn bị và chạy các lệnh CI trong môi trường mà executor tạo ra.

## 3. Docker executor đưa script của job vào image như thế nào?

Với Docker executor, Runner tạo container từ image được chọn cho job, sau đó chuẩn bị shell và script để thực thi bên trong container. Image dùng cho job cần có shell tương thích với cấu hình Runner, thường là sh hoặc bash trên Linux. Nếu image có ENTRYPOINT, entrypoint phải tương thích với cách Runner khởi chạy shell và lệnh của job, hoặc cần được ghi đè.

Ví dụ job dùng image công cụ:

~~~yaml
build_app:
  stage: build
  image: node:22
  script:
    - node --version
    - npm ci
    - npm run build
~~~

Image node:22 có môi trường Node.js và shell phù hợp để chạy các lệnh trên. Runner khởi động container, đưa mã nguồn vào workspace và thực thi script. Nếu image được tùy biến với entrypoint riêng, cần kiểm tra entrypoint đó có cho phép Runner chạy shell hay không.

### Ghi đè ENTRYPOINT bằng image:entrypoint

GitLab hỗ trợ đặt entrypoint cho image ngay trong cấu hình job. Với Docker executor, có thể dùng một mảng rỗng dạng chuỗi để xóa entrypoint do image khai báo:

~~~yaml
build_with_custom_image:
  stage: build
  image:
    name: registry.example.com/ci/build-tools:1.4
    entrypoint: [""]
  script:
    - ./ci/build.sh
    - ./ci/package.sh
~~~

Trong ví dụ, Runner dùng image build-tools:1.4 nhưng bỏ qua ENTRYPOINT mặc định của image. Runner có thể khởi chạy shell để thực thi script theo cơ chế của Docker executor. Image vẫn phải chứa shell tương thích; xóa entrypoint không thể bổ sung shell nếu image không có shell.

Chỉ ghi đè entrypoint khi hiểu rõ hành vi khởi động của image. Nếu entrypoint đang thực hiện khởi tạo bắt buộc như tạo chứng chỉ, chuẩn bị quyền thư mục hoặc chờ tài nguyên, việc xóa nó có thể làm môi trường không còn đúng. Khi đó, hãy sửa entrypoint để nó hỗ trợ lệnh CI hoặc tạo một image chuyên dụng cho pipeline.

### Giữ entrypoint nhưng chuyển tiếp lệnh

Nếu cần giữ bước khởi tạo, hãy thiết kế entrypoint để hoàn tất phần chuẩn bị rồi chuyển quyền điều khiển cho lệnh mà Runner truyền vào. Một entrypoint shell đơn giản có thể như sau:

~~~sh
#!/bin/sh
set -eu

if [ -x /usr/local/bin/prepare-ci ]; then
  /usr/local/bin/prepare-ci
fi

exec "$@"
~~~

Lệnh exec "$@" thay tiến trình entrypoint bằng lệnh nhận được. Nhờ vậy, sau bước chuẩn bị, shell và script do Runner yêu cầu có thể tiếp tục chạy. Nếu entrypoint bỏ qua đối số, chạy một daemon ở foreground hoặc không chuyển tiếp lệnh, job có thể bị treo hoặc kết thúc trước khi script bắt đầu.

Entry point nên ngắn, có thể chạy lặp lại an toàn, trả mã thoát rõ ràng khi khởi tạo thất bại và không in thông tin bí mật. Không nên thực hiện build hoặc kiểm thử dài trong entrypoint; đặt công việc đó trong before_script hoặc script để trạng thái và log của job phản ánh đúng bước thực hiện.

## 4. Shell, WORKDIR, USER và ENV ảnh hưởng đến script

Ngay cả khi entrypoint không gây cản trở, các metadata khác của image vẫn có thể làm script chạy khác dự kiến.

| Thiết lập trong image | Ảnh hưởng đến job | Dấu hiệu lỗi thường gặp |
|---|---|---|
| Shell có sẵn | Runner cần shell phù hợp để thực thi script. | Không tìm thấy sh hoặc bash; job không khởi động được. |
| WORKDIR | Quyết định thư mục làm việc ban đầu của tiến trình. | Lệnh dùng đường dẫn tương đối không tìm thấy file. |
| USER | Quyết định quyền mặc định khi chạy lệnh. | Permission denied khi cài dependency, ghi cache hoặc tạo artifact. |
| ENV | Cung cấp biến môi trường mặc định cho tiến trình trong container. | Script dùng nhầm endpoint, chế độ hoặc đường dẫn mặc định. |
| ENTRYPOINT | Quyết định chương trình khởi động và cách nhận lệnh. | Script không chạy, container thoát hoặc job treo. |
| CMD | Cung cấp lệnh/đối số mặc định khi không có lệnh runtime thay thế. | Image chạy chế độ mặc định ngoài dự kiến khi được dùng ngoài CI. |

### Shell phải tương thích

Một image tối giản có thể chỉ chứa ứng dụng đã biên dịch mà không có shell. Image kiểu scratch hoặc một số image distroless thường không thể chạy script shell theo cách thông thường. Trong trường hợp đó, hãy chọn image CI có shell, xây dựng một image chuyên dụng chứa công cụ và shell cần thiết, hoặc thiết kế cách thực thi phù hợp với executor và Runner đang dùng.

Không nên giả định mọi image Linux đều có bash. Nhiều image nhỏ chỉ có /bin/sh. Nếu script dùng cú pháp riêng của Bash, hãy bảo đảm Bash có trong image và Runner được cấu hình sử dụng Bash; nếu không, viết script tương thích POSIX sh.

### WORKDIR và đường dẫn tương đối

Runner chuẩn bị workspace của dự án trong container và có thể đặt thư mục làm việc cho job theo cấu hình executor. WORKDIR trong image là mặc định của image, nhưng không nên giả định nó luôn là thư mục cuối cùng khi script bắt đầu vì Runner có thể chỉ định working directory riêng. Để tránh phụ thuộc vào thư mục mặc định, hãy kiểm tra pwd và cấu trúc workspace khi debug. Ưu tiên dùng đường dẫn trong repository một cách nhất quán.

### USER và quyền ghi

Image có thể khai báo USER là tài khoản không phải root. Đây thường là lựa chọn tốt về bảo mật, nhưng tài khoản đó cần quyền phù hợp để đọc source, cài dependency vào vùng cho phép và tạo file artifact. Không nên chuyển sang root chỉ để che một lỗi quyền; hãy điều chỉnh owner, group hoặc đường dẫn ghi cần thiết.

### ENV và biến CI/CD

ENV trong image cung cấp giá trị mặc định. GitLab Runner cũng truyền các biến CI/CD vào job. Khi cùng tên biến xuất hiện ở nhiều cấp, kết quả phụ thuộc quy tắc ưu tiên biến của GitLab và môi trường thực thi. Hãy tránh đặt mặc định trong image cho những biến điều khiển môi trường phát hành hoặc thông tin xác thực. Các giá trị nhạy cảm cần được quản lý bằng CI/CD variables hoặc secret provider.

## 5. Entrypoint và command của service container

Job image và service image có vai trò khác nhau:

- **Job image** cung cấp môi trường chạy script của job.
- **Service image** chạy một dịch vụ phụ trợ, chẳng hạn PostgreSQL, Redis hoặc một API giả lập để kiểm thử.

Service container không nhận script của job. Nó cần khởi động tiến trình dịch vụ và tiếp tục chạy để job kết nối đến. Nếu entrypoint hoặc command của service thoát ngay, job sẽ không có dịch vụ để sử dụng.

Ví dụ:

~~~yaml
integration_test:
  stage: test
  image: postgres:16
  services:
    - name: postgres:16
      alias: db
      command: ["postgres", "-c", "max_connections=100"]
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: app
    POSTGRES_PASSWORD: test-only-password
    DB_HOST: db
  script:
    - pg_isready -h "$DB_HOST" -p 5432
    - ./run-integration-tests.sh
~~~

Trong ví dụ, service khởi chạy PostgreSQL với tham số cấu hình bổ sung. Job image cũng là postgres:16 để có công cụ pg_isready minh họa việc kiểm tra dịch vụ. Với ứng dụng thật, có thể dùng image riêng chứa test runner và client phù hợp.

GitLab Runner có cơ chế kiểm tra service container sau khi khởi chạy, nhưng container đã chạy chưa chắc ứng dụng bên trong đã sẵn sàng nhận kết nối. Hãy kiểm tra readiness bằng client hoặc health check phù hợp trước khi chạy kiểm thử. Nếu cần ghi đè chương trình khởi động của service, có thể dùng entrypoint trong khai báo service trên executor hỗ trợ:

~~~yaml
services:
  - name: registry.example.com/ci/test-db:16
    alias: db
    entrypoint: ["/usr/local/bin/start-test-db"]
    command: ["--listen-address=0.0.0.0"]
~~~

entrypoint chỉ định chương trình khởi động của service; command cung cấp lệnh hoặc đối số chạy cho chương trình đó. Cần kiểm tra cú pháp và khả năng hỗ trợ của phiên bản GitLab Runner/executor đang dùng. Không dùng cấu hình service để thay thế script của job.

## 6. before_script không phải ENTRYPOINT

Hai cơ chế này có thể cùng làm công việc khởi tạo, nhưng chạy ở hai lớp khác nhau:

| Cơ chế | Ai thực thi? | Thời điểm | Mục đích |
|---|---|---|---|
| ENTRYPOINT | Container runtime khởi chạy chương trình trong image | Khi container bắt đầu | Chuẩn bị tiến trình hoặc môi trường trước khi lệnh chính chạy |
| before_script | GitLab Runner chạy trong shell của job | Sau khi môi trường job được chuẩn bị | Thực hiện các bước chuẩn bị riêng của job |
| script | GitLab Runner chạy trong shell của job | Phần công việc chính | Build, kiểm thử, đóng gói hoặc triển khai |
| after_script | GitLab Runner chạy trong shell riêng cho bước này | Sau script theo vòng đời job | Dọn dẹp hoặc thu thập thông tin bổ sung |

Ví dụ:

~~~yaml
build_app:
  image:
    name: registry.example.com/ci/node:22
    entrypoint: [""]
  before_script:
    - node --version
    - npm ci
  script:
    - npm run build
~~~

Ở đây, Runner bỏ entrypoint mặc định của image rồi chạy shell. before_script cài dependency trước công việc chính; script thực hiện build. Nếu đưa npm ci vào entrypoint, bước cài đặt sẽ bị gắn với vòng đời container và khó quan sát, tái sử dụng hoặc điều khiển theo từng job hơn.

Không dùng ENTRYPOINT để thay thế các điều kiện pipeline như rules, needs hoặc when. Những điều kiện đó do GitLab quyết định trước khi Runner tạo môi trường thực thi.

## 7. Các lỗi thường gặp và cách chẩn đoán

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Job không chạy được shell hoặc báo không tìm thấy sh/bash. | Image không chứa shell mà Runner cần. | Chọn image CI có shell hoặc xây dựng image chuyên dụng. |
| Container thoát ngay, script chưa xuất hiện trong log. | ENTRYPOINT chạy ứng dụng rồi thoát, hoặc không tiếp nhận lệnh do Runner truyền vào. | Kiểm tra Dockerfile; dùng image:entrypoint để ghi đè hoặc sửa entrypoint chuyển tiếp bằng exec "$@". |
| Job bị treo trước lệnh đầu tiên. | ENTRYPOINT chạy tiến trình foreground, chờ tín hiệu hoặc không chuyển tiếp đến shell. | Xem log prepare, thử override entrypoint trong job thử nghiệm và kiểm tra tiến trình chính. |
| Lệnh tương đối báo không tìm thấy file. | WORKDIR hoặc workspace không như dự kiến. | In pwd, kiểm tra cấu trúc thư mục và dùng đường dẫn phù hợp. |
| Lệnh ghi artifact hoặc cache báo Permission denied. | USER của image không có quyền ghi vào workspace hoặc thư mục đích. | Kiểm tra UID/GID, owner và quyền thư mục; cấp quyền tối thiểu cần thiết. |
| Script dùng nhầm chế độ hoặc endpoint. | ENV trong image cung cấp giá trị mặc định không phù hợp hoặc bị nhầm với biến CI/CD. | Kiểm tra biến được truyền vào job và đặt giá trị rõ ràng ở cấp phù hợp. |
| Service container chạy nhưng kiểm thử không kết nối được. | Dịch vụ chưa sẵn sàng, sai alias/port hoặc command khởi chạy sai. | Kiểm tra log service, alias, cổng và readiness trước khi chạy test. |
| Service thoát ngay sau khi khởi động. | ENTRYPOINT/command kết thúc hoặc daemon chạy nền rồi tiến trình chính thoát. | Cấu hình dịch vụ chạy foreground và kiểm tra tiến trình PID 1. |

Khi điều tra, hãy xác định lỗi xuất hiện ở giai đoạn tạo container, khởi động entrypoint, chạy shell, thực thi script hay khởi động service. Đừng chỉ đọc dòng lỗi cuối cùng; log prepare và các thông báo ngay trước lệnh đầu tiên thường cho biết container đã khởi động đến đâu.

## 8. Quy trình kiểm tra một image dành cho CI

Trước khi đưa image mới vào pipeline:

1. **Xem metadata image:** kiểm tra ENTRYPOINT, CMD, WORKDIR, USER, ENV và shell có sẵn.
2. **Kiểm tra cách Runner sử dụng image:** xác định executor và shell mà Runner dùng; không suy ra executor từ tên tag hoặc image.
3. **Thử chạy job nhỏ:** in phiên bản shell và công cụ cần thiết, kiểm tra script đầu tiên thực sự được thực thi.
4. **Kiểm tra entrypoint:** nếu image có entrypoint tùy chỉnh, xác nhận nó tiếp nhận lệnh của Runner hoặc cấu hình ghi đè có chủ đích.
5. **Kiểm tra quyền:** tạo một file trong workspace và xác nhận job có thể đọc/ghi đúng phạm vi.
6. **Kiểm tra service riêng:** xem entrypoint, command, port và readiness của từng service container.
7. **Ghim phiên bản image:** dùng tag phiên bản rõ ràng hoặc digest khi cần tái lập môi trường; tránh phụ thuộc vào tag latest thay đổi theo thời gian.
8. **Đọc toàn bộ log:** phân biệt lỗi khởi động image với lỗi trong before_script hoặc script.

Ví dụ job kiểm tra image:

~~~yaml
inspect_ci_image:
  stage: validate
  image:
    name: registry.example.com/ci/build-tools:1.4
    entrypoint: [""]
  script:
    - echo "Shell and toolchain check"
    - pwd
    - id
    - command -v sh
    - command -v bash || true
    - git --version
    - touch image-write-check.tmp
    - test -f image-write-check.tmp
~~~

Đây là job chẩn đoán minh họa. Các lệnh command -v xác nhận shell và công cụ có trong PATH; touch và test xác nhận workspace có thể ghi. Xóa file thử nghiệm sau khi kiểm tra nếu job tiếp tục dùng workspace đó.

## 9. Tự kiểm tra

**Tình huống 1:** Một image có ENTRYPOINT khởi chạy web server ở foreground. Khi dùng image đó cho job CI, script không bắt đầu. Bạn nên kiểm tra gì?

Đáp án: kiểm tra ENTRYPOINT có tiếp nhận lệnh shell do Runner truyền vào không. Nếu image không cần bước khởi tạo đó trong CI, có thể ghi đè entrypoint bằng image:entrypoint: [""] trong job. Nếu cần giữ khởi tạo, sửa entrypoint để hoàn tất chuẩn bị rồi exec lệnh nhận được.

**Tình huống 2:** Bạn đặt CMD ["serve"] trong Dockerfile. Khi Runner chạy job, có thể giả định container luôn chạy lệnh serve không?

Đáp án: không. CMD là lệnh hoặc đối số mặc định và có thể bị lệnh do runtime cung cấp thay thế. Runner cần chạy script CI, nên không dựa vào CMD để thực hiện công việc chính của job.

**Tình huống 3:** Một image dùng USER app và script không thể tạo artifact. Nguyên nhân có thể là gì?

Đáp án: tài khoản app không có quyền ghi vào workspace hoặc thư mục đầu ra. Kiểm tra UID/GID, owner và quyền của đường dẫn; chỉ cấp quyền cần thiết thay vì mặc định chạy toàn bộ job bằng root.

**Tình huống 4:** Service PostgreSQL đã có container nhưng kiểm thử báo connection refused. Điều đó có chứng minh image sai không?

Đáp án: chưa. Container có thể đã chạy nhưng PostgreSQL chưa sẵn sàng, chưa lắng nghe đúng cổng hoặc command/entrypoint cấu hình sai. Kiểm tra log service, hostname alias, port và readiness trước khi kết luận.

**Tình huống 5:** Vì sao before_script thường phù hợp hơn cho bước cài dependency riêng của job?

Đáp án: before_script chạy trong ngữ cảnh shell của job, được ghi nhận trong log và có thể thay đổi theo job. ENTRYPOINT thuộc image, chạy khi container bắt đầu và thường dùng cho khởi tạo chung cần thiết trước khi Runner thực thi script.

Khi hiểu ENTRYPOINT, CMD và các thiết lập mặc định của image, bạn có thể chọn hoặc xây dựng image tương thích với GitLab Runner. Job container cần chuyển quyền điều khiển cho shell và script đúng cách; service container cần duy trì tiến trình dịch vụ và sẵn sàng nhận kết nối. Phân biệt hai luồng khởi động này giúp pipeline tránh lỗi trước khi script bắt đầu và vận hành ổn định hơn.
