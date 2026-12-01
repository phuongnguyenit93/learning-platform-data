# Tạo .gitlab-ci.yml tại repository

Một pipeline GitLab CI/CD bắt đầu từ cấu hình được lưu cùng mã nguồn của dự án. Khi repository có file **.gitlab-ci.yml** ở thư mục gốc và file đó được đẩy lên GitLab, GitLab có thể đọc cấu hình để tạo pipeline, giao các job cho GitLab Runner và hiển thị kết quả theo từng bước.

Trong bài này, bạn sẽ tạo file cấu hình đầu tiên, khai báo các stage và job, chạy một phép kiểm tra mẫu, rồi lưu đầu ra của bước đóng gói thành artifact. Sau khi hoàn thành, bạn có thể đọc cấu trúc pipeline và biết nơi kiểm tra kết quả khi push commit.

## 1. Xác định vị trí và vai trò của file

Tạo file có tên chính xác **.gitlab-ci.yml** tại thư mục gốc của repository:

~~~
my-project/
├── .gitlab-ci.yml
├── README.md
├── src/
└── tests/
~~~

Đây là file YAML mà GitLab dùng làm điểm vào mặc định để tìm cấu hình CI/CD. File cần được commit và push lên repository GitLab thì GitLab mới nhận được phiên bản cấu hình tương ứng với commit. Vì tên file bắt đầu bằng dấu chấm, một số trình quản lý file có thể ẩn file này; hãy bật chế độ hiển thị file ẩn nếu bạn không nhìn thấy nó.

Ở bài đầu tiên, đặt toàn bộ cấu hình trong một file tại thư mục gốc để dễ quan sát. GitLab cũng hỗ trợ tách cấu hình thành nhiều file và nạp chúng bằng cơ chế include, nhưng cách tổ chức đó phù hợp hơn khi pipeline đã có nhiều nhóm công việc.

## 2. Hiểu cấu trúc tối thiểu của pipeline

Một cấu hình GitLab CI/CD gồm các thành phần chính sau:

| Thành phần | Vai trò |
|---|---|
| stages | Khai báo thứ tự các giai đoạn của pipeline, chẳng hạn kiểm tra, kiểm thử và đóng gói. |
| Job | Đơn vị công việc GitLab có thể giao cho Runner thực thi. Tên job do người viết cấu hình đặt. |
| stage | Gắn một job vào giai đoạn đã khai báo trong stages. |
| script | Danh sách lệnh shell mà Runner chạy khi thực hiện job. Đây là phần bắt buộc của một job thông thường. |
| image | Chỉ định môi trường container dùng để chạy job khi Runner có executor hỗ trợ image. |
| artifacts | Khai báo file hoặc thư mục đầu ra cần lưu lại sau khi job hoàn tất. |

Ví dụ tối giản nhất có một stage và một job:

~~~yaml
stages:
  - test

run_check:
  stage: test
  script:
    - echo "Pipeline da bat dau"
    - echo "Thuc hien kiem tra"
~~~

Trong ví dụ này, run_check là tên job. Job thuộc stage test và chạy hai lệnh trong script. Các phần tử YAML được thụt lề bằng dấu cách; không dùng tab để thụt lề. Tên job và tên stage phải nhất quán giữa phần khai báo và phần sử dụng.

GitLab tổ chức pipeline theo stage. Các job trong cùng một stage có thể chạy song song nếu có đủ Runner phù hợp. Stage tiếp theo bắt đầu sau khi các job bắt buộc của stage trước hoàn tất thành công. Nếu một job thất bại, pipeline thường dừng ở stage đó và không chạy các stage tiếp theo.

## 3. Tạo file pipeline đầu tiên

Mở repository trên máy, tạo file **.gitlab-ci.yml** ở thư mục gốc và thêm nội dung sau:

~~~yaml
default:
  image: alpine:3.22

stages:
  - validate
  - test
  - package

variables:
  APP_NAME: "demo-app"

validate_config:
  stage: validate
  script:
    - test -f .gitlab-ci.yml
    - echo "Da tim thay file cau hinh pipeline"

sample_test:
  stage: test
  script:
    - |
      result=$((2 + 3))
      test "$result" -eq 5
      echo "Kiem tra mau thanh cong"

package_demo:
  stage: package
  script:
    - mkdir -p dist
    - printf 'app=%s\ncommit=%s\npipeline=%s\n' "$APP_NAME" "$CI_COMMIT_SHORT_SHA" "$CI_PIPELINE_ID" > dist/build-info.txt
    - cat dist/build-info.txt
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
~~~

Đây là pipeline minh họa để bạn kiểm tra cách GitLab nối các bước với nhau. Phép tính trong job sample_test chỉ là một kiểm tra shell nhỏ; khi áp dụng vào dự án thật, hãy thay nó bằng lệnh kiểm thử của ngôn ngữ hoặc framework mà dự án đang dùng.

### Đọc cấu hình từ trên xuống

- **default.image** chọn image Alpine làm môi trường mặc định cho các job chưa khai báo image riêng. Runner cần dùng executor hỗ trợ container image, chẳng hạn Docker hoặc Kubernetes. Nếu Runner của dự án không hỗ trợ image, hãy chọn image phù hợp với môi trường Runner hoặc cấu hình executor tương ứng.
- **stages** định nghĩa thứ tự ba giai đoạn: validate, test và package.
- **variables** khai báo biến APP_NAME dùng chung cho các job. GitLab còn cung cấp các predefined variables như CI_COMMIT_SHORT_SHA và CI_PIPELINE_ID, lần lượt biểu diễn mã commit rút gọn và mã pipeline hiện tại.
- **validate_config** kiểm tra file cấu hình có mặt trong working directory của job. Lệnh test trả mã thoát khác 0 nếu điều kiện không đúng; GitLab sẽ đánh dấu job thất bại khi lệnh trong script thất bại.
- **sample_test** thực hiện phép tính nhỏ rồi so sánh kết quả. Khối | trong YAML cho phép viết nhiều dòng lệnh trong cùng một phần tử script.
- **package_demo** tạo thư mục dist/ và ghi thông tin commit, pipeline vào file build-info.txt.
- **artifacts** yêu cầu GitLab lưu thư mục dist/ sau khi job hoàn tất. Bạn có thể tải artifact từ trang chi tiết job trong thời gian lưu đã khai báo bằng expire_in.

Các lệnh trong script chạy trong môi trường của Runner. Pipeline chỉ hoạt động khi project có Runner trực tuyến, được phép nhận job của project và có khả năng chạy môi trường mà cấu hình yêu cầu. Nếu Runner sử dụng executor không hỗ trợ container image, job có thể không chạy được với khai báo default.image ở trên.

## 4. Kiểm tra cấu hình trước khi push

Trước khi commit, hãy kiểm tra các điểm sau:

1. Tên file là .gitlab-ci.yml, viết đúng dấu chấm và phần mở rộng.
2. File nằm ở thư mục gốc của repository.
3. YAML dùng thụt lề bằng dấu cách và các cấp lồng nhau được căn đúng.
4. Mỗi job có script; giá trị stage của job phải xuất hiện trong danh sách stages.
5. Image được chọn tương thích với executor của Runner.

Bạn có thể dùng CI Lint hoặc trình soạn thảo pipeline trong giao diện GitLab để xác thực cú pháp và cấu trúc cấu hình trước khi chạy. Việc YAML hợp lệ chỉ xác nhận cấu hình có thể được phân tích; nó không bảo đảm mọi lệnh trong job sẽ chạy thành công trên Runner.

## 5. Commit, push và theo dõi pipeline

Thêm file cấu hình vào Git, commit và push lên nhánh của repository:

~~~bash
git add .gitlab-ci.yml
git commit -m "ci: add first GitLab pipeline"
git push
~~~

Với cấu hình mẫu chưa giới hạn sự kiện chạy bằng workflow hoặc rules, một lần push commit thường tạo pipeline cho nhánh được cập nhật. GitLab đọc cấu hình gắn với commit, tạo các job rồi đưa job vào hàng đợi để Runner nhận và thực thi.

Mở mục **CI/CD > Pipelines** trong project để xem pipeline mới. Chọn pipeline để xem từng stage, chọn một job để đọc log lệnh. Khi pipeline chạy thành công, mở job package_demo và tải artifact nếu cần kiểm tra file dist/build-info.txt.

Hãy đọc trạng thái theo ngữ cảnh:

- **Passed**: các job bắt buộc trong pipeline đã hoàn thành thành công.
- **Failed**: có job trả về lỗi. Mở log của job đầu tiên thất bại để tìm lệnh gây lỗi.
- **Pending**: job đang chờ Runner. Kiểm tra Runner có đang hoạt động, có được gán cho project và có nhận được job với các yêu cầu của cấu hình hay không.
- **Skipped**: job không được chạy theo điều kiện hoặc luồng pipeline hiện tại. Với ví dụ cơ bản ở trên, hãy kiểm tra lại cấu hình đã push có đúng commit đang xem hay không.

## 6. Xử lý một số lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không thấy pipeline sau khi push | File chưa được commit, sai tên hoặc sai vị trí; sự kiện chạy bị giới hạn bởi cấu hình khác. | Kiểm tra file trong commit và xem lịch sử pipeline của đúng nhánh. |
| GitLab báo cấu hình không hợp lệ | YAML sai cú pháp, thụt lề không đúng hoặc tham chiếu stage không tồn tại. | Chạy CI Lint và đối chiếu tên stage trong từng job. |
| Job ở trạng thái Pending | Không có Runner phù hợp hoặc Runner đang bận/không hoạt động. | Kiểm tra trạng thái Runner, quyền nhận job và executor. |
| Job thất bại ngay khi chạy | Image không tải được, lệnh không tồn tại hoặc lệnh trả mã thoát khác 0. | Đọc log từ đầu đến dòng lỗi; kiểm tra image và môi trường thực thi. |
| Không tìm thấy artifact | Đường dẫn artifact không tồn tại trong working directory khi job kết thúc hoặc artifact đã hết hạn. | Kiểm tra log tạo file, đường dẫn tương đối trong paths và expire_in. |

Khi sửa lỗi, thay đổi file, commit và push lại. Mỗi commit mới cho phép bạn đối chiếu phiên bản cấu hình với pipeline tương ứng, nhờ đó dễ xác định thay đổi nào đã khắc phục hoặc gây ra lỗi.

## 7. Bài thực hành

Từ pipeline mẫu, hãy thực hiện các nhiệm vụ sau:

1. Đổi APP_NAME thành tên ứng dụng của bạn và quan sát giá trị mới trong artifact.
2. Thay phép tính minh họa bằng lệnh kiểm thử thực tế của dự án. Cố ý tạo một kiểm thử thất bại để quan sát trạng thái job và log, sau đó sửa lại.
3. Thêm một lệnh kiểm tra định dạng mã nguồn vào stage validate nếu dự án có công cụ lint.
4. Mở artifact của job đóng gói và xác nhận file được tạo từ đúng commit.

Sau khi thực hành, bạn nên giải thích được vì sao stages xác định thứ tự, script chứa lệnh thực thi, Runner là thành phần chạy job và artifacts giúp giữ lại đầu ra để kiểm tra hoặc chuyển cho bước sau.

## 8. Tự kiểm tra

- [ ] Tôi đã tạo .gitlab-ci.yml ở thư mục gốc và commit file vào repository.
- [ ] Tôi phân biệt được stage và job.
- [ ] Tôi biết mỗi job chạy các lệnh trong script trên GitLab Runner.
- [ ] Tôi hiểu image phải tương thích với executor của Runner.
- [ ] Tôi đã push commit và tìm được pipeline trong giao diện GitLab.
- [ ] Tôi biết mở log job và tải artifact của job đóng gói.

Một pipeline đầu tiên tốt nên ngắn, dễ đọc và có kết quả kiểm tra được. Khi dự án phát triển, bạn có thể bổ sung lệnh build và test thực tế, điều kiện chạy job, cache, quản lý secrets và các bước triển khai theo nhu cầu của quy trình giao phần mềm.
