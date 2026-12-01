# needs:artifacts và dependencies trong luồng truyền sản phẩm

Bài học thuộc chương **Stage và đồ thị phụ thuộc** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Trong một pipeline, mỗi job thường chạy trong môi trường riêng. Tệp mà job build tạo ra không tự động xuất hiện trong job kiểm thử hoặc đóng gói tiếp theo. GitLab CI/CD cung cấp **artifact** để lưu và truyền đầu ra giữa các job. Hai cơ chế thường dùng để chọn artifact cần nhận là **dependencies** và **needs:artifacts**. Hiểu đúng hai cơ chế này giúp pipeline truyền đúng sản phẩm, tránh tải thừa tệp và tổ chức luồng thực thi phù hợp.

Sau bài học, bạn có thể:

- Giải thích artifact được tạo và truyền giữa các job như thế nào.
- Phân biệt vai trò điều khiển thứ tự chạy của needs với vai trò chọn artifact của needs:artifacts.
- Dùng dependencies để giới hạn artifact tải về trong pipeline chạy theo stage.
- Chọn giữa needs:artifacts và dependencies theo cấu trúc pipeline.
- Thiết kế luồng build → test → package có kiểm soát đầu vào và xử lý các lỗi artifact thường gặp.

## 1. Artifact là sản phẩm được truyền giữa các job

Job chạy trên runner và có thư mục làm việc riêng. Khi job kết thúc, các tệp được tạo trong workspace của job không mặc nhiên tồn tại trong workspace của job khác. Nếu job sau cần dùng đầu ra đó, job tạo ra phải khai báo artifact để GitLab lưu trữ và cung cấp cho các job tiếp theo.

Ví dụ, job build_app biên dịch ứng dụng và tạo thư mục dist/. Job unit_test cần thư mục này để kiểm thử, còn job package_app cần nó để tạo gói phát hành. Cấu hình artifacts chỉ ra những đường dẫn cần lưu:

~~~yaml
build_app:
  stage: build
  script:
    - ./build.sh
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
~~~

artifacts:paths xác định tệp hoặc thư mục tương đối với thư mục làm việc của dự án cần được lưu sau job. expire_in đặt thời hạn lưu artifact. Nếu không khai báo thời hạn riêng, GitLab áp dụng chính sách lưu artifact mặc định của instance hoặc dự án. Artifact có thể được tải từ trang job hoặc được job khác tải xuống theo cấu hình.

Khi một job tiêu thụ artifact, runner tải artifact về workspace của job đó trước khi chạy script. Ví dụ, nếu artifact chứa dist/app.bin, job sau có thể đọc tệp ở đường dẫn dist/app.bin sau khi artifact được tải thành công.

### Artifact khác cache

Artifact và cache đều có thể chuyển dữ liệu giữa các lần chạy job, nhưng mục đích khác nhau:

| Cơ chế | Mục đích chính | Ví dụ |
|---|---|---|
| artifacts | Lưu đầu ra của một job để tải xuống, kiểm tra hoặc truyền cho job khác. | Gói build, báo cáo kiểm thử, file nhị phân, bundle frontend. |
| cache | Tái sử dụng dữ liệu để giảm thời gian thực hiện các lần chạy sau. | Thư mục dependency của npm, Maven hoặc Gradle. |

Artifact là sản phẩm của một lần chạy cụ thể và thường là đầu vào cần xác định cho bước tiếp theo. Cache là tối ưu hiệu năng; cache có thể không tồn tại hoặc bị làm mới mà pipeline vẫn phải chạy đúng. Không dùng cache thay cho artifact khi cần bảo đảm job đóng gói nhận đúng sản phẩm mà job build đã tạo.

## 2. Stage và dependencies: giữ luồng chạy theo chặng

Với pipeline tổ chức theo stage truyền thống, GitLab chạy các job trong stage sau khi các job cần thiết của stage trước hoàn tất. Theo mặc định, một job có thể tải artifact từ các job ở những stage trước đó. Khi pipeline có nhiều job tạo artifact, job tiêu thụ có thể tải nhiều dữ liệu hơn mức cần thiết.

dependencies cho phép chỉ định những job ở stage trước mà job hiện tại cần tải artifact. Từ khóa này **chỉ điều khiển việc tải artifact**; nó không thay đổi thứ tự chạy theo stage.

~~~yaml
stages:
  - build
  - test
  - package

build_app:
  stage: build
  script:
    - ./build.sh
  artifacts:
    paths:
      - dist/

unit_test:
  stage: test
  dependencies:
    - build_app
  script:
    - ./test.sh dist/

package_app:
  stage: package
  dependencies:
    - build_app
  script:
    - mkdir -p release
    - cp -R dist release/app
    - tar -czf app.tar.gz release/
  artifacts:
    paths:
      - app.tar.gz
~~~

Trong ví dụ này:

- build_app tạo dist/ và lưu thư mục đó thành artifact.
- unit_test thuộc stage test, chỉ tải artifact từ build_app, rồi kiểm thử sản phẩm trong dist/.
- package_app thuộc stage package, cũng chỉ tải artifact từ build_app để tạo app.tar.gz.
- dependencies không làm package_app chạy sớm hơn. Job vẫn tuân theo thứ tự stage: phải đợi stage test hoàn tất theo quy tắc pipeline trước khi bắt đầu stage package.

Nếu không khai báo dependencies, job tải artifact từ các job thuộc những stage trước theo hành vi mặc định. Nếu khai báo danh sách, GitLab chỉ tải artifact từ các job được liệt kê. Nếu không cần artifact nào, có thể dùng danh sách rỗng:

~~~yaml
lint:
  stage: test
  dependencies: []
  script:
    - ./lint.sh
~~~

dependencies: [] ngăn job tải artifact từ các stage trước, nhưng job vẫn phải chờ stage trước theo thứ tự thực thi thông thường. Điều này hữu ích với job lint hoặc kiểm tra cấu hình không cần sản phẩm build.

dependencies chỉ nên tham chiếu các job ở stage trước. Không dùng nó để tạo quan hệ phụ thuộc giữa hai job cùng stage hoặc để thay đổi thứ tự chạy. Nếu mục tiêu là tổ chức lịch chạy theo quan hệ phụ thuộc giữa các job, hãy xem needs.

## 3. needs tạo đồ thị phụ thuộc giữa các job

needs khai báo những job mà job hiện tại cần chờ. Khi dùng needs, GitLab có thể lập lịch job theo đồ thị phụ thuộc (DAG), thay vì bắt buộc đợi toàn bộ stage trước hoàn tất.

Ví dụ, pipeline có hai nhánh build độc lập:

~~~yaml
stages:
  - build
  - test
  - package

build_api:
  stage: build
  script:
    - ./build-api.sh
  artifacts:
    paths:
      - dist/api/

build_web:
  stage: build
  script:
    - ./build-web.sh
  artifacts:
    paths:
      - dist/web/

test_api:
  stage: test
  needs:
    - job: build_api
      artifacts: true
  script:
    - ./test-api.sh dist/api/

test_web:
  stage: test
  needs:
    - job: build_web
      artifacts: true
  script:
    - ./test-web.sh dist/web/
~~~

test_api có thể bắt đầu ngay khi build_api hoàn tất thành công, kể cả khi build_web vẫn đang chạy. Tương tự, test_web chỉ cần chờ build_web. Các job kiểm thử không cần đợi tất cả job trong stage build hoàn tất như cách tổ chức stage thuần túy.

Khi một job khai báo needs, danh sách này xác định các job mà nó phụ thuộc. Job có thể bắt đầu khi những job được liệt kê hoàn tất thành công (hoặc theo chính sách trạng thái của từng job). Các job không nằm trong needs không tự động trở thành điều kiện chờ của job đó.

needs còn ảnh hưởng đến việc tải artifact: job chỉ tải artifact từ những job được liệt kê trong needs, với tùy chọn artifacts quyết định có tải hay không. Đây là lý do cần đọc needs và needs:artifacts cùng nhau.

## 4. needs:artifacts chọn artifact từ các job phụ thuộc

Mỗi mục trong danh sách needs có thể khai báo artifacts: true hoặc artifacts: false:

~~~yaml
package_release:
  stage: package
  needs:
    - job: build_api
      artifacts: true
    - job: build_web
      artifacts: true
    - job: test_api
      artifacts: false
    - job: test_web
      artifacts: false
  script:
    - mkdir -p release
    - cp -R dist/api release/api
    - cp -R dist/web release/web
    - tar -czf release.tar.gz release/
  artifacts:
    paths:
      - release.tar.gz
~~~

GitLab xử lý danh sách này theo hai ý nghĩa:

- job xác định quan hệ phụ thuộc. package_release phải đợi các job được liệt kê hoàn tất theo quy tắc của pipeline.
- artifacts: true cho phép tải artifact của job đó về workspace hiện tại. artifacts: false giữ quan hệ phụ thuộc nhưng không tải artifact từ job đó.

Trong ví dụ, package_release cần đầu ra build của build_api và build_web, vì vậy hai mục này bật artifacts: true. Nó cũng cần kết quả thành công của test_api và test_web trước khi đóng gói, nhưng không cần tải artifact từ các job kiểm thử, vì vậy hai mục này đặt artifacts: false.

Khi dùng dạng khai báo needs có job, giá trị artifacts mặc định là true nếu không ghi rõ. Có thể viết ngắn needs: [build_api, build_web] khi chỉ cần phụ thuộc và tải artifact mặc định từ các job đó. Dạng dài giúp người đọc nhìn rõ job nào cung cấp sản phẩm và job nào chỉ là điều kiện hoàn tất.

### Phân biệt needs với needs:artifacts

Không nên hiểu needs:artifacts là một cơ chế độc lập để lập lịch. needs tạo cạnh phụ thuộc trong đồ thị; tùy chọn artifacts trên từng cạnh quyết định việc truyền tệp:

| Cấu hình | Job phải chờ job nguồn? | Artifact từ job nguồn được tải? |
|---|---:|---:|
| needs: - job: build_app | Có | Có, mặc định |
| needs: - job: build_app với artifacts: true | Có | Có |
| needs: - job: build_app với artifacts: false | Có | Không |
| Không có needs tới build_app | Không tạo quan hệ chờ qua needs | Không tải artifact qua danh sách needs |

Nếu artifacts: false, job vẫn chờ job nguồn. Tùy chọn này không có nghĩa là bỏ qua kiểm thử hoặc bỏ quan hệ phụ thuộc; nó chỉ tắt việc tải artifact của job nguồn.

## 5. Kết hợp đồ thị phụ thuộc với luồng truyền sản phẩm

Hãy xem một pipeline có hai thành phần API và Web. Hai job build chạy song song. Mỗi job kiểm thử cần đúng artifact tương ứng. Job đóng gói chỉ chạy khi cả hai nhánh kiểm thử hoàn tất, đồng thời nhận hai sản phẩm build để tạo gói phát hành.

~~~mermaid
flowchart TD
    A[build_api] -->|artifact: dist/api| C[test_api]
    B[build_web] -->|artifact: dist/web| D[test_web]
    A -->|artifact: true| E[package_release]
    B -->|artifact: true| E
    C -->|needs, artifacts: false| E
    D -->|needs, artifacts: false| E
~~~

Luồng này có bốn điểm:

1. build_api và build_web độc lập nên có thể chạy song song.
2. test_api cần artifact từ build_api; test_web cần artifact từ build_web.
3. package_release cần đợi cả hai job build và cả hai job test. Nó chỉ tải artifact từ hai job build.
4. Khi đóng gói hoàn tất, package_release có thể công bố release.tar.gz làm artifact cho người dùng hoặc job tiếp theo.

Đây là ví dụ phù hợp với needs:artifacts vì pipeline muốn khai thác DAG để giảm thời gian chờ, đồng thời chỉ truyền các sản phẩm thực sự cần thiết.

### Khi nào dùng dependencies, khi nào dùng needs:artifacts?

| Nhu cầu | Lựa chọn phù hợp | Lý do |
|---|---|---|
| Pipeline chạy theo thứ tự stage và chỉ muốn chọn artifact từ một vài job ở stage trước. | dependencies | Chọn nguồn artifact mà không thay đổi thứ tự stage. |
| Muốn job bắt đầu ngay khi các job đầu vào cụ thể hoàn tất, không cần chờ toàn bộ stage trước. | needs | Tạo đồ thị phụ thuộc và cho phép lập lịch sớm hơn. |
| Muốn vừa tạo quan hệ phụ thuộc, vừa chọn job nào truyền artifact. | needs:artifacts | Kết hợp điều kiện chờ với lựa chọn artifact trên từng job nguồn. |
| Job không cần artifact từ stage trước và vẫn dùng thứ tự stage. | dependencies: [] | Tắt tải artifact nhưng không thay đổi lịch chạy. |
| Job dùng needs và chỉ cần chờ một job, không cần tệp của job đó. | needs với artifacts: false | Giữ điều kiện hoàn tất mà không truyền dữ liệu. |

Không khai báo needs và dependencies đồng thời trong cùng một job. Hai cơ chế này mô tả hai cách tổ chức luồng artifact khác nhau; GitLab khuyến nghị không kết hợp chúng. Hãy chọn một cách phù hợp với mô hình scheduling của job.

## 6. Các lỗi thường gặp khi truyền artifact

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Job sau báo không tìm thấy thư mục hoặc tệp build. | Job nguồn chưa khai báo artifacts:paths, đường dẫn sai hoặc job tiêu thụ không tải artifact từ nguồn đó. | Mở job nguồn, kiểm tra tệp thực tế và phần upload artifact; đối chiếu dependencies hoặc needs:artifacts. |
| Job dùng needs chạy nhưng không có tệp cần thiết. | Mục needs đặt artifacts: false, hoặc job tạo artifact không nằm trong danh sách needs. | Kiểm tra từng mục needs và giá trị artifacts. |
| Job không bắt đầu dù một job build đã xong. | Job còn phụ thuộc vào các job khác trong needs, hoặc một job bắt buộc chưa hoàn tất/thất bại. | Đọc danh sách needs và trạng thái của từng job nguồn. |
| Job đóng gói tải nhiều artifact không cần thiết. | Job theo stage không giới hạn nguồn bằng dependencies, hoặc danh sách needs chứa nhiều nguồn artifact hơn mức cần thiết. | Liệt kê chính xác đầu vào cần dùng; thu hẹp dependencies hoặc đặt artifacts: false cho các cạnh chỉ cần chờ. |
| Job báo artifact không tồn tại hoặc hết hạn. | Artifact đã hết thời hạn lưu, bị xóa hoặc không được upload thành công. | Kiểm tra expire_in, trạng thái job nguồn và log upload artifact. |
| Job cần artifact nhưng nhận phiên bản sản phẩm không như dự kiến. | Job nguồn hoặc pipeline được chọn không khớp commit, hoặc nhiều job tạo tệp cùng đường dẫn. | Đối chiếu pipeline ID, commit SHA, job nguồn và cấu trúc thư mục artifact. |

Một số nguyên tắc giúp tránh lỗi:

- Đặt tên thư mục đầu ra rõ ràng, ví dụ dist/api/, dist/web/, reports/ và release/.
- Khai báo chính xác các đường dẫn trong artifacts:paths; kiểm tra chúng tương đối với thư mục làm việc của dự án.
- Chỉ truyền artifact cần thiết cho job tiêu thụ. Điều này giảm thời gian tải và tránh ghi đè tệp không liên quan.
- Dùng artifacts:expire_in phù hợp với thời gian cần lưu và thời điểm job downstream chạy.
- Đối chiếu commit SHA khi điều tra để bảo đảm artifact thuộc đúng phiên bản mã nguồn.
- Đừng dựa vào cache để chuyển sản phẩm bắt buộc giữa các job.

## 7. Lưu ý khi thiết kế needs

needs làm thay đổi đồ thị thực thi nên cần khai báo đầy đủ các điều kiện thực sự cần thiết:

- Nếu job đóng gói phải đợi kiểm thử thành công, hãy đưa job kiểm thử vào needs, kể cả khi không cần artifact từ job kiểm thử. Dùng artifacts: false nếu chỉ cần điều kiện hoàn tất.
- Nếu chỉ đưa các job build vào needs, job đóng gói có thể bắt đầu sau khi build xong mà không đợi các job test không được liệt kê. Điều này có thể tạo ra một luồng phát hành không an toàn.
- Nếu job cần artifact, phải khai báo job tạo artifact trong needs và bật artifacts: true (hoặc dựa vào giá trị mặc định true). Đừng giả định artifact từ mọi job ở stage trước sẽ tự động được tải như cách pipeline không dùng needs.
- needs tạo quan hệ chờ và tải artifact trong cùng pipeline. Nếu cần lấy artifact từ pipeline hoặc dự án khác, cần xem các cơ chế chuyên biệt như needs:project hoặc needs:pipeline:job và các giới hạn tương ứng; chúng nằm ngoài phạm vi bài thực hành này.
- Job được tham chiếu trong needs cần có mặt trong pipeline. Nếu rules khiến một job nguồn không được tạo, hãy thiết kế điều kiện phù hợp hoặc nghiên cứu tùy chọn optional cho quan hệ phụ thuộc có thể vắng mặt.

Khi một job có needs, không nên trông chờ stage là hàng rào đồng bộ duy nhất. Đồ thị phụ thuộc mới là cơ sở để xác định khi nào job có thể chạy. Hãy biểu diễn rõ các điều kiện thành công cần thiết trước khi đóng gói hoặc triển khai.

## 8. Quy trình thiết kế và kiểm tra luồng artifact

Khi xây dựng pipeline cho một sản phẩm phần mềm, hãy thực hiện theo trình tự:

1. **Liệt kê đầu ra:** xác định job nào tạo binary, bundle, báo cáo hoặc gói cài đặt; ghi rõ đường dẫn và job tiêu thụ.
2. **Khai báo artifact ở nguồn:** dùng artifacts:paths để lưu đúng đầu ra. Chọn expire_in phù hợp với thời gian pipeline cần dùng artifact.
3. **Chọn mô hình thực thi:** nếu cần đợi toàn bộ stage, giữ thứ tự stage; nếu muốn job chạy ngay khi các đầu vào cụ thể sẵn sàng, thiết kế needs.
4. **Chọn nguồn artifact:** với pipeline theo stage, dùng dependencies để giới hạn nguồn; với DAG, dùng needs:artifacts để chọn nguồn trên từng cạnh.
5. **Khai báo điều kiện kiểm thử:** bảo đảm job package hoặc deploy phải chờ các job kiểm thử bắt buộc. Có thể đặt artifacts: false cho job kiểm thử nếu không cần báo cáo của chúng trong bước đóng gói.
6. **Kiểm tra log và workspace:** xác nhận job tiêu thụ tải được artifact, đường dẫn có mặt và lệnh build/package dùng đúng tệp.
7. **Xác minh sản phẩm cuối:** kiểm tra artifact cuối cùng, tên tệp, nội dung và commit nguồn trước khi phát hành.

Khi pipeline thất bại, hãy xác định lỗi thuộc bước tạo artifact, upload, download hay sử dụng artifact trong script. Bốn bước này có dấu hiệu khác nhau trong log, nên khoanh vùng đúng nơi giúp tiết kiệm thời gian điều tra.

## 9. Tự kiểm tra

**Tình huống 1:** Job package_app chạy theo stage và chỉ cần artifact của build_app. Bạn muốn job vẫn chờ toàn bộ stage trước nhưng chỉ tải một artifact. Nên dùng gì?

Đáp án: dùng dependencies: [build_app]. dependencies giới hạn artifact tải về và giữ nguyên thứ tự chạy theo stage.

**Tình huống 2:** package_release cần chờ cả build_api, build_web, test_api và test_web, nhưng chỉ cần tải tệp từ hai job build. Cách khai báo phù hợp?

Đáp án: dùng needs với bốn job; đặt artifacts: true cho build_api và build_web, artifacts: false cho test_api và test_web.

**Tình huống 3:** Một job có dependencies: [] có bắt đầu ngay khi pipeline được tạo không?

Đáp án: không. Cấu hình này chỉ tắt việc tải artifact từ các stage trước. Job vẫn tuân theo thứ tự stage.

**Tình huống 4:** Một job dùng needs và khai báo artifacts: false cho build_app. Job có còn phải đợi build_app hoàn tất không?

Đáp án: có. needs vẫn tạo quan hệ phụ thuộc; artifacts: false chỉ ngăn tải artifact.

**Tình huống 5:** Job package_release chỉ khai báo needs tới hai job build, còn job test không có trong danh sách. Có thể giả định package sẽ chờ test hoàn tất vì test nằm ở stage trước không?

Đáp án: không nên giả định như vậy. Job dùng needs có thể chạy theo đồ thị phụ thuộc khi các job được liệt kê hoàn tất. Nếu kiểm thử là điều kiện bắt buộc, hãy đưa các job test vào needs, kể cả khi đặt artifacts: false.

Khi phân biệt được quan hệ scheduling với quan hệ truyền artifact, bạn có thể thiết kế pipeline vừa chạy hiệu quả vừa bảo đảm job đóng gói nhận đúng sản phẩm và chỉ tiếp tục sau các bước kiểm thử bắt buộc. Đây là nền tảng để mở rộng đồ thị phụ thuộc sang các bước phát hành và triển khai trong GitLab CI/CD.
