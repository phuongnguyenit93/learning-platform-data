# Thêm một hệ sinh thái như npm hoặc PyPI vào cùng hệ thống

Bài thực hành này mở rộng một máy chủ Sonatype Nexus Repository đang phục vụ artifact của dự án bằng cách bổ sung hệ sinh thái Python Package Index (PyPI). Sau bài lab, cùng một instance Nexus sẽ lưu package Python nội bộ, proxy package công khai từ PyPI và cung cấp một URL group để các máy phát triển hoặc pipeline cài dependency. Cách tổ chức này giúp nhóm vận hành nhiều hệ sinh thái trên cùng nền tảng quản lý artifact, đồng thời giữ riêng endpoint phát hành và endpoint tiêu thụ.

Ví dụ dùng Nexus Repository 3 và tên repository minh họa. Tên menu, khả năng của edition và một số trường cấu hình có thể thay đổi theo phiên bản đang triển khai; hãy đối chiếu các lựa chọn thực tế trong giao diện trước khi áp dụng cho môi trường dùng chung.

## 1. Mục tiêu và điều kiện chuẩn bị

Ta sẽ tạo ba repository PyPI:

| Repository | Kiểu | Vai trò |
|---|---|---|
| `pypi-hosted` | hosted | Lưu package riêng của tổ chức và nhận lệnh publish |
| `pypi-proxy` | proxy | Lấy package từ upstream `https://pypi.org/` và cache trong Nexus |
| `pypi-group` | group | Cung cấp một endpoint để pip tìm package trong hosted và proxy |

Luồng sử dụng sau khi hoàn thành:

- Developer và pipeline cài package từ `pypi-group`.
- Package nội bộ được publish vào `pypi-hosted`.
- Package công khai được lấy từ `pypi-proxy` thông qua group.
- Nexus lưu cache của package đã proxy theo chính sách cache hiện hành.

Trước khi bắt đầu, cần có quyền quản trị để tạo repository và role, một tài khoản phát hành có quyền upload vào hosted repository, Python cùng pip trên máy kiểm thử, và kết nối mạng từ máy Nexus tới `pypi.org`. Nếu instance dùng chứng chỉ TLS nội bộ, máy chạy pip và Twine phải tin cậy CA tương ứng. Thực hiện trên môi trường lab hoặc repository thử nghiệm trước khi thay đổi cấu hình dùng chung.

## 2. Tạo PyPI hosted repository

Trong giao diện Nexus, mở phần quản lý repository, thường nằm tại **Administration → Repository → Repositories**, rồi chọn tạo repository loại **pypi (hosted)**.

Đặt tên repository là `pypi-hosted`. Chọn blob store theo chính sách lưu trữ của tổ chức. Với package Python đã phát hành, nên giữ tính bất biến của phiên bản: nếu giao diện có trường deployment policy, chọn chính sách ngăn redeploy để một phiên bản đã phát hành không bị thay thế âm thầm. Khi cần sửa package, tăng version rồi publish bản mới.

Lưu cấu hình và kiểm tra repository xuất hiện ở trạng thái online. Ghi lại URL hosted do Nexus hiển thị; với tên ví dụ trong bài, endpoint thường có dạng:

```text
https://nexus.example.com/repository/pypi-hosted/
```

Thay `nexus.example.com` bằng hostname thực tế. Không publish vào endpoint group hoặc proxy: hosted repository là đích nhận package mới.

## 3. Tạo PyPI proxy repository

Tạo repository loại **pypi (proxy)** và đặt tên `pypi-proxy`. Cấu hình remote storage trỏ đến upstream chính thức:

```text
https://pypi.org/
```

Chọn blob store và chính sách cache phù hợp với dung lượng lưu trữ, tần suất cập nhật dependency và yêu cầu vận hành. Có thể giữ cấu hình cache mặc định trong buổi lab, sau đó điều chỉnh dựa trên quan sát thực tế. Lưu repository và xác nhận trạng thái online.

Endpoint của proxy trong Nexus thường có dạng:

```text
https://nexus.example.com/repository/pypi-proxy/
```

Máy Nexus cần truy cập được upstream qua DNS, proxy mạng và firewall hiện hành. Nếu repository không lấy được package, kiểm tra kết nối từ chính máy Nexus tới `pypi.org`, log của repository và trạng thái remote trước khi điều chỉnh cấu hình pip trên máy khách.

## 4. Tạo PyPI group repository

Tạo repository loại **pypi (group)** với tên `pypi-group`. Thêm hai thành viên theo thứ tự:

1. `pypi-hosted`
2. `pypi-proxy`

Đặt hosted trước proxy để package nội bộ được ưu tiên khi có tên trùng với package công khai. Thứ tự thành viên có thể ảnh hưởng kết quả phân giải khi nhiều repository cùng cung cấp một tên package, vì vậy cần giữ thứ tự nhất quán với chính sách của tổ chức.

Lưu group và kiểm tra trạng thái online. Endpoint group thường có dạng:

```text
https://nexus.example.com/repository/pypi-group/
```

Đối với pip, chỉ mục Simple API nằm dưới đường dẫn `simple/`:

```text
https://nexus.example.com/repository/pypi-group/simple/
```

Đây là URL dành cho cài đặt và tra cứu package. Endpoint upload vẫn là `pypi-hosted`.

## 5. Cấp quyền theo đúng nhiệm vụ

Tạo hoặc rà soát role dành cho người tiêu thụ và người phát hành. Nguyên tắc là tách quyền đọc trên group khỏi quyền upload vào hosted:

| Nhóm tài khoản | Quyền cần có | Quyền không nên có nếu không thuộc nhiệm vụ |
|---|---|---|
| Developer/consumer | Duyệt và đọc `pypi-group` | Upload, sửa hoặc xóa package |
| CI phát hành package | Quyền cần thiết để đọc group và thêm package vào `pypi-hosted` | Quản trị repository, quản lý user/role |
| Repository administrator | Quyền quản trị theo phạm vi vận hành | Quyền rộng ngoài phạm vi được giao |

Trong phần Security, tạo privilege gắn với đúng format PyPI và repository tương ứng, sau đó đưa chúng vào role. Chọn privilege từ danh sách của chính instance để tránh nhầm tên format hoặc repository. Gán role cho user hoặc service account riêng. Không dùng tài khoản quản trị chung cho pipeline.

Kiểm tra quyền hiệu lực của user, bao gồm role lồng nhau và quyền anonymous. Vì quyền được cộng dồn, một role consumer không thể làm mất quyền upload mà user đã nhận từ role khác. Nếu group được công khai đọc, xác nhận anonymous chỉ có thể đọc đúng phạm vi dự kiến. Nếu group yêu cầu xác thực, chuẩn bị credential helper hoặc cơ chế lưu secret an toàn cho pip.

## 6. Kiểm tra truy cập group bằng pip

Trên máy phát triển hoặc máy lab, chạy:

```bash
python -m pip --version
python -m pip install --index-url https://nexus.example.com/repository/pypi-group/simple/ packaging
```

Lệnh cài package `packaging` thông qua group. Thay hostname bằng địa chỉ Nexus thực tế. Nếu môi trường cần xác thực, cấu hình thông tin đăng nhập bằng credential helper hoặc cơ chế quản lý secret của hệ điều hành/pipeline. Không nhúng mật khẩu hay token trực tiếp vào URL, file cấu hình được commit hoặc lịch sử lệnh.

Để kiểm tra riêng đường proxy, có thể tải một package công khai vào thư mục thử nghiệm:

```bash
python -m pip download --no-deps \
  --index-url https://nexus.example.com/repository/pypi-group/simple/ \
  packaging --dest ./proxy-check
```

Sau lần tải đầu tiên, mở danh sách component hoặc trạng thái cache của `pypi-proxy` trong Nexus để xác nhận request đã đi qua group và nội dung upstream được proxy. Nếu package đã có sẵn trong hosted, hãy chọn một package công khai khác chưa được lưu cache để quan sát rõ hơn.

Dùng một `--index-url` trỏ đến group làm nguồn package thống nhất. Tránh cấu hình thêm PyPI công khai bằng `--extra-index-url` cho cùng môi trường package nội bộ, vì pip có thể chọn package trùng tên từ nguồn khác và tạo rủi ro dependency confusion.

## 7. Tạo package nội bộ và publish vào hosted

Tạo một thư mục dự án thử nghiệm với cấu trúc:

```text
nexus-pypi-lab/
├── pyproject.toml
└── src/
    └── nexus_lab_demo/
        └── __init__.py
```

Nội dung `pyproject.toml`:

```toml
[build-system]
requires = ["setuptools>=61"]
build-backend = "setuptools.build_meta"

[project]
name = "nexus-lab-demo-internal"
version = "0.1.0"
description = "Package Python noi bo dung trong bai lab Nexus"
requires-python = ">=3.9"

[tool.setuptools.packages.find]
where = ["src"]
```

Nội dung `src/nexus_lab_demo/__init__.py`:

```python
def hello():
    return "Hello from Nexus PyPI"
```

Trong môi trường lab, chọn tên package có tiền tố riêng của tổ chức hoặc dự án để giảm nguy cơ trùng với package công khai. Ví dụ `nexus-lab-demo-internal` chỉ là tên minh họa; hãy thay bằng quy ước đặt tên nội bộ của nhóm.

Cài công cụ build và upload, sau đó tạo distribution:

```bash
python -m pip install --upgrade build twine
python -m build
python -m twine check dist/*
```

Lệnh build tạo các file wheel và source distribution trong thư mục `dist/`. Lệnh `twine check` kiểm tra metadata cơ bản trước khi upload.

Cấu hình `TWINE_USERNAME` và `TWINE_PASSWORD` từ secret store hoặc biến môi trường được bảo vệ của môi trường lab. Dùng tài khoản phát hành chỉ có quyền cần thiết trên `pypi-hosted`, rồi chạy:

```bash
python -m twine upload \
  --repository-url https://nexus.example.com/repository/pypi-hosted/ \
  dist/*
```

Twine đọc thông tin xác thực từ các biến môi trường `TWINE_USERNAME` và `TWINE_PASSWORD` nếu chúng đã được thiết lập. Không đưa giá trị bí mật vào file `pyproject.toml`, repository mã nguồn hoặc log pipeline. Nếu upload bị từ chối, xác minh user đang dùng và quyền thêm package trên hosted repository; không cấp quyền quản trị toàn hệ thống để khắc phục lỗi upload.

## 8. Cài lại package nội bộ qua group

Sau khi publish thành công, cài package từ endpoint group:

```bash
python -m pip install \
  --index-url https://nexus.example.com/repository/pypi-group/simple/ \
  nexus-lab-demo-internal==0.1.0
```

Kiểm tra package đã cài:

```bash
python -c "from nexus_lab_demo import hello; print(hello())"
```

Kết quả mong đợi:

```text
Hello from Nexus PyPI
```

Phép thử này xác nhận package đã được publish vào hosted và có thể được phân phối qua group. Nó cũng xác nhận máy khách sử dụng một URL group để truy cập cả package nội bộ và package công khai.

## 9. Tích hợp vào pipeline CI/CD

Trong pipeline, dùng các bước build, kiểm tra và publish tương tự môi trường phát triển:

```bash
python -m pip install --upgrade build twine
python -m build
python -m twine check dist/*
python -m twine upload --non-interactive \
  --repository-url "$NEXUS_PYPI_HOSTED_URL" \
  dist/*
```

Đặt `NEXUS_PYPI_HOSTED_URL` thành URL hosted repository và cung cấp `TWINE_USERNAME`, `TWINE_PASSWORD` bằng secret variables được bảo vệ/mask của hệ thống CI. Chỉ job phát hành từ nhánh hoặc tag được phép mới nhận secret upload. Job kiểm thử và cài dependency nên dùng URL group với tài khoản chỉ đọc.

Có thể đặt pip index trong cấu hình riêng của job hoặc truyền `--index-url` trực tiếp vào lệnh. Tránh sửa cấu hình toàn cục trên runner dùng chung nếu các dự án khác có thể bị ảnh hưởng. Pipeline cần ghi lại version package, kết quả kiểm tra và repository đích để có thể truy vết lần phát hành.

## 10. Kiểm thử phân quyền và nghiệm thu

Chạy các phép thử bằng những tài khoản riêng:

| Tài khoản | Thao tác | Kết quả mong đợi |
|---|---|---|
| Consumer | Cài package công khai qua `pypi-group` | Thành công |
| Consumer | Cài package nội bộ đã publish qua `pypi-group` | Thành công |
| Consumer | Upload package vào `pypi-hosted` | Bị từ chối |
| Publisher | Upload version mới vào `pypi-hosted` | Thành công |
| Publisher | Thay đổi cấu hình repository hoặc quản lý user/role | Bị từ chối |
| Anonymous | Truy cập group khi chính sách yêu cầu xác thực | Bị từ chối |
| Anonymous | Truy cập group công khai theo chính sách cho phép | Chỉ đọc được nội dung dự kiến |

Khi kiểm tra upload, dùng version mới trong mỗi lần thử nếu hosted repository đã bật chính sách không cho redeploy. Không bật redeploy chỉ để làm cho một lần upload lặp lại thành công. Nếu cần kiểm tra trường hợp version đã tồn tại, ghi nhận đây là kết quả mong đợi của chính sách bất biến.

Bài lab đạt yêu cầu khi:

- Ba repository `pypi-hosted`, `pypi-proxy` và `pypi-group` ở trạng thái online.
- Group có cả hosted và proxy, với thứ tự thành viên theo chính sách đã chọn.
- pip tải được package công khai qua group.
- Twine upload được package nội bộ vào hosted bằng tài khoản publisher.
- pip cài được package nội bộ qua group.
- Consumer không thể upload; publisher không thể thay đổi cấu hình quản trị nếu không được cấp quyền đó.
- Secret phát hành không xuất hiện trong mã nguồn, file cấu hình được commit hoặc log pipeline.

## 11. Xử lý lỗi thường gặp

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xử lý |
|---|---|---|
| pip trả về 404 hoặc không tìm thấy package | Sai hostname, tên repository hoặc thiếu hậu tố `/simple/` | Kiểm tra URL group và endpoint Simple API |
| pip không lấy được package công khai | Proxy offline, Nexus không truy cập được PyPI hoặc cache/upstream lỗi | Kiểm tra remote storage, DNS, proxy mạng, firewall và log Nexus |
| pip cài được package công khai nhưng không thấy package nội bộ | Hosted chưa nằm trong group, sai thứ tự hoặc package chưa upload thành công | Kiểm tra member list của group và component trong hosted |
| Twine trả về 401/403 | Credential sai, user không có quyền upload hoặc đang dùng nhầm endpoint | Xác minh user, role và URL hosted |
| Upload báo version đã tồn tại | Hosted đang ngăn redeploy | Tăng version package và upload lại |
| Máy khách báo lỗi TLS | CA của Nexus chưa được tin cậy hoặc chứng chỉ không khớp hostname | Cài CA đúng vào trust store và dùng hostname có trong chứng chỉ |
| Upload thành công nhưng pip không cài được | Đang cài từ sai group, metadata hoặc cấu trúc distribution không hợp lệ | Kiểm tra `twine check`, file trong hosted và URL Simple API |

Khi thay đổi role hoặc repository, đăng nhập lại bằng tài khoản kiểm thử và chạy lại cả ca thành công lẫn ca bị từ chối. Đối chiếu log Nexus với thời điểm và user thực hiện request để xác định chính xác quyền hoặc endpoint gây lỗi.

## 12. Mở rộng cùng mô hình cho npm

Nếu nhóm muốn bổ sung npm thay cho PyPI hoặc sau khi hoàn thành bài lab này, giữ nguyên mô hình ba repository và thay format cùng endpoint:

| Thành phần | PyPI trong bài lab | npm |
|---|---|---|
| Hosted | `pypi-hosted` | `npm-hosted` |
| Proxy | `pypi-proxy`, upstream `https://pypi.org/` | `npm-proxy`, upstream `https://registry.npmjs.org` |
| Group | `pypi-group` | `npm-group` |
| Cài dependency | pip dùng `/repository/pypi-group/simple/` | npm dùng `/repository/npm-group/` |
| Publish | Twine tới `/repository/pypi-hosted/` | npm publish tới `/repository/npm-hosted/` |

Với npm, cấu hình registry của client trỏ tới group để cài dependency và dùng hosted làm đích publish. Cấu hình xác thực theo cơ chế npm được bật trên instance, chẳng hạn npm Bearer Token Realm nếu triển khai sử dụng token. Kiểm tra riêng quyền đọc group và quyền publish hosted bằng tài khoản độc lập, tương tự các ca kiểm thử PyPI ở trên.

Khi bổ sung thêm ecosystem, tiếp tục giữ một endpoint group rõ ràng cho việc tiêu thụ, một hoặc nhiều hosted repository cho phát hành, và role riêng cho từng nhiệm vụ. Cách này giúp Nexus phục vụ Maven, PyPI, npm và Docker trong cùng hệ thống mà vẫn kiểm soát được nguồn dependency, quyền phát hành và khả năng truy vết artifact.

