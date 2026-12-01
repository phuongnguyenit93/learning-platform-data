# artifacts:paths và lựa chọn đúng tệp cần thu thập

Trong pipeline GitLab CI/CD, job build hoặc kiểm thử thường tạo ra nhiều tệp: gói cài đặt, file manifest, log, báo cáo và tệp tạm. Nếu job kết thúc mà không khai báo lưu đầu ra, những tệp này có thể không còn sẵn để tải xuống hoặc chuyển cho job ở stage sau. Trường **artifacts:paths** cho GitLab biết tệp và thư mục nào cần thu thập sau khi job chạy xong.

Chọn đúng đường dẫn artifact giúp pipeline lưu lại đầu ra cần thiết, giảm dung lượng truyền tải và tránh vô tình đưa file bí mật hoặc dữ liệu tạm vào gói tải xuống. Bài này hướng dẫn xác định thư mục làm việc, dùng glob, loại trừ file, kiểm tra kết quả và chọn thời gian lưu phù hợp.

## 1. Artifact là gì và paths làm nhiệm vụ gì?

Artifact là đầu ra của một job được GitLab lưu lại để người dùng tải xuống hoặc job khác sử dụng. Artifact thường gồm gói build, file manifest, báo cáo kiểm thử hoặc các log cần giữ lại.

**artifacts:paths** là danh sách đường dẫn tương đối từ thư mục làm việc của dự án mà Runner dùng cho job, thường tương ứng với biến **CI_PROJECT_DIR**. GitLab thu thập các tệp khớp với những đường dẫn này khi job hoàn tất và tải chúng lên làm artifact của job.

Ví dụ đơn giản:

~~~yaml
build_app:
  stage: build
  script:
    - mkdir -p dist
    - printf 'Build completed\n' > dist/build-info.txt
  artifacts:
    paths:
      - dist/
      - build-info.txt
    expire_in: 1 week
~~~

Job tạo thư mục **dist/** và file **build-info.txt**. GitLab lưu nội dung thư mục **dist/** cùng file ở thư mục gốc dự án. Người dùng có thể mở trang job để tải artifact trong thời hạn một tuần.

Đường dẫn trong **paths** được tính từ thư mục dự án. Nếu cấu trúc repository là:

~~~text
my-project/
├── .gitlab-ci.yml
├── build-info.txt
├── dist/
│   ├── app.tar.gz
│   └── manifest.json
└── src/
~~~

thì các đường dẫn hợp lệ trong ví dụ trên là **build-info.txt**, **dist/**, **dist/app.tar.gz** hoặc **dist/manifest.json**. Không dùng đường dẫn tùy ý trên máy Runner như **/tmp/output** hoặc **C:\temp\output** để khai báo artifact của project. Hãy sao chép đầu ra cần giữ vào một thư mục nằm trong working directory của dự án trước khi job kết thúc.

## 2. Chọn đúng thư mục và tệp đầu ra

Trước khi viết **artifacts:paths**, xác định rõ đầu ra nào có giá trị sau khi job kết thúc:

| Đầu ra | Có nên lưu? | Lý do |
|---|---|---|
| Gói build dùng cho triển khai hoặc phát hành | Có | Là đầu ra chính mà job sau hoặc người dùng cần. |
| Manifest chứa phiên bản, commit và checksum | Có khi cần truy vết | Giúp xác định gói được tạo từ nguồn nào. |
| Báo cáo kiểm thử hoặc coverage | Có nếu cần tải xuống hoặc kiểm tra | Giữ bằng chứng và dữ liệu phân tích của lần chạy. |
| Log cần điều tra sự cố | Có khi hữu ích | Hỗ trợ chẩn đoán sau khi job kết thúc. |
| Dependency cache hoặc thư mục package manager | Thường không | Cache được thiết kế riêng cho dependency; đóng gói chúng làm artifact thường gây dư thừa. |
| File tạm, token, khóa riêng, file cấu hình có mật khẩu | Không | Không phải đầu ra chia sẻ và có thể làm lộ bí mật. |

Một cách tổ chức dễ quản lý là đưa các đầu ra cần lưu vào một hoặc vài thư mục riêng, chẳng hạn **dist/**, **reports/** hoặc **test-results/**. Khi đó, cấu hình artifact có thể ngắn gọn và dễ rà soát.

~~~yaml
package_app:
  stage: build
  script:
    - npm ci
    - npm run build
    - mkdir -p reports
    - printf 'commit=%s\n' "$CI_COMMIT_SHORT_SHA" > reports/build-info.txt
    - find dist reports -type f -print
  artifacts:
    paths:
      - dist/
      - reports/build-info.txt
    expire_in: 14 days
~~~

Ví dụ này giả định lệnh build tạo thư mục **dist/**. Lệnh **find** in danh sách file trước khi job kết thúc để bạn đối chiếu đường dẫn thực tế với danh sách artifact. Nếu thư mục không tồn tại hoặc không có file như mong đợi, hãy sửa lệnh build hoặc đường dẫn trước khi kiểm tra phần upload.

Không nên chọn toàn bộ repository bằng một glob khớp mọi tệp ở mọi cấp nếu chỉ cần gói build. Cấu hình rộng dễ đưa vào artifact các file nguồn, dependency, log lớn hoặc dữ liệu không cần thiết.

## 3. Dùng đường dẫn cụ thể và glob pattern

**paths** chấp nhận đường dẫn tệp, thư mục và mẫu glob để chọn nhiều tệp. Các ký tự thường dùng:

| Mẫu | Ý nghĩa thường gặp | Ví dụ |
|---|---|---|
| Dấu sao đơn | Khớp nhiều ký tự trong một cấp đường dẫn | Chọn các file ZIP ngay trong thư mục dist/. |
| **?** | Khớp một ký tự | **reports/test-?.xml** chọn các tên như **test-1.xml**. |
| Hai dấu sao | Khớp qua nhiều cấp thư mục | Chọn các file XML ở những cấp thư mục con của reports/. |
| Đường dẫn thư mục | Thu thập nội dung trong thư mục | **dist/** lưu các đầu ra trong thư mục build. |

Ví dụ chỉ lưu gói phát hành và báo cáo XML:

~~~yaml
artifacts:
  paths:
    - "dist/*.zip"
    - "reports/**/*.xml"
    - "reports/summary.txt"
  expire_in: 30 days
~~~

Đặt mẫu glob trong dấu nháy giúp YAML giữ nguyên ký tự đặc biệt và làm rõ đây là một giá trị chuỗi. Khi dùng glob, kiểm tra tên file thực tế, chữ hoa/chữ thường và cấp thư mục. Mẫu chỉ có một dấu sao sau thư mục dist không chọn mọi file ZIP ở các thư mục con; nếu đầu ra nằm sâu hơn, dùng mẫu hai dấu sao hoặc chỉ định đường dẫn đầy đủ.

Một thư mục build có thể có nhiều loại tệp. Nếu chỉ muốn lưu gói phát hành, hãy chọn đúng phần mở rộng hoặc đường dẫn đầu ra thay vì thu thập toàn bộ thư mục. Nếu job tạo nhiều file có tên động, hãy dùng một mẫu glob hẹp đủ bao phủ các file đó và xác nhận kết quả bằng lệnh liệt kê.

## 4. Loại trừ tệp không cần thiết bằng exclude

Thuộc tính **artifacts:exclude** loại bỏ những đường dẫn khỏi tập tệp đã chọn bởi **paths**. Đây là cách giữ lại cả thư mục đầu ra nhưng bỏ các file không cần tải xuống, chẳng hạn source map, file tạm hoặc báo cáo dung lượng lớn.

~~~yaml
build_frontend:
  stage: build
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    exclude:
      - "dist/**/*.map"
      - "dist/tmp/**/*"
    expire_in: 1 week
~~~

Trong ví dụ, GitLab thu thập đầu ra trong **dist/**, sau đó bỏ các file **.map** và nội dung bên trong **dist/tmp/**. **exclude** không tự loại trừ đệ quy chỉ vì bạn ghi tên thư mục. Nếu cần bỏ toàn bộ nội dung trong một thư mục con, hãy viết mẫu bao phủ các file bên trong như cấu hình YAML ở trên.

**exclude** chỉ có tác dụng với các file đã được chọn trong phạm vi artifact của job. Nếu đường dẫn không được chọn bởi **paths** hoặc **untracked**, không cần thêm nó vào **exclude**. Hãy kiểm tra mẫu loại trừ cẩn thận: mẫu quá rộng có thể loại bỏ cả gói phát hành hoặc manifest cần giữ.

## 5. Phân biệt paths, exclude và untracked

Ba thuộc tính có mục đích khác nhau:

| Thuộc tính | Chức năng |
|---|---|
| **paths** | Chọn các file và thư mục cần lưu làm artifact. |
| **exclude** | Bỏ một số file đã nằm trong phạm vi được chọn bởi **paths** hoặc **untracked**. |
| **untracked: true** | Bổ sung các file Git chưa theo dõi vào artifact, ngoài các đường dẫn được khai báo trong **paths**. |

**untracked: true** có thể hữu ích khi job tạo nhiều file mới mà tên chưa cố định. Tuy nhiên, nó cũng có thể đưa vào artifact các file debug, file cấu hình cục bộ hoặc dữ liệu tạm không dự định chia sẻ. Thuộc tính này bỏ qua quy tắc trong **.gitignore**, vì vậy file bị Git ignore cũng có thể được đưa vào artifact. Nếu cần dùng **untracked**, hãy kết hợp **exclude** và rà soát nội dung gói sau khi chạy.

~~~yaml
collect_outputs:
  stage: test
  script:
    - mkdir -p reports
    - printf 'temporary result\n' > reports/result.txt
    - printf 'debug details\n' > debug.log
  artifacts:
    paths:
      - reports/
    untracked: true
    exclude:
      - "debug.log"
    expire_in: 2 days
~~~

Trong ví dụ, artifact gồm nội dung **reports/** và các file chưa được Git theo dõi, trừ **debug.log**. Trước khi bật **untracked**, hãy kiểm tra script có thể tạo file bí mật hoặc file ngoài dự kiến hay không. Với pipeline phát hành, khai báo **paths** cụ thể thường dễ kiểm soát hơn.

## 6. Dùng biến trong đường dẫn artifact

GitLab Runner hỗ trợ mở rộng CI/CD variables trong một số thuộc tính artifact như **name**, **paths** và **exclude**. Việc mở rộng này do Runner thực hiện trước khi glob được xử lý; đây không phải là shell chạy nội suy lệnh trong file YAML.

Ví dụ lưu đầu ra theo branch:

~~~yaml
artifacts:
  name: "package-$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA"
  paths:
    - "dist/$CI_COMMIT_REF_SLUG/"
  expire_in: 1 week
~~~

**CI_COMMIT_REF_SLUG** tạo thành phần tên phù hợp hơn cho đường dẫn hoặc tên file so với tên branch nguyên bản có thể chứa dấu gạch chéo. **CI_COMMIT_SHORT_SHA** giúp phân biệt artifact giữa các commit. Đảm bảo lệnh build thực sự ghi đầu ra vào đúng thư mục đã mở rộng.

Không đặt cú pháp shell như **$(date)** hoặc phép thay thế lệnh vào **paths** để mong Runner thực thi. Nếu cần tên thư mục động, hãy tạo thư mục trong **script**, dùng biến CI/CD phù hợp và ghi đầu ra vào đúng đường dẫn đã khai báo.

## 7. Khi nào artifact được tải lên?

Việc chọn file và điều kiện tải artifact lên là hai quyết định khác nhau. **paths** xác định **file nào** được chọn; **artifacts:when** xác định **trạng thái job nào** vẫn thực hiện upload.

| **artifacts:when** | Hành vi |
|---|---|
| **on_success** | Upload khi job thành công; đây là mặc định. |
| **on_failure** | Upload khi job thất bại. |
| **always** | Cố gắng upload bất kể job thành công hay thất bại, ngoại trừ một số trường hợp job bị timeout. |

Ví dụ lưu log kiểm thử kể cả khi test thất bại:

~~~yaml
test_app:
  stage: test
  script:
    - mkdir -p test-results
    - npm run test:ci
  artifacts:
    when: always
    paths:
      - test-results/junit.xml
    expire_in: 7 days
~~~

Đường dẫn vẫn phải tồn tại khi job kết thúc. Trong ví dụ, script **test:ci** trong package.json cần được cấu hình để chạy bộ kiểm thử với JUnit reporter và ghi file vào **test-results/junit.xml**. Nếu test thất bại trước khi tạo file XML, **when: always** không thể tạo ra file đó thay cho công cụ kiểm thử. Hãy kiểm tra cấu hình reporter và bảo đảm công cụ ghi kết quả kể cả khi có test thất bại.

Artifact từ job trước thường được tải về working directory của các job ở stage sau. Nếu chỉ muốn nhận artifact từ một số job, có thể dùng **dependencies** hoặc **needs:artifacts** theo cấu trúc pipeline. Điều này kiểm soát việc job sau tải đầu ra; nó không thay đổi danh sách **paths** mà job tạo artifact đã chọn.

## 8. Phân biệt artifacts:paths với artifacts:reports

**artifacts:paths** lưu file để người dùng tải xuống và job khác sử dụng. **artifacts:reports** khai báo định dạng báo cáo để GitLab đọc và hiển thị trong giao diện, ví dụ JUnit, coverage hoặc security report.

~~~yaml
test_app:
  stage: test
  script:
    - mkdir -p test-results
    - npm run test:ci
  artifacts:
    when: always
    paths:
      - test-results/
    reports:
      junit: test-results/junit.xml
    expire_in: 7 days
~~~

Ở đây **reports:junit** giúp GitLab phân tích kết quả kiểm thử và hiển thị thông tin test. Report được upload bất kể job thành công hay thất bại; **artifacts:when** không thay đổi quy tắc đó. **paths** đồng thời giữ file XML để người dùng tải xuống, nhưng đường dẫn thông thường vẫn tuân theo **artifacts:when**. Khai báo report không thay thế việc chọn file trong **paths** khi bạn muốn file đó xuất hiện như artifact tải xuống thông thường.

## 9. Thời hạn lưu và tên artifact

**expire_in** quy định thời gian artifact còn được lưu trước khi hết hạn. Ví dụ:

~~~yaml
artifacts:
  name: "release-$CI_COMMIT_REF_SLUG"
  paths:
    - dist/*.tar.gz
    - dist/manifest.json
  expire_in: 30 days
~~~

Chọn thời hạn theo mục đích:

- Báo cáo debug hoặc kết quả test tạm thời có thể chỉ cần lưu vài ngày.
- Artifact phục vụ review hoặc kiểm thử chấp nhận có thể cần lưu lâu hơn để nhóm tải lại.
- Gói phát hành cần lưu lâu dài nên được đưa vào package registry hoặc hệ thống lưu trữ phát hành phù hợp, thay vì dựa vào artifact tạm của job.

Nếu không khai báo **expire_in**, GitLab sử dụng thời hạn mặc định của instance. Theo mặc định, GitLab giữ artifact của pipeline mới nhất trên mỗi ref và pipeline thành công gần nhất nếu đó là hai pipeline khác nhau; thiết lập này có thể giữ cả artifact của pipeline mới nhất đang thất bại hoặc bị chặn bởi job manual. Các artifact được giữ theo quy tắc này không hết hạn theo **expire_in**. Nếu cần kiểm soát dung lượng, kiểm tra thiết lập **Keep artifacts from most recent successful jobs** ở project hoặc instance.

**name** đặt tên file archive artifact được tải xuống. Có thể đưa branch slug hoặc commit vào tên để người dùng nhận diện nguồn gốc. Tên archive không thay đổi đường dẫn bên trong artifact và cũng không đổi nội dung file được chọn.

## 10. Kiểm tra đúng file trước khi upload

Một cấu hình **paths** đúng cú pháp vẫn có thể không tạo artifact mong muốn nếu script ghi file vào nơi khác. Trước khi kết thúc job, hãy xác nhận:

1. Thư mục đầu ra tồn tại.
2. Tệp mong đợi được tạo với đúng tên và đường dẫn.
3. Tệp có nội dung, không phải file rỗng do bước build thất bại.
4. Mẫu glob khớp với file thực tế.
5. Các file bị **exclude** không phải đầu ra cần giữ.
6. Không có token, khóa riêng, file **.env** hoặc thông tin đăng nhập trong thư mục được thu thập.

Ví dụ kiểm tra trước khi upload:

~~~yaml
package_app:
  stage: build
  script:
    - mkdir -p dist
    - ./scripts/package.sh dist/app.tar.gz
    - test -s dist/app.tar.gz
    - find dist -type f -print
  artifacts:
    paths:
      - dist/app.tar.gz
      - dist/manifest.json
    expire_in: 14 days
~~~

Lệnh **test -s** làm job thất bại nếu gói không tồn tại hoặc có kích thước bằng 0. **find** giúp xem file nào đang có trong thư mục đầu ra. Khi pipeline chạy, mở trang job và kiểm tra phần Artifacts để xác nhận GitLab đã upload đúng archive.

## 11. Lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Job báo không tìm thấy file artifact | Đường dẫn trong **paths** không khớp với vị trí script tạo file. | Liệt kê file trước khi job kết thúc và sửa path tương đối từ project root. |
| Artifact chứa quá nhiều file | Dùng thư mục hoặc glob quá rộng. | Thu hẹp **paths**, chuyển đầu ra cần lưu vào thư mục riêng và dùng **exclude** cho file phụ. |
| Không loại được file trong thư mục con | **exclude** chỉ ghi tên thư mục mà không chỉ rõ nội dung cần loại. | Dùng mẫu glob bao phủ các tệp trong thư mục con, như ví dụ ở phần exclude. |
| Artifact không có file mới tạo | File bị Git ignore hoặc chưa được ghi vào working directory; cấu hình chỉ chọn **paths** khác. | Kiểm tra vị trí file, **.gitignore**, **untracked** và danh sách **paths**. |
| Artifact không được upload khi job thất bại | **artifacts:when** đang dùng mặc định **on_success**. | Dùng **when: always** hoặc **on_failure** khi cần giữ log thất bại. |
| Job sau không thấy artifact | Job sau không tải artifact từ job tạo ra nó hoặc artifact đã hết hạn. | Kiểm tra stage, **needs**, **dependencies** và thời hạn lưu. |
| Artifact có file bí mật | Chọn cả thư mục làm việc hoặc bật **untracked** quá rộng. | Dùng đường dẫn cụ thể, loại file nhạy cảm khỏi output và kiểm tra archive. |
| Tên artifact không đúng branch | Dùng biến branch không phù hợp với tên file hoặc đường dẫn. | Dùng **CI_COMMIT_REF_SLUG** và kiểm tra cách Runner mở rộng biến. |

Nếu GitLab báo không có file nào khớp đường dẫn artifact, hãy bắt đầu từ log tạo đầu ra và danh sách file trong working directory. Không nên sửa **paths** bằng cách mở rộng thành toàn bộ repository khi chưa biết file bị thiếu ở đâu.

## 12. Bài thực hành

Trong repository thử nghiệm, hãy tạo một job build và thực hiện:

1. Tạo thư mục **dist/** chứa một gói **.tar.gz**, manifest và file source map.
2. Khai báo **artifacts:paths** để chỉ giữ gói và manifest.
3. Thêm **exclude** để loại source map và thư mục tạm.
4. Thử thay đường dẫn cụ thể bằng glob, sau đó so sánh danh sách file trong archive.
5. Bật **untracked: true**, tạo một file debug chưa được Git theo dõi và quan sát file đó có được thu thập hay không; thêm **exclude** để loại nó.
6. Cố ý làm bước test thất bại, dùng **artifacts:when: always** để giữ báo cáo phục vụ điều tra.
7. Mở trang job, tải artifact và kiểm tra archive có đúng các file dự kiến, không chứa file tạm hoặc secrets.

## 13. Tự kiểm tra

- [ ] Tôi biết **artifacts:paths** dùng đường dẫn tương đối từ thư mục dự án.
- [ ] Tôi chọn được file và thư mục đầu ra phù hợp với mục đích của job.
- [ ] Tôi dùng dấu sao đơn, dấu hỏi và mẫu hai dấu sao đúng phạm vi.
- [ ] Tôi hiểu **exclude** loại file trong tập đã chọn và cần chỉ rõ nội dung thư mục con.
- [ ] Tôi phân biệt được **paths**, **exclude** và **untracked**.
- [ ] Tôi biết dùng biến CI/CD trong đường dẫn và tên artifact.
- [ ] Tôi phân biệt điều kiện upload **when** với việc chọn file bằng **paths**.
- [ ] Tôi phân biệt artifact tải xuống với report GitLab phân tích qua **artifacts:reports**.
- [ ] Tôi kiểm tra archive sau khi upload để tránh lưu file bí mật hoặc dữ liệu không cần thiết.

## Tài liệu tham khảo

- [GitLab Docs: Job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [GitLab Docs: artifacts:paths, exclude và untracked](https://docs.gitlab.com/ci/yaml/#artifactspaths)
- [GitLab Docs: Downloading artifacts from earlier stages](https://docs.gitlab.com/ci/jobs/job_artifacts/#fetching-artifacts)
