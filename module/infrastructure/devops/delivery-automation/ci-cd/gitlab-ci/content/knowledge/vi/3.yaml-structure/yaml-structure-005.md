# Chuỗi nhiều dòng với dấu | và >

Trong GitLab CI/CD, file **.gitlab-ci.yml** dùng YAML để mô tả pipeline, job và các lệnh mà GitLab Runner cần thực thi. Một lệnh shell có thể khá dài, hoặc một job cần chạy nhiều lệnh theo thứ tự. YAML cung cấp hai kiểu chuỗi khối thường dùng cho trường hợp này: **literal block** với dấu **|** và **folded block** với dấu **>**.

Hai dấu này quyết định cách YAML xử lý ký tự xuống dòng bên trong chuỗi. Chúng không phải toán tử của shell khi được đặt ở vị trí khai báo scalar trong YAML. Hiểu đúng sự khác nhau giúp bạn viết cấu hình dễ đọc mà vẫn giữ nguyên ý nghĩa của các lệnh.

## 1. Chuỗi khối trong YAML

Một scalar là giá trị đơn như chuỗi, số hoặc boolean. YAML cho phép viết chuỗi trên nhiều dòng bằng block scalar. Sau dấu **|** hoặc **>**, nội dung bắt đầu ở dòng kế tiếp và phải thụt lề sâu hơn dòng khai báo:

~~~yaml
job_name:
  script:
    - |
      echo "Dong thu nhat"
      echo "Dong thu hai"
~~~

Trong ví dụ, dấu **-** mở đầu một phần tử của danh sách lệnh **script**; dấu **|** nói rằng phần tử đó là một chuỗi khối. YAML bỏ phần thụt lề chung ở đầu mỗi dòng nội dung, sau đó giữ hoặc gộp các dấu xuống dòng tùy kiểu scalar.

Các dòng nội dung phải thụt lề nhất quán. Dùng dấu cách, không dùng tab để thụt lề YAML. Nếu một dòng bị thụt lề ít hơn mức cần thiết, YAML có thể báo lỗi hoặc diễn giải phần nội dung không như mong đợi. Khi nội dung nằm trong một phần tử danh sách như **- |**, hãy giữ các dòng lệnh sâu hơn dòng chứa dấu **-**.

## 2. Dấu | giữ nguyên xuống dòng

Dấu **|** được gọi là kiểu literal. YAML giữ các dấu xuống dòng giữa các dòng nội dung, vì vậy mỗi dòng lệnh vẫn nằm trên một dòng riêng trong chuỗi kết quả.

~~~yaml
check_context:
  stage: test
  script:
    - |
      set -e
      echo "Bat dau kiem tra"
      printf 'Project: %s\n' "$CI_PROJECT_PATH"
      printf 'Commit: %s\n' "$CI_COMMIT_SHORT_SHA"
      test -n "$CI_COMMIT_SHA"
~~~

Phần tử **script** trên chứa một chuỗi có nhiều dòng lệnh. Khi GitLab Runner thực thi job, shell nhận khối lệnh với các dòng được giữ nguyên. Các lệnh **echo**, **printf** và **test** vì thế được phân tách bằng dấu xuống dòng như khi bạn viết một script shell thông thường.

**set -e** yêu cầu shell dừng khi một lệnh thông thường trả mã thoát khác 0. Điều này hữu ích trong khối nhiều lệnh: nếu phép kiểm tra cuối cùng hoặc một lệnh ở giữa thất bại, job không tiếp tục chạy các lệnh sau như thể mọi việc đều thành công. Với các cấu trúc điều kiện hoặc pipeline shell phức tạp, hãy kiểm tra cách shell xử lý lỗi và chủ động kiểm tra mã thoát khi cần.

Chọn **|** khi bạn cần nhiều lệnh độc lập, cấu trúc **if**, vòng lặp, heredoc hoặc một đoạn script cần giữ xuống dòng để shell phân tích đúng.

## 3. Dấu > gộp các dòng thành khoảng trắng

Dấu **>** được gọi là kiểu folded. Thay vì giữ mọi dấu xuống dòng, YAML thường chuyển dấu xuống dòng giữa các dòng nội dung liên tiếp thành một dấu cách. Cách này phù hợp khi bạn muốn trình bày một chuỗi dài trên nhiều dòng trong file YAML nhưng muốn kết quả cuối cùng là một dòng.

~~~yaml
show_pipeline:
  stage: test
  script:
    - >
      printf 'project=%s commit=%s pipeline=%s\n'
      "$CI_PROJECT_PATH"
      "$CI_COMMIT_SHORT_SHA"
      "$CI_PIPELINE_ID"
~~~

Shell nhận một lệnh **printf** với các đối số được ngăn cách bằng khoảng trắng. Việc xuống dòng trong file YAML chỉ giúp dễ đọc; nó không tạo ra ranh giới giữa các lệnh shell.

Điểm này rất quan trọng. Nếu viết:

~~~yaml
script:
  - >
    echo "Lenh thu nhat"
    echo "Lenh thu hai"
~~~

YAML gộp hai dòng thành một chuỗi gần tương đương với:

~~~sh
echo "Lenh thu nhat" echo "Lenh thu hai"
~~~

Shell chạy một lệnh **echo** với nhiều đối số, chứ không chạy hai lệnh echo riêng biệt. Nếu mục tiêu là chạy nhiều lệnh, hãy dùng **|** hoặc khai báo mỗi lệnh thành một phần tử riêng trong danh sách **script**.

Dấu **>** phù hợp nhất để ngắt dòng khi trình bày một lệnh dài, chẳng hạn lệnh có nhiều tùy chọn hoặc nhiều đối số. Không dùng nó để ngắt dòng giữa các lệnh cần thực thi độc lập.

## 4. So sánh | và >

| Đặc điểm | Literal **|** | Folded **>** |
|---|---|---|
| Dấu xuống dòng giữa các dòng nội dung | Được giữ lại | Thường được đổi thành dấu cách |
| Mục đích thường gặp | Nhiều lệnh shell hoặc nội dung cần giữ định dạng | Một lệnh dài được trình bày trên nhiều dòng |
| Ví dụ phù hợp | **set -e**, rồi chạy **mkdir**, **cp**, **test** | Một lệnh **printf**, **curl** hoặc lệnh build có nhiều đối số |
| Rủi ro khi dùng sai | Một chuỗi có nhiều lệnh có thể cần xử lý lỗi rõ ràng | Các dòng lệnh riêng có thể bị ghép thành một lệnh |

Với cả hai kiểu, dòng trống có ý nghĩa riêng. Trong folded block, một dòng trống tạo ranh giới đoạn và giữ lại dấu xuống dòng thay vì chỉ gộp thành khoảng trắng. Các dòng thụt lề sâu hơn mức chung cũng có thể giữ cách xuống dòng riêng. Vì vậy, nếu cấu hình có nhiều dòng trống hoặc thụt lề đặc biệt, hãy xác thực YAML và xem lại chuỗi thực tế mà job sẽ nhận.

## 5. Điều khiển dấu xuống dòng ở cuối chuỗi

Ngoài kiểu literal hoặc folded, YAML còn có *chomping indicator* để quy định cách xử lý dấu xuống dòng ở cuối block. Có ba lựa chọn thường gặp:

| Cú pháp | Cách xử lý cuối chuỗi |
|---|---|
| **|** hoặc **>** | Mặc định giữ đúng một dấu xuống dòng cuối (clip); các dòng trống dư ở cuối bị loại bỏ. |
| **|-** hoặc **>-** | Loại bỏ tất cả dấu xuống dòng ở cuối (strip). |
| **|+** hoặc **>+** | Giữ lại các dấu xuống dòng và dòng trống ở cuối (keep). |

Ví dụ dưới đây minh họa các chỉ báo trong một giá trị biến YAML:

~~~yaml
variables:
  MESSAGE_DEFAULT: |
    Build completed
    Ready for review
  MESSAGE_NO_FINAL_NEWLINE: |-
    Build completed
    Ready for review
  MESSAGE_KEEP_TRAILING_LINES: |+
    Build completed
    Ready for review

~~~

Khác biệt nằm ở phần cuối giá trị. Với **|**, giá trị kết thúc bằng một dấu xuống dòng. Với **|-**, dấu xuống dòng cuối bị bỏ. Với **|+**, các dòng trống được viết thêm ở cuối block cũng được giữ lại. Các biến nhiều dòng có thể hữu ích khi một job cần truyền nội dung văn bản sang công cụ khác; hãy chọn kiểu kết thúc phù hợp với định dạng mà công cụ đó yêu cầu.

Chỉ báo này cũng dùng được với folded block. Chẳng hạn **>-** vừa gộp các dòng nội dung theo quy tắc folded, vừa loại bỏ dấu xuống dòng cuối. Chomping indicator không thay đổi quy tắc gộp dòng ở giữa chuỗi.

## 6. Ví dụ thực tế: tạo file thông tin build

Một trường hợp thường gặp là tạo file báo cáo hoặc metadata sau khi build. Dùng **|** để viết lệnh shell nhiều dòng và heredoc để giữ định dạng nội dung file:

~~~yaml
write_build_info:
  stage: package
  script:
    - |
      set -e
      cat > build-info.txt <<EOF
      Project: $CI_PROJECT_PATH
      Commit: $CI_COMMIT_SHORT_SHA
      Pipeline: $CI_PIPELINE_ID
      EOF
      cat build-info.txt
  artifacts:
    paths:
      - build-info.txt
    expire_in: 1 week
~~~

YAML loại bỏ phần thụt lề chung trước khi chuyển nội dung cho shell. Vì vậy, dòng kết thúc heredoc **EOF** được đưa về đúng vị trí để shell nhận diện. Với cách viết **<<EOF**, shell thay các biến môi trường trong nội dung bằng giá trị hiện tại của job. Nếu muốn nội dung heredoc giữ nguyên ký tự **$** và không mở rộng biến, dùng dấu phân cách được đặt trong dấu nháy đơn, ví dụ **<<'EOF'**.

Sau khi job thành công, GitLab lưu file **build-info.txt** thành artifact theo cấu hình **artifacts.paths**. Bạn có thể mở trang chi tiết job để tải file và kiểm tra commit hoặc pipeline đã tạo ra nó. Đường dẫn artifact được tính tương đối từ thư mục làm việc của dự án trong job.

## 7. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách khắc phục |
|---|---|---|
| GitLab báo YAML không hợp lệ | Nội dung block không thụt lề đúng hoặc có tab trong phần thụt lề. | Dùng dấu cách và căn các dòng nội dung sâu hơn dòng khai báo **|** hoặc **>**. |
| Hai lệnh shell bị ghép lại | Dùng **>** trong khi muốn mỗi dòng là một lệnh riêng. | Đổi sang **|** hoặc tách từng lệnh thành phần tử riêng của **script**. |
| Một lệnh dài bị tách thành nhiều lệnh | Dùng **|** trong khi chỉ muốn ngắt dòng trình bày cho một lệnh. | Dùng **>** và kiểm tra khoảng trắng giữa các đối số sau khi gộp. |
| Job báo thành công dù một lệnh trong block thất bại | Mã thoát cuối cùng của khối không phản ánh lỗi ở lệnh trước đó. | Dùng **set -e**, nối lệnh bằng **&&** hoặc kiểm tra mã thoát tường minh. |
| File sinh ra có dòng trống cuối không mong muốn | Chưa chọn chomping indicator phù hợp. | Chọn **|-** để bỏ dấu xuống dòng cuối hoặc **|+** để giữ các dòng trống cuối theo yêu cầu. |
| Heredoc không kết thúc | Dòng phân cách heredoc bị thụt lề trong chuỗi shell hoặc tên phân cách không khớp. | Kiểm tra nội dung sau khi YAML bỏ thụt lề chung; đặt dòng kết thúc đúng tên và đúng vị trí. |

Một lưu ý khác: dấu **#** bên trong block scalar là một phần nội dung chuỗi, không phải chú thích YAML. Khi chuỗi được chuyển cho shell, shell có thể diễn giải **#** là chú thích theo quy tắc của shell. Tương tự, YAML không tự mở rộng biến môi trường trong chuỗi block; việc thay **$CI_PROJECT_PATH** hoặc biến khác diễn ra khi shell chạy lệnh.

## 8. Thực hành

Tạo một job thử nghiệm trong **.gitlab-ci.yml** và thực hiện các yêu cầu:

1. Dùng **|** để in tên project, mã commit và mã pipeline trên ba dòng riêng.
2. Dùng **>** để viết một lệnh **printf** dài trên nhiều dòng YAML, nhưng tạo ra một dòng kết quả.
3. Dùng **|** với heredoc để ghi các thông tin build vào file, sau đó khai báo file đó trong **artifacts.paths**.
4. Thử đổi **|** thành **>** trong ví dụ có hai lệnh echo và quan sát log để thấy hai dòng được gộp như thế nào.
5. Dùng **|-** và **|+** trong hai giá trị chuỗi, rồi kiểm tra số dấu xuống dòng cuối mà công cụ nhận được.

Trước khi push, hãy chạy CI Lint hoặc trình xác thực cấu hình GitLab để phát hiện lỗi cú pháp. Sau khi push, mở pipeline, đọc log của job và tải artifact để kiểm tra nội dung thực tế. Kết quả chạy trên Runner là cách xác nhận cấu hình vừa hợp lệ về YAML vừa phù hợp với cách shell thực thi các lệnh.

## 9. Tự kiểm tra

- [ ] Tôi giải thích được **|** giữ dấu xuống dòng giữa các dòng nội dung.
- [ ] Tôi giải thích được **>** gộp các dòng nội dung liên tiếp thành khoảng trắng.
- [ ] Tôi biết chọn **|** cho nhiều lệnh shell và **>** cho một lệnh dài.
- [ ] Tôi hiểu **|-**, **|** và **|+** xử lý dấu xuống dòng cuối khác nhau.
- [ ] Tôi biết vì sao cần thụt lề nhất quán và tránh tab trong YAML.
- [ ] Tôi đã chạy thử job và kiểm tra log hoặc artifact trên GitLab.
