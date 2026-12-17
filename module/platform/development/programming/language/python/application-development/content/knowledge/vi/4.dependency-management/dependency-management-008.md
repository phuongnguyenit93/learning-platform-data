# Kho package công khai, kho riêng và xác thực khi tải phụ thuộc

> **Trọng tâm bài học:** thiết kế đường tải package Python từ kho công khai hoặc kho riêng, đồng thời tách nguồn cài đặt, danh tính tải và artifact được duyệt. **Nguyên tắc cốt lõi:** cài thành công chỉ được chấp nhận khi đúng nguồn tin cậy, đúng quyền đọc và đúng artifact; không khắc phục lỗi bằng cách mở nguồn dự phòng hoặc bỏ xác minh TLS.

## Mục tiêu học tập

- Phân biệt kho công khai, kho nội bộ, proxy/cache và thư mục artifact theo vai trò phân phối.
- Thiết kế cấu hình nguồn mà không nhầm `--extra-index-url` với cơ chế dự phòng có thứ tự.
- Tách endpoint không chứa bí mật khỏi credential chỉ đọc trong một job CI/CD.
- Chẩn đoán lỗi quyền truy cập, lỗi TLS và lỗi không tương thích package theo từng lớp.
- Kiểm chứng bản cài từ bộ wheel và manifest đã duyệt mà không đưa token vào ứng dụng.

Một ứng dụng Python có thể cần thư viện công khai để phục vụ API, trình điều khiển cơ sở dữ liệu và một thư viện nghiệp vụ chỉ dùng trong tổ chức. Khai báo đúng tên cùng phiên bản chưa đủ: máy phát triển, máy kiểm thử và máy dựng bản phát hành còn phải biết **lấy package ở đâu, dùng danh tính nào và tin cậy tệp nào**.

Bài học thuộc phần Quản lý phụ thuộc của quá trình xây dựng và phát hành ứng dụng Python. Các nguyên tắc áp dụng cho công cụ dòng lệnh, dịch vụ WSGI/ASGI và tiến trình xử lý tác vụ nền. Mục tiêu không phải mở quyền tải cho bằng được, mà là tạo một đường tải phụ thuộc có thể giải thích, kiểm soát và lặp lại.

> Quy ước: các lệnh dùng shell kiểu Unix và một môi trường ảo Python. `packages.example` là tên miền minh họa, không phải dịch vụ thật. Package nội bộ `acme-order-core==1.4.2` cùng các quyền được nêu dưới đây là dữ kiện giả định cho bài học. Thay chúng bằng thông tin của kho được tổ chức cho phép trước khi thực hành. Không dán token thật vào ví dụ hoặc hệ thống quản lý mã nguồn.

## 1. Ba câu hỏi khác nhau: cần gì, tải ở đâu, ai được tải?

Xét dịch vụ tiếp nhận đơn hàng có hai phụ thuộc trực tiếp:

```text
requests>=2.32,<3
acme-order-core==1.4.2
```

Danh sách này trả lời **cần package nào**, chưa trả lời hai câu hỏi còn lại:

| Lớp thông tin | Ví dụ | Nơi quản lý phù hợp |
| --- | --- | --- |
| Nhu cầu của ứng dụng | Tên, khoảng phiên bản, extras, điều kiện nền tảng | Metadata dự án và tệp khai báo phụ thuộc |
| Chính sách nguồn | Endpoint kho đã duyệt, quy tắc nguồn cho tên nội bộ | Cấu hình trình cài đặt và cấu hình máy chủ kho |
| Danh tính tải | Tài khoản dịch vụ có quyền đọc, token ngắn hạn | Kho bí mật, cơ chế danh tính của CI, keyring phù hợp |
| Artifact được chấp nhận | Tệp wheel cụ thể, phiên bản, SHA-256 | Tệp khóa hoặc manifest được duyệt |

Một token đúng không giúp cài được package chưa phát hành. Một phiên bản đúng cũng không bảo đảm đó là artifact do nhóm mong muốn phát hành. Ngược lại, tải được wheel không có nghĩa tài khoản đã được cấp quyền xuất bản.

Điểm nên nhớ khi thiết kế: **thư viện khai báo điều nó cần; môi trường triển khai quyết định nguồn tin cậy và cách cấp quyền đọc**. Không nhúng mật khẩu của doanh nghiệp vào metadata của một thư viện dùng chung.

## 2. Kho công khai, kho riêng và proxy khác nhau thế nào?

### 2.1. Kho công khai

PyPI là một kho phân phối phần mềm Python công khai. Cài package từ PyPI thường không yêu cầu tài khoản tải. Tuy vậy, khả năng truy cập công khai không phải chứng nhận rằng package phù hợp với chính sách bảo mật, giấy phép hay chất lượng của dự án. Nhóm phát triển vẫn phải duyệt phụ thuộc và thay đổi phiên bản. [Giới thiệu PyPI](https://pypi.org/)

### 2.2. Kho riêng

Kho riêng lưu artifact chỉ dành cho một tổ chức, dự án hoặc nhóm. Nó có thể do tổ chức tự vận hành hoặc nằm trong một dịch vụ quản lý artifact. Khi đánh giá một kho, cần hỏi cụ thể:

- Có endpoint tương thích trình cài đặt Python hay chỉ có trang web tải tệp?
- Ai được đọc, ai được xuất bản, ai được xóa hoặc thay đổi chính sách?
- Artifact của một phiên bản có được giữ bất biến không?
- Có ghi nhận lượt truy cập và cơ chế thu hồi token không?
- Khi tài khoản bị vô hiệu hóa, máy dựng có còn dùng được bản sao đã cache không?

Kho riêng không mặc nhiên là kho an toàn. Nếu mọi job đều dùng một token quản trị, hoặc người xuất bản có thể thay tệp của phiên bản cũ không để lại dấu vết, rủi ro vẫn còn lớn.

### 2.3. Proxy, cache và kho tổng hợp

Một proxy lấy package từ nguồn phía trên rồi cung cấp lại cho các máy nội bộ. Cache giữ bản sao để giảm tải và giảm phụ thuộc tức thời vào mạng ngoài. Kho tổng hợp có thể trình bày package nội bộ và package công khai qua một endpoint chung.

Ví dụ kiến trúc đề xuất cho một tổ chức có thư viện nội bộ:

```mermaid
flowchart TD
    C["Máy phát triển hoặc CI"] -->|"HTTPS và danh tính chỉ đọc"| R["Kho tổng hợp của tổ chức"]
    R --> N{"Tên thuộc nhóm nội bộ?"}
    N -->|"Có"| I["Chỉ tra kho nội bộ"]
    N -->|"Không"| P["Proxy công khai theo chính sách"]
    P --> U["Upstream công khai được duyệt"]
    I --> V{"Có artifact phù hợp?"}
    V -->|"Có"| A["Trả artifact cho trình cài đặt"]
    V -->|"Không"| X["Báo lỗi, không fallback công khai"]
    U --> A
```

Đây là một **lựa chọn kiến trúc**, không phải bảo đảm tự động của mọi sản phẩm. Quản trị viên phải cấu hình để tên nội bộ không bị tìm tiếp ở nguồn công khai, kể cả khi kho nội bộ đang thiếu phiên bản. Một cache thuần túy không tự thực hiện việc đó.

| Nhu cầu | Mô hình có thể chọn | Điều cần xác nhận |
| --- | --- | --- |
| Dự án chỉ dùng phụ thuộc công khai đã duyệt | PyPI hoặc proxy của tổ chức | Chính sách mạng và phê duyệt phụ thuộc |
| Có thư viện nghiệp vụ kín | Kho riêng có kiểm soát truy cập | Quyền đọc và ranh giới tên nội bộ |
| Muốn một điểm tải cho máy phát triển và CI | Kho tổng hợp | Quy tắc định tuyến và chặn fallback |
| Triển khai ở vùng không được ra mạng | Bộ wheel đã chuẩn bị, chuyển giao có kiểm soát | Đủ phụ thuộc cho đúng Python, hệ điều hành và kiến trúc |

## 3. Endpoint cài đặt không phải trang dự án hoặc endpoint xuất bản

Trình cài đặt cần giao diện chỉ mục tương thích, thường có đường dẫn kết thúc bằng `/simple/`. Không lấy URL của trang đăng nhập, trang xem package hoặc đường dẫn upload để thay cho endpoint cài đặt. Giao diện web có thể đăng nhập bằng SSO, trong khi trình cài đặt cần token hoặc một cơ chế khác.

Với một requirement như `acme-order-core==1.4.2`, có thể hình dung luồng xử lý như sau:

```text
Requirement
   -> tìm các bản phân phối ứng viên từ nguồn đã cấu hình
   -> đọc metadata, xét phiên bản Python và tính tương thích
   -> giải quyết các ràng buộc phụ thuộc
   -> lấy artifact đã chọn
   -> cài wheel, hoặc dựng wheel nếu đầu vào là mã nguồn
```

Trên thực tế, tải metadata và dựng metadata có thể xen kẽ quá trình giải quyết phụ thuộc. Đừng hiểu sơ đồ là một giao thức bắt buộc luôn chỉ có một lượt tải.

Một chỉ mục có thể dẫn tới artifact nằm ở máy chủ lưu trữ khác. Vì vậy, truy cập được trang chỉ mục chưa chứng minh máy dựng đã truy cập được tệp wheel. Tổ chức cần cấp mạng đúng cho cả đường truy xuất metadata lẫn artifact; không phát tán token của kho sang mọi hostname xuất hiện trong một đường dẫn chuyển hướng.

Cũng cần phân biệt **tên bản phân phối** dùng khi cài và **tên module** dùng khi `import`. Chính sách nguồn phải làm việc trên tên bản phân phối. Trong chuẩn hóa tên, chuỗi dấu `-`, `_`, `.` được quy về dấu `-` và tên được so sánh theo dạng chữ thường. Chẳng hạn, `Acme_Order.Core` và `acme-order-core` không tạo ra hai tên độc lập để tránh va chạm. [Quy tắc chuẩn hóa tên của PyPA](https://packaging.python.org/en/latest/specifications/name-normalization/)

## 4. Cấu hình nguồn với pip và hiểu đúng phạm vi

Các ví dụ sau giả định không có nguồn bổ sung ẩn trong cấu hình, biến môi trường hoặc tệp requirements. Khi làm trên máy thật, kiểm tra giả định này trước.

### 4.1. Chọn một chỉ mục chính

Trong môi trường ảo đã kích hoạt, chọn rõ nguồn cho một lần cài:

```bash
python -m pip install \
  --index-url https://pypi.org/simple/ \
  'requests>=2.32,<3'
```

Với kho nội bộ hoặc kho tổng hợp đã được cấp quyền:

```bash
python -m pip install \
  --index-url https://packages.example/repository/python/simple/ \
  acme-order-core==1.4.2
```

`--index-url` thay chỉ mục chính của lần chạy, **không xóa** một `extra-index-url` được cấp từ nơi khác. Ngoài ra, requirement dạng URL trực tiếp không trở thành tải từ chỉ mục chỉ vì có `--index-url`. Cần đọc cả đầu vào cài đặt, không chỉ nhìn một cờ lệnh.

### 4.2. Lưu cấu hình không chứa bí mật

Khi môi trường ảo đang hoạt động, có thể đặt nguồn ở phạm vi môi trường đó:

```bash
python -m pip config --site set \
  global.index-url \
  https://packages.example/repository/python/simple/
```

Tên mục `global.index-url` nói đến mục `[global]` trong tệp cấu hình; nó **không có nghĩa** lệnh vừa sửa cấu hình hệ thống cho mọi người dùng. `--site` chọn phạm vi môi trường hiện tại. Không chạy ví dụ này ngoài môi trường dự định sử dụng. [Lệnh `pip config`](https://pip.pypa.io/en/stable/cli/pip_config/)

Cấu hình tương đương về mặt nội dung:

```ini
[global]
index-url = https://packages.example/repository/python/simple/
```

CI cũng có thể nhận một biến môi trường không chứa bí mật:

```bash
export PIP_INDEX_URL='https://packages.example/repository/python/simple/'
python -m pip install --no-input -r requirements.txt
```

Cơ chế xác thực sẽ được cung cấp riêng. Đừng đưa chuỗi `username:password@` vào cấu hình được commit.

### 4.3. Kiểm tra cấu hình đang có hiệu lực

Với tùy chọn pip thông thường, cờ dòng lệnh ưu tiên hơn biến môi trường, biến môi trường ưu tiên hơn tệp cấu hình. Trong tệp cấu hình còn có phạm vi hệ thống, người dùng và môi trường; `PIP_CONFIG_FILE` có quy tắc tải riêng. Mục theo lệnh, ví dụ `[install]`, có thể ảnh hưởng kết quả khác với chỉ nhìn `[global]`. [Quy tắc cấu hình pip](https://pip.pypa.io/en/stable/topics/configuration/)

Các lệnh hỗ trợ kiểm tra:

```bash
python -m pip --version
python -m pip config debug
python -m pip config list
```

Đầu ra có thể chứa giá trị nhạy cảm do cấu hình cũ để lại. Chỉ xem ở nơi được phép, che bí mật trước khi chia sẻ và không đưa nguyên đầu ra vào log công khai. Trước khi sửa một lỗi nguồn, xác định cấu hình gây ra lỗi thuộc file hay biến môi trường nào, thay vì thêm một lớp cấu hình đối nghịch nữa.

## 5. Vì sao thêm kho riêng bằng extra-index-url có thể nguy hiểm?

Một cách cấu hình dễ gây hiểu nhầm là dùng PyPI làm nguồn chính rồi thêm kho nội bộ làm nguồn bổ sung. Người dùng tưởng rằng pip sẽ tìm nguồn chính trước, không có mới tìm nguồn bổ sung, hoặc tưởng kho riêng luôn thắng cho package nội bộ.

**Không nên dựa vào hai giả định đó.** pip xem các địa điểm được cấu hình để tìm ứng viên và chọn bản phù hợp theo quy tắc của nó; đây không phải cơ chế ưu tiên nguồn theo thứ tự khai báo. Tài liệu pip cảnh báo dùng `--extra-index-url` cho package riêng có rủi ro dependency confusion. [Cách pip tìm package và cảnh báo về nguồn bổ sung](https://pip.pypa.io/en/stable/cli/pip_install/)

### 5.1. Một tình huống giả định

Dịch vụ yêu cầu `acme-order-core>=1.4,<2`. Kho riêng có bản `1.4.2`. Một chỉ mục công khai cũng có package mang cùng tên chuẩn hóa với một bản khác thỏa ràng buộc. Nếu cả hai nguồn đều được đưa vào tập tìm kiếm, **tên package không mang theo lời hứa rằng nó phải đến từ kho riêng**.

Tình huống này không đòi hỏi token kho riêng bị lộ. Vấn đề là ranh giới tin cậy giữa các nguồn đã bị trộn. Đổi vị trí hai URL không tạo ra ranh giới đó.

### 5.2. Các biện pháp và giới hạn

| Biện pháp | Tác dụng | Giới hạn cần hiểu |
| --- | --- | --- |
| Một endpoint có chính sách nguồn ở máy chủ | Chặn việc lấy tên nội bộ từ upstream công khai | Chỉ hiệu quả nếu chính sách thật sự được cấu hình và kiểm thử |
| Ghim phiên bản | Giới hạn lựa chọn phiên bản | Tên và phiên bản giống nhau vẫn chưa chứng minh cùng artifact |
| Kiểm tra hash từ danh sách đã duyệt | Giới hạn byte của artifact được chấp nhận | Không đánh giá mã có an toàn hay không |
| Tên package có tiền tố tổ chức | Dễ quản trị và nhận diện | Tiền tố không phải namespace bảo mật do pip tự cưỡng chế |
| Chỉ cung cấp bộ artifact đã duyệt cho lần cài | Thu hẹp nguồn ứng viên | Phải chuẩn bị đủ phụ thuộc và quản lý quá trình cập nhật |

Nếu dùng công cụ khác có chức năng gắn package vào một nguồn cụ thể, phải xác nhận quy tắc của chính công cụ đó, kể cả phụ thuộc gián tiếp. Đừng suy rằng pip có cùng ngữ nghĩa chỉ vì tên tùy chọn gần giống.

Với kho chỉ chứa package nội bộ, một lần cài có thể thất bại vì thiếu phụ thuộc công khai. Thất bại này không nên được sửa máy móc bằng cách thêm PyPI trở lại. Cần chọn mô hình phân phối đã được duyệt: proxy/tổng hợp có chính sách, hoặc bộ wheel được chuẩn bị trước.

## 6. Xác thực: tách cơ chế kỹ thuật khỏi cách giữ bí mật

Trước khi cấu hình, lấy thông tin chính thức từ đơn vị quản lý kho:

1. URL đọc package và hostname được phép dùng credential.
2. Cơ chế xác thực dành cho trình cài đặt, không chỉ dành cho trình duyệt.
3. Quyền tối thiểu cần có và phạm vi repository/project.
4. Thời hạn token, cách cấp lại và cách thu hồi.
5. Cách sử dụng không tương tác trong CI.

Tên gọi “token” chưa đủ để suy ra cách đặt nó vào yêu cầu. Có dịch vụ dùng token như mật khẩu của HTTP Basic, có dịch vụ yêu cầu tên người dùng cố định, có dịch vụ dùng bộ trợ giúp danh tính. Không mặc định token là Bearer token hoặc mọi kho đều dùng tên người dùng `__token__`.

### 6.1. Các cơ chế pip có thể dùng

pip hỗ trợ credential trong URL, đọc `.netrc` trong trường hợp phù hợp và tích hợp keyring. URL có ký tự đặc biệt trong tên người dùng/mật khẩu cần percent-encode đúng thành phần; đây không phải mã hóa để giữ bí mật. Với keyring, lựa chọn provider và chế độ không tương tác ảnh hưởng việc tra cứu, nên phải kiểm tra trên đúng môi trường sử dụng. [Hướng dẫn xác thực của pip](https://pip.pypa.io/en/stable/topics/authentication/)

Bảng sau là hướng dẫn lựa chọn trong bài học, không thay cho hướng dẫn của nhà cung cấp:

| Cách cung cấp | Điểm phù hợp | Lưu ý vận hành |
| --- | --- | --- |
| Keyring hoặc bộ trợ giúp chính thức | Máy phát triển có nền tảng lưu bí mật tương ứng | Đảm bảo pip tìm được provider; không trông chờ hộp thoại trong CI |
| Tệp `.netrc` được cấp lúc chạy | Job ngắn hạn khi kho dùng HTTP Basic | Đây là văn bản thuần; giới hạn quyền đọc và vòng đời |
| URL chứa credential | Chỉ khi cơ chế kho/công cụ yêu cầu và đã đánh giá rủi ro | Dễ lọt vào lịch sử lệnh, log, cấu hình và báo cáo lỗi |
| Danh tính workload đổi lấy token ngắn hạn | CI và hạ tầng có tích hợp chính thức | Cần giới hạn job nào được đổi token, không mở cho mã chưa tin cậy |

Keyring không đồng nghĩa mọi backend đều là kho bí mật an toàn. Kiểm tra backend thực tế được dùng. Tương tự, biến môi trường là một kênh đưa bí mật vào tiến trình, không phải nơi lưu trữ bí mật lâu dài.

### 6.2. Ví dụ `.netrc` không chứa credential thật

Giả sử kho của bài học chấp nhận HTTP Basic, tài khoản `ci-reader` có quyền đọc. Nội dung tệp được cấp cho job có dạng:

```text
machine packages.example
  login ci-reader
  password TOKEN_FROM_SECRET_STORE
```

`TOKEN_FROM_SECRET_STORE` ở đây là ký hiệu để người học hiểu vị trí dữ liệu, không phải cú pháp tự truy xuất secret. Cơ chế CI phải tạo hoặc mount tệp chứa giá trị thật. `machine` là hostname, không phải URL `/simple/`.

Trên hệ thống Unix, tệp thật cần được bảo vệ, chẳng hạn:

```bash
chmod 600 "$HOME/.netrc"
```

Không ghi đè tệp `.netrc` cá nhân đang dùng cho dịch vụ khác khi thử ví dụ. Trong CI, dùng home directory riêng cho job hoặc cách cấp tệp do nền tảng hỗ trợ. Nếu chỉ muốn phân phối tài liệu cấu hình mẫu, lưu mẫu không chứa bí mật và đặt tên rõ để không bị nhầm là tệp dùng thật.

### 6.3. Quyền đọc khác quyền xuất bản

Máy dựng ứng dụng chỉ cần tải package thì nên nhận quyền đọc. Job xuất bản thư viện là một luồng khác, có quyền khác và có thể dùng endpoint khác. Không dùng credential xuất bản rộng quyền chỉ để khắc phục lỗi `403` khi cài.

Một cấu trúc quyền hợp lý cho tình huống bài học:

```text
Developer         -> đọc package cần dùng
CI kiểm thử       -> đọc, nếu job được phép tiếp cận mã nội bộ
CI dựng phát hành -> đọc các artifact đã duyệt
Job xuất bản      -> ghi đúng repository/project được giao
Quản trị kho      -> quản lý quyền và chính sách, không cấp cho job cài thông thường
```

## 7. Xác thực người dùng không thay thế xác minh máy chủ

Có hai việc riêng:

- Credential chứng minh khách hàng được phép đọc kho.
- TLS giúp khách hàng xác minh máy chủ và bảo vệ đường truyền.

Một token đúng vẫn có thể bị gửi nhầm nơi nếu URL sai hoặc cấu hình tin cậy bị nới lỏng. pip mặc định kiểm tra chứng chỉ HTTPS. Khi tổ chức dùng CA nội bộ, cấp chuỗi CA được phê duyệt thay vì bỏ qua xác minh. Có thể chỉ định bundle CA cho pip bằng `--cert` hoặc `PIP_CERT`. [Chứng chỉ HTTPS trong pip](https://pip.pypa.io/en/stable/topics/https-certificates/)

Ví dụ cấu hình theo lần chạy, với giả định bundle đã được bộ phận quản trị cấp đúng:

```bash
PIP_CERT=/etc/company/certs/python-repositories-ca.pem \
python -m pip install \
  --index-url https://packages.example/repository/python/simple/ \
  acme-order-core==1.4.2
```

Bundle phải chứa các CA cần thiết cho các điểm HTTPS mà job thực sự kết nối. Một đường dẫn tồn tại chưa chứng minh nội dung chứng chỉ phù hợp.

Không xem `--trusted-host`, chuyển sang HTTP hoặc tắt kiểm tra TLS là cách sửa thông thường cho lỗi chứng chỉ. Hãy xác minh tên miền, thời gian hệ thống, chuỗi chứng chỉ và chính sách proxy trước. Cũng không tự tải CA từ một đường dẫn không xác thực chỉ vì thông báo lỗi gợi ý như vậy.

## 8. Đưa xác thực vào CI/CD mà không đưa bí mật vào bản phát hành

Trong tình huống ứng dụng tiếp nhận đơn hàng, một luồng dựng có thể được tổ chức như sau:

```mermaid
flowchart TD
    J["Job được tin cậy bắt đầu"] --> R["Nhận quyền đọc theo danh tính job"]
    R --> S["Cấp credential tạm, không in ra log"]
    S --> D["Tải theo nguồn và manifest đã duyệt"]
    D --> Q{"Tải đủ và hash khớp?"}
    Q -->|"Có"| B["Cài, kiểm thử và dựng ứng dụng"]
    Q -->|"Không"| F["Dừng phát hành và làm sạch secret"]
    B --> C["Loại secret khỏi môi trường kết quả"]
    C --> O["Lưu kết quả và thông tin artifact không chứa bí mật"]
```

Các quyết định cần thực hiện ở cấu hình CI:

- Chỉ cấp secret cho nhánh và job được phép. Không đưa token đọc mã nội bộ vào job chạy mã từ pull request chưa tin cậy.
- Tách secret khỏi repository. Cơ chế che log là lớp phụ, không phải lý do để in secret.
- Tắt shell tracing quanh thao tác nhạy cảm; tránh các lệnh in toàn bộ môi trường, URL hoặc tệp cấu hình.
- Giữ thời hạn và phạm vi credential nhỏ; thu hồi hoặc để hết hạn sau job theo thiết kế của kho.
- Không đưa `.netrc`, keyring, cấu hình có token, hoặc secret mount vào artifact cuối.
- Phân quyền cache: một wheel nội bộ vẫn là mã riêng, kể cả khi không còn token trong tệp.

### 8.1. Cài không tương tác

Sau khi CI đã cấp cấu hình nguồn và phương thức xác thực:

```bash
python -m pip install --no-input -r requirements.txt
python -m pip check
```

`--no-input` giúp job không chờ câu trả lời từ người dùng. Nó không tự cấp credential. Nếu dùng keyring, phải kiểm tra cách provider của môi trường xử lý chế độ này. `pip check` kiểm tra sự tương thích khai báo của các package đã cài, không kiểm tra nguồn tin cậy, quyền truy cập hay chất lượng mã.

### 8.2. Khi dựng container

Không dùng `COPY` để đưa tệp chứa token vào image, cũng không dùng `ARG`/`ENV` làm kho giữ bí mật. Việc xóa tệp ở một layer sau không xóa bản đã nằm trong layer trước.

Một mẫu thiết kế tốt hơn là secret mount chỉ có trong bước cài, hoặc chuẩn bị wheel ở job tin cậy rồi chuyển artifact cho bước dựng sau. Nếu dùng secret mount, cần xác nhận công cụ dựng hỗ trợ, tệp không bị sao chép sang đích khác và cache không vô tình giữ dữ liệu nhạy cảm. Image chạy API hoặc worker không cần token của kho package nếu toàn bộ phụ thuộc đã được đưa vào lúc dựng.

### 8.3. Khi token bị lộ

Không chỉ xóa chuỗi khỏi file hiện tại. Quy trình xử lý nên gồm: thu hồi token, cấp credential thay thế với quyền phù hợp, xác định log/artifact/bản sao nào chứa token và xem lại truy cập trong khoảng bị lộ theo quy trình của tổ chức. Nếu token có quyền ghi, cần xem xét tính toàn vẹn của các bản phát hành liên quan. Tránh đưa chính token bị lộ vào ticket xử lý sự cố.

## 9. Tái lập bản cài: nguồn tin cậy, phiên bản và hash bổ trợ nhau

Cấu hình nguồn giải quyết câu hỏi “được tìm ở đâu”. Ghim phiên bản giới hạn lựa chọn. Hash giới hạn byte của tệp được chấp nhận. Ba lớp không thay thế cho nhau.

Với một tệp requirements đã được chuẩn bị đầy đủ và duyệt:

```bash
python -m pip install \
  --no-input \
  --require-hashes \
  --only-binary=:all: \
  -r requirements.lock.txt
```

Điều kiện của ví dụ:

- Tệp khóa đã liệt kê đầy đủ các phụ thuộc cần cài cho môi trường đích.
- Các requirement cần hash được ghim chính xác và có hash hợp lệ cho artifact được chấp nhận.
- Kho có wheel tương thích cho những package đó; lệnh cố ý thất bại nếu chỉ có source distribution.

Không dùng chuỗi hash giả để làm ví dụ có vẻ chạy được. Trong thực tế, tính hash từ artifact đã được nhận qua quy trình đáng tin, rồi duyệt thay đổi manifest. Lấy hash của một tệp không rõ nguồn gốc chỉ ghi nhận lại tệp đó, không làm nó đáng tin hơn. Chế độ hash của pip yêu cầu kiểm soát toàn bộ tập phụ thuộc liên quan, không chỉ một package trực tiếp. [Cài đặt có kiểm tra hash](https://pip.pypa.io/en/stable/topics/secure-installs/)

`--only-binary=:all:` giảm việc dựng từ mã nguồn trong bước cài, nhưng wheel vẫn chứa mã sẽ chạy khi ứng dụng sử dụng nó. “Có wheel” không tương đương “an toàn”. Nếu buộc phải dùng source distribution, tổ chức cần quy trình dựng đã kiểm soát; build backend và phụ thuộc dựng cũng nằm trong ranh giới tin cậy, không chỉ phụ thuộc chạy ứng dụng.

### 9.1. Một bộ wheel cho môi trường không ra mạng

Giả sử `requirements.lock.txt` đã đạt các điều kiện trên và máy chuẩn bị tương ứng với môi trường triển khai. Có thể chuẩn bị bộ wheel như sau:

```bash
python -m pip download \
  --require-hashes \
  --only-binary=:all: \
  --dest wheelhouse \
  -r requirements.lock.txt
```

Sau khi chuyển bộ wheel và manifest qua kênh được phép, cài ở môi trường đích:

```bash
python -m pip install \
  --no-index \
  --find-links ./wheelhouse \
  --require-hashes \
  --only-binary=:all: \
  -r requirements.lock.txt
```

Trong ví dụ này, tệp khóa không chứa requirement dạng URL/VCS trực tiếp và đã liệt kê đủ phụ thuộc. `--no-index` vô hiệu hóa việc tìm trên chỉ mục; nó không phải tường lửa chặn mọi loại truy cập mạng. Cần bảo đảm đầu vào không mở đường tải khác và hạ tầng vẫn cưỡng chế chính sách mạng nếu yêu cầu triển khai thật sự ngoại tuyến. [Các tùy chọn nguồn của `pip install`](https://pip.pypa.io/en/stable/cli/pip_install/)

Bộ wheel phải phù hợp với phiên bản Python, ABI, hệ điều hành và kiến trúc của máy đích. Một bộ dựng cho máy phát triển không mặc nhiên dùng được trong container Linux khác kiến trúc. Manifest nên ghi môi trường đích, các artifact và hash; không ghi credential.

## Lỗi thường gặp và cách sửa

Đừng sửa mọi lỗi bằng cách đổi token hoặc thêm nguồn. Bắt đầu từ lỗi gần gốc nhất trong log đã được làm sạch.

| Hiện tượng | Giả thuyết cần kiểm tra | Cách xử lý đúng hướng |
| --- | --- | --- |
| DNS, timeout, không kết nối được | Mạng, VPN, proxy, hostname hoặc đường tải artifact | Kiểm tra đường mạng được cấp cho đúng job và endpoint |
| Lỗi chứng chỉ HTTPS | CA thiếu/sai, hostname không khớp, chứng chỉ hết hạn, proxy TLS | Sửa chuỗi tin cậy, không bỏ xác minh để chạy tiếp |
| `401 Unauthorized` | Thiếu credential, token hết hạn, định dạng xác thực sai | Kiểm tra phương thức và thời hạn; cấp lại qua kênh bí mật |
| `403 Forbidden` | Danh tính không đủ quyền, sai phạm vi hoặc chính sách mạng | Kiểm tra ACL và repository; không cấp quyền quản trị chỉ để thử |
| `404` hoặc danh sách bản trống | Sai endpoint, sai tên, chưa phát hành, hoặc kho che tài nguyên không được phép | Xác minh tên và quyền; không kết luận ngay rằng package không tồn tại |
| `No matching distribution found` | Không thấy ứng viên phù hợp vì kho không truy cập được, phiên bản bị loại hoặc wheel không khớp môi trường | Xét cả truy cập kho, ràng buộc phiên bản, `Requires-Python`, wheel tags và chính sách chỉ dùng wheel; bổ sung đúng artifact thay vì tăng quyền token |
| Cài đặt chờ nhập thông tin trong CI | Chưa có cơ chế không tương tác | Cấp credential cho job và kiểm tra cấu hình provider |
| Đúng phiên bản nhưng nghi sai nguồn | Nguồn bổ sung, URL trực tiếp, cache hoặc chính sách định tuyến sai | Dừng phát hành, đối chiếu artifact/hash và các nguồn thực tế |
| Máy phát triển chạy, CI không chạy | Khác danh tính, home directory, nguồn, Python hoặc nền tảng | So sánh từng lớp cấu hình thay vì sao chép credential cá nhân |

Mã HTTP là dấu hiệu, không phải kết luận tuyệt đối: một số máy chủ cố ý che trạng thái tài nguyên riêng. Quy trình điều tra cần đối chiếu hành vi được nhà cung cấp tài liệu hóa.

Một thứ tự điều tra thực dụng:

1. Xác nhận đang gọi pip của đúng Python và đúng môi trường.
2. Xác nhận endpoint tải, tên chuẩn hóa và phiên bản đã phát hành.
3. Kiểm tra các nguồn thực tế, kể cả biến môi trường và nội dung requirements.
4. Kiểm tra mạng và TLS trước khi kết luận token sai.
5. Kiểm tra danh tính, thời hạn và quyền đọc của job.
6. Kiểm tra khả năng tương thích artifact với Python/nền tảng.
7. Đối chiếu hash và nguồn của artifact trước khi cho phép tiếp tục phát hành.

Nếu cần log chi tiết, thu thập trong môi trường có giới hạn truy cập, kiểm tra và che URL chứa credential trước khi chia sẻ. Không bật log cực kỳ chi tiết trên pipeline công khai rồi mới xử lý hậu quả.

## 10. Sản phẩm mẫu: dựng dịch vụ đơn hàng qua kho tổng hợp

### Bối cảnh và dữ kiện đầu vào

Nhóm có dịch vụ Python chạy dưới máy chủ ASGI và một worker xử lý nền, dùng cùng thư viện nghiệp vụ. Dữ kiện giả định:

- Endpoint đọc của kho tổng hợp là `https://packages.example/repository/python/simple/`.
- Kho nội bộ có `acme-order-core==1.4.2`.
- Các package công khai được lấy qua proxy của tổ chức.
- Tên chuẩn hóa bắt đầu bằng `acme-` phải chỉ lấy từ kho nội bộ; thiếu bản phải báo lỗi, không tìm ở nguồn công khai.
- CI được cấp tài khoản chỉ đọc `ci-reader` bằng token ngắn hạn qua cơ chế secret của nền tảng.
- Kho chấp nhận HTTP Basic với token ở phần mật khẩu. Job được cấp `.netrc` riêng, không tương tác.
- Tệp `requirements.lock.txt` đã được nhóm duyệt, có phiên bản và hash đầy đủ; chứa cả `acme-order-core==1.4.2`. Các phụ thuộc cần dùng có wheel tương thích với môi trường CI và triển khai.

Không cần kho thật để làm phần thiết kế. Không tạo package nội bộ giả trên PyPI để thử tình huống.

### Tiêu chí đầu ra của kịch bản

Thiết kế cần đáp ứng năm yêu cầu sau, trên giấy hoặc trong sandbox được cấp quyền:

1. Vẽ đường tải của một package nội bộ và một package công khai.
2. Viết cấu hình nguồn không chứa token và lệnh cài theo tệp khóa.
3. Nêu nơi cấp credential, quyền của nó và cách bảo đảm không nằm trong image kết quả.
4. Mô tả điều cần kiểm tra nếu CI báo `403`, rồi nếu báo không có wheel phù hợp.
5. Đề xuất cách kiểm chứng quy tắc “không fallback tên nội bộ” mà không tương tác với một kho công khai ngoài phạm vi cho phép.

### Cấu hình và quyết định thiết kế

Một phương án đáp ứng dữ kiện:

```ini
[global]
index-url = https://packages.example/repository/python/simple/
```

```bash
python -m pip install \
  --no-input \
  --require-hashes \
  --only-binary=:all: \
  -r requirements.lock.txt
python -m pip check
```

Đi kèm với lệnh phải có các giải thích sau:

- `PIP_EXTRA_INDEX_URL`, cấu hình nguồn bổ sung và URL trực tiếp không được âm thầm mở một đường tải khác. Cấu hình ví dụ là một phần của chính sách, không phải toàn bộ chính sách.
- Tệp `.netrc` thật do hệ thống CI cấp trong không gian job riêng, có quyền đọc phù hợp và không được đóng gói. Tài khoản cài không có quyền xuất bản.
- Kho tổng hợp định tuyến `acme-order-core` vào kho nội bộ. Quy tắc này được cưỡng chế tại kho, không được suy ra từ tiền tố `acme-` trong pip.
- `403` cần điều tra quyền và phạm vi của `ci-reader`; lỗi thiếu wheel cần điều tra artifact cùng nền tảng, không phải tăng quyền token.
- Có thể dùng một kho thử nghiệm cô lập với upstream giả do tổ chức kiểm soát để kiểm tra va chạm tên hoặc thiếu bản. Tiêu chí đạt là tên nội bộ không bao giờ được phục vụ từ upstream đó. Không cần xuất bản lên PyPI để chứng minh điều này.
- Kiểm thử cả cài mới trong môi trường sạch; máy đã cài sẵn package có thể che lỗi đường tải. Không xóa cache dùng chung của tổ chức chỉ để làm thử nghiệm.

Với bước triển khai ngoại tuyến, phương án tự đối chiếu còn phải có bộ wheel đủ cho môi trường đích, manifest/hash đi kèm và không có credential của kho trong bộ bàn giao.

### Quy trình đầu-cuối và sản phẩm bàn giao

Đầu vào cụ thể của job là tệp khóa đã duyệt và tệp `.netrc` tạm do CI cấp như dữ kiện trên. Tệp khóa phải ghim toàn bộ phụ thuộc cùng hash, **không có URL/VCS trực tiếp, tùy chọn đổi nguồn hoặc tham chiếu sang tệp requirements khác**. Job chạy bằng Python và hệ điều hành/kiến trúc tương ứng môi trường đích; có sẵn `pip`, `venv`, các tiện ích shell Unix và kết nối HTTPS được tổ chức cho phép. Ví dụ này không yêu cầu proxy mạng hoặc CA riêng; nếu hạ tầng cần chúng, phải truyền cấu hình đã duyệt một cách tường minh, không lấy lại toàn bộ môi trường cũ.

Sau khi thay endpoint minh họa bằng endpoint thật đã duyệt, có thể lưu đoạn sau thành `prepare-approved-wheels.sh` trong dự án thực hành. Script nhận ba đối số: tệp khóa, tệp xác thực do CI cấp và thư mục đầu ra **chưa tồn tại**. Không đưa script hay tệp bí mật vào image chạy dịch vụ.

```bash
#!/bin/sh
set +x
set -eu
umask 077

if [ "$#" -ne 3 ]; then
    printf '%s\n' 'Cách dùng: sh prepare-approved-wheels.sh LOCK_FILE NETRC_FILE OUTPUT_DIR' >&2
    exit 2
fi
if [ ! -f "$1" ] || [ ! -f "$2" ] || [ -e "$3" ]; then
    printf '%s\n' 'Cần hai tệp đầu vào và một thư mục đầu ra mới.' >&2
    exit 2
fi

JOB_HOME=$(mktemp -d)
trap 'rm -rf "$JOB_HOME"' 0
trap 'exit 1' HUP INT TERM
cp "$2" "$JOB_HOME/.netrc"
chmod 600 "$JOB_HOME/.netrc"

mkdir -p "$3/wheelhouse"
OUT=$(cd "$3" && pwd)
cp "$1" "$OUT/requirements.lock.txt"

env -i PATH="$PATH" HOME="$JOB_HOME" PIP_CONFIG_FILE=/dev/null \
    PIP_INDEX_URL='https://packages.example/repository/python/simple/' \
    python -m pip download \
    --no-input --require-hashes --only-binary=:all: \
    --dest "$OUT/wheelhouse" -r "$OUT/requirements.lock.txt"

rm -f "$JOB_HOME/.netrc"
python -m venv "$JOB_HOME/verify"
env -i PATH="$PATH" HOME="$JOB_HOME" PIP_CONFIG_FILE=/dev/null \
    "$JOB_HOME/verify/bin/python" -m pip install \
    --no-input --no-index --find-links "$OUT/wheelhouse" \
    --require-hashes --only-binary=:all: -r "$OUT/requirements.lock.txt"
env -i PATH="$PATH" HOME="$JOB_HOME" PIP_CONFIG_FILE=/dev/null \
    "$JOB_HOME/verify/bin/python" -m pip check > "$OUT/pip-check.txt"
python --version > "$OUT/target-python.txt"
uname -sm >> "$OUT/target-python.txt"
printf '%s\n' 'Đã chuẩn bị và kiểm tra bộ wheel; chỉ bàn giao khi job thành công.'
```

Ví dụ gọi trong job được phép, với đường dẫn tệp xác thực chứ không phải token trên dòng lệnh:

```bash
sh prepare-approved-wheels.sh requirements.lock.txt /run/secrets/package-netrc release-bundle
```

Đầu ra hoàn chỉnh của bước chuẩn bị là `release-bundle/wheelhouse/`, bản sao `requirements.lock.txt`, `pip-check.txt` và `target-python.txt`. Khi thành công, `pip-check.txt` ghi `No broken requirements found.`; đây chỉ là kiểm tra metadata phụ thuộc, vẫn phải chạy bộ kiểm thử ứng dụng ở pipeline phát hành. Bộ bàn giao không có `.netrc`; token nguồn do CI cấp vẫn phải được CI thu hồi hoặc xóa theo vòng đời job. Không đưa thư mục home tạm vào artifact upload. Ghi thêm thông tin image nền/ABI vào hồ sơ phát hành nếu hệ thống đích cần, vì tên Python và `uname` không mô tả hết tính tương thích wheel.

Ở giai đoạn triển khai không ra mạng, chuyển đúng bộ bàn giao đã kiểm tra và cài trong môi trường ảo sạch:

```bash
python -m pip install \
  --no-input --no-index --find-links ./release-bundle/wheelhouse \
  --require-hashes --only-binary=:all: \
  -r ./release-bundle/requirements.lock.txt
python -m pip check
```

Không cần credential kho ở giai đoạn này. Kiểm soát mạng ở hạ tầng vẫn cần để chứng minh yêu cầu ngoại tuyến; cờ `--no-index` chỉ kiểm soát tìm chỉ mục. Chỉ công bố bộ bàn giao nếu toàn bộ bước chuẩn bị và kiểm tra thành công, không upload một thư mục còn sót sau job lỗi.

**Vì sao chọn thiết kế này?**

1. **Một endpoint có chính sách ở máy chủ:** tên `acme-` không đi ra upstream công khai ngay cả khi thiếu bản. Việc xóa nguồn bổ sung phía client không thay thế kiểm chứng định tuyến ở kho.
2. **Môi trường tải tường minh:** `env -i` và `PIP_CONFIG_FILE=/dev/null` loại cấu hình pip/biến nguồn thừa khỏi lần tải; tệp khóa vẫn phải được duyệt vì nó là đầu vào riêng có thể đổi đường tải. PATH và Python do job tin cậy cung cấp.
3. **Secret có vòng đời ngắn:** bản sao `.netrc` chỉ nằm trong home riêng, quyền `600`, được xóa trước khi cài thử ngoại tuyến. CI cấp quyền đọc thay vì quyền xuất bản và không cấp secret cho mã chưa tin cậy.
4. **Kiểm tra tách khỏi quyền truy cập:** tải theo hash, sau đó cài lại trong môi trường mới chỉ từ wheelhouse. Cách này phát hiện bộ bàn giao thiếu phụ thuộc mà không che lỗi bằng package đã cài ở máy phát triển.

**Nhánh ngoại lệ:** nếu token hết hạn gây `401` hoặc thiếu quyền gây `403`, dừng job và cấp lại đúng quyền đọc qua CI, không chèn token mới vào log. Nếu thiếu wheel tương thích, `--only-binary=:all:` làm bước tải thất bại; nhóm phải chuẩn bị wheel phù hợp hoặc mở một quy trình dựng mã nguồn riêng đã duyệt, không bỏ cờ âm thầm. Nếu thiếu phiên bản nội bộ, kho phải báo lỗi thay vì chuyển sang package cùng tên công khai. Với mọi nhánh lỗi, không bàn giao thư mục đầu ra dở dang.

## Bài thực hành

Các bài dưới đây độc lập. Chỉ dùng dữ kiện giả định và kiểm tra bằng thiết kế; chỉ chạy lệnh khi có sandbox/kho thử được cấp quyền, không gửi credential thật hoặc xuất bản package lên kho công khai.

1. **Chọn endpoint và tách bí mật.** Quản trị viên đưa ba URL minh họa: `https://packages.example/repository/python/simple/` là chỉ mục đọc; `https://packages.example/upload/` dành cho xuất bản; `https://packages.example/projects/acme-order-core/` là trang web. Kho đọc dùng HTTP Basic, tài khoản `ci-reader`, token do CI cấp lúc chạy. Viết một cấu hình pip không chứa bí mật, mẫu `.netrc` không có token thật và nêu hai giới hạn bảo vệ tệp thật. Đầu ra phải chỉ rõ URL nào dùng để cài và vì sao hai URL còn lại không thay thế được nó.
2. **Xử lý va chạm tên và bản thiếu.** Requirement là `Acme_Order.Core>=1.4,<2`; kho nội bộ có `1.4.2`, upstream thử nghiệm do tổ chức kiểm soát có cùng tên chuẩn hóa ở bản `1.9.0`. Cấu hình hiện tại trộn hai chỉ mục bằng `extra-index-url`. Đề xuất chính sách nguồn thay thế và một phép thử khi bỏ `1.4.2` khỏi kho nội bộ thử nghiệm. Đầu ra gồm tên chuẩn hóa, giải thích rủi ro và tiêu chí đạt/không đạt của phép thử. Không cần đoán chắc bản mà mọi lần chạy pip sẽ chọn.
3. **Chẩn đoán hai job lỗi độc lập.** Job A nhận `403` khi tải từ endpoint đã được quản trị viên xác nhận đúng, TLS hợp lệ; danh tính dùng là `ci-reader`. Job B truy cập được kho, nhưng chạy CPython 3.12 trên Linux ARM64 trong khi bản package yêu cầu chỉ có wheel CPython 3.11 Linux x86-64; chính sách cấm source distribution. Viết bảng cho từng job gồm giả thuyết, chứng cứ cần xin/kiểm tra và cách sửa không nới chính sách. Nêu một cách sửa sai cần tránh ở mỗi job.
4. **Thiết kế bộ bàn giao ngoại tuyến.** Môi trường đích cố định là CPython 3.12, Linux x86-64 cùng image nền với job chuẩn bị. Manifest đã duyệt liệt kê đủ tám wheel tương thích, phiên bản và hash; không có URL trực tiếp hay tùy chọn đổi nguồn. CI được đọc kho qua `.netrc` tạm, token sống 20 phút. Máy đích bị chặn mạng. Viết quy trình tối thiểu tám bước từ cấp quyền đến bàn giao; nêu các tệp được chuyển, các tệp bị cấm chuyển và ba phép thử nghiệm thu gồm một nhánh lỗi hash. Không chế tạo hash hay token để làm bài trông có vẻ chạy được.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Chọn endpoint `/repository/python/simple/` vì trình cài đặt cần chỉ mục package, không phải trang HTML quản trị hay API xuất bản. Cấu hình và mẫu credential tách biệt:

```ini
[global]
index-url = https://packages.example/repository/python/simple/
```

```text
machine packages.example
  login ci-reader
  password TOKEN_FROM_SECRET_STORE
```

Mẫu không tự lấy secret; CI phải cấp nội dung thật bằng cơ chế bí mật. Hai giới hạn tối thiểu là quyền `600` trên tệp trong home riêng của job và xóa/thu hồi sau job, không commit hoặc đóng gói. Dùng tài khoản chỉ đọc vì bước cài không cần quyền xuất bản.

**Bài 2.** Tên chuẩn hóa là `acme-order-core`. Hai nguồn trộn chung tạo tập ứng viên có cùng tên và ràng buộc phù hợp; đổi thứ tự URL không tạo ưu tiên đáng tin. Dùng một kho tổng hợp cưỡng chế tên nội bộ chỉ từ kho nội bộ, đồng thời loại mọi nguồn bổ sung ẩn. Trong kho thử cô lập, bỏ bản nội bộ rồi cài mới với cache thử riêng: **đạt** khi báo không có artifact và không lấy bản `1.9.0` từ upstream; **không đạt** nếu upstream cung cấp tên nội bộ. Đối chiếu log định tuyến kho để phân biệt thất bại đúng chính sách với lỗi mạng. Phép thử này kiểm tra ranh giới nguồn, không chỉ khả năng cài thành công.

**Bài 3.**

| Job | Giả thuyết và chứng cứ | Sửa phù hợp | Không làm |
| --- | --- | --- | --- |
| A | Thiếu quyền đọc repository, sai phạm vi token hoặc chính sách truy cập; xem ACL, thời hạn và log đã che bí mật với quản trị viên | Cấp đúng quyền đọc cho repository/job được phép hoặc sửa phạm vi cấp token | Không thử bằng token quản trị hay in token ra log |
| B | Wheel không tương thích Python và kiến trúc; đối chiếu wheel tags, `Requires-Python`, phiên bản và môi trường job | Phát hành wheel đã duyệt cho CPython 3.12 Linux ARM64, hoặc chọn môi trường hỗ trợ theo quyết định dự án | Không đổi token, tắt TLS hay bỏ chính sách chỉ dùng wheel |

`403` là dấu hiệu cần đối chiếu hành vi máy chủ, không tự chứng minh mật khẩu sai. Job B đã truy cập được kho nên phải điều tra tương thích artifact thay vì quyền.

**Bài 4.** Một quy trình đủ tám bước: (1) kiểm tra manifest đã duyệt và image nền đích; (2) cấp token chỉ đọc cho job tin cậy; (3) mount `.netrc` riêng quyền `600`; (4) xác nhận một nguồn được duyệt, không nguồn ẩn; (5) tải bằng `pip download --require-hashes --only-binary=:all:`; (6) loại credential rồi cài thử trong môi trường sạch bằng `--no-index --find-links` và hash; (7) chạy `pip check` cùng kiểm thử ứng dụng, ghi hồ sơ môi trường; (8) chỉ bàn giao khi mọi bước đạt, thu hồi token và làm sạch home job. Chuyển tám wheel, manifest/hash và kết quả kiểm tra đã làm sạch; không chuyển `.netrc`, token, home CI hoặc cấu hình chứa bí mật. Vì manifest đủ tám wheel, không được âm thầm bổ sung wheel thứ chín chưa duyệt.

Ba phép thử nghiệm thu: cài sạch thành công khi chặn toàn bộ mạng; cố ý thay byte của một bản sao wheel trong sandbox phải gây lỗi hash và dừng phát hành; bỏ một wheel cần thiết phải làm cài thất bại thay vì tìm trên mạng. Giữ nguyên bộ gốc đã duyệt và dùng bản sao riêng cho phép thử phá lỗi. Hash chứng minh byte khớp manifest, không chứng minh mã an toàn, nên kiểm thử ứng dụng vẫn là bước riêng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tên có tiền tố tổ chức và phiên bản ghim chính xác vẫn chưa bảo đảm package đến từ kho riêng?
2. `--index-url` khác `--extra-index-url` ở điểm nào, và điều gì xảy ra nếu còn nguồn bổ sung trong biến môi trường?
3. Vì sao trình duyệt đăng nhập được vào kho bằng SSO nhưng pip trong CI vẫn có thể không tải được?
4. Tại sao CA nội bộ và token là hai vấn đề riêng? Dùng `--trusted-host` để chữa lỗi token có hợp lý không?
5. `pip check` và `--require-hashes` kiểm tra những gì khác nhau? Chúng có chứng nhận mã package an toàn không?
6. Nếu xóa `.netrc` ở layer sau của container, token đã hết rủi ro chưa? Vì sao bước chạy ứng dụng thường không cần token kho?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Tiền tố không được pip cưỡng chế như namespace riêng, còn ghim phiên bản chỉ giới hạn phiên bản. Một nguồn khác có thể có cùng tên chuẩn hóa và phiên bản; cần chính sách nguồn cùng artifact/hash được duyệt để kiểm soát hai lớp khác nhau.
2. `--index-url` chọn chỉ mục chính; `--extra-index-url` bổ sung địa điểm tìm ứng viên, không phải nguồn dự phòng có thứ tự. Nguồn bổ sung còn trong biến môi trường/cấu hình vẫn mở rộng tập ứng viên, nên chỉ thay chỉ mục chính chưa đủ cô lập nguồn.
3. Phiên đăng nhập và cookie của trình duyệt không tự trở thành danh tính tải của pip. CI cần cơ chế xác thực không tương tác mà kho hỗ trợ, với đúng hostname, phạm vi quyền và thời hạn token; SSO thành công không kiểm chứng các điều kiện đó.
4. CA giúp xác minh máy chủ và bảo vệ đường truyền; token chứng minh quyền của phía tải. Nới TLS không sửa quyền truy cập mà còn tăng nguy cơ gửi credential sai nơi, nên phải xử lý lỗi chứng chỉ và lỗi xác thực theo hai lớp riêng.
5. `pip check` đối chiếu yêu cầu phụ thuộc của các package đã cài. `--require-hashes` đối chiếu artifact tải/cài với hash được khai báo theo quy tắc hash mode. Cả hai đều không đánh giá hành vi mã hay thay thế phê duyệt nguồn và kiểm thử ứng dụng.
6. Chưa, vì layer trước vẫn có thể chứa tệp đã sao chép. Dùng secret mount hoặc job chuẩn bị wheel riêng thay vì `COPY` secret. Khi phụ thuộc đã được đưa vào bản dựng, API/worker chỉ chạy mã đã cài, không cần quyền đọc kho và không nên giữ token vô ích.

</details>

## Checklist trước khi xuất bản

- [ ] Đã ghi đúng endpoint chỉ mục đọc, không nhầm trang dự án hoặc endpoint xuất bản.
- [ ] Đã kiểm tra cấu hình pip, biến môi trường và requirements để loại nguồn bổ sung/URL trực tiếp ngoài chính sách.
- [ ] Đã kiểm chứng tên nội bộ không được lấy từ upstream công khai khi thiếu phiên bản trong kho riêng.
- [ ] Credential chỉ có quyền đọc đúng repository; secret không được cấp cho job chạy mã chưa tin cậy.
- [ ] CI cấp xác thực không tương tác; thời hạn token đủ cho job và có quy trình cấp lại/thu hồi.
- [ ] Hostname, chuỗi CA và đường tải artifact đã được xác minh; không dùng HTTP hay bỏ TLS để vượt lỗi.
- [ ] Manifest ghim đầy đủ phụ thuộc và hash được duyệt, wheel khớp Python/ABI/hệ điều hành/kiến trúc đích.
- [ ] Đã cài thử trong môi trường sạch; `pip check` và kiểm thử ứng dụng đều đạt theo vai trò riêng.
- [ ] Phép thử thiếu artifact hoặc sai hash dừng phát hành, không chuyển nguồn hoặc nới quyền tự động.
- [ ] Bộ bàn giao/image/log không có token hoặc `.netrc`; cache wheel nội bộ chỉ được chia sẻ đúng phạm vi.
- [ ] Nếu triển khai ngoại tuyến, đã cài từ bộ wheel dưới chính sách chặn mạng và không cần credential kho.

## 11. Chốt lại quyết định vận hành

Khi review một thay đổi cấu hình kho package, cần trả lời được sáu câu:

1. Mỗi tên package nội bộ được phép đến từ đâu?
2. Có nguồn bổ sung hoặc URL trực tiếp nào làm thay đổi tập ứng viên không?
3. Ai được tải, credential tồn tại bao lâu và có quyền gì?
4. Máy dựng xác minh máy chủ bằng chuỗi tin cậy nào?
5. Artifact nào đã được duyệt và làm sao phát hiện byte bị thay đổi?
6. Sau khi dựng xong, image, log, cache và tệp bàn giao có chứa dữ liệu riêng hoặc credential ngoài phạm vi cho phép không?

Một hệ thống tốt không chỉ cài thành công trên laptop của người tạo ra nó. Nó còn phải cài được trong job sạch, thất bại rõ ràng khi không đủ quyền hoặc thiếu artifact, và không âm thầm đổi sang một nguồn ngoài ranh giới tin cậy.

## Tài liệu tham khảo

1. [PyPA — Simple Repository API](https://packaging.python.org/en/latest/specifications/simple-repository-api/): tra giao diện chỉ mục để phân biệt endpoint cài đặt với trang dự án và đường xuất bản.
2. [pip — pip install](https://pip.pypa.io/en/stable/cli/pip_install/): tra cách tìm ứng viên, các tùy chọn nguồn, cài từ wheelhouse và cảnh báo dependency confusion với nguồn bổ sung.
3. [pip — Authentication](https://pip.pypa.io/en/stable/topics/authentication/): tra HTTP Basic, credential trong URL, `.netrc`, keyring và các điều kiện xác thực không tương tác.
4. [pip — Configuration](https://pip.pypa.io/en/stable/topics/configuration/): tra phạm vi cấu hình, thứ tự ưu tiên và hành vi của `PIP_CONFIG_FILE` khi cần loại cấu hình ẩn.
5. [pip — Secure installs](https://pip.pypa.io/en/stable/topics/secure-installs/): tra chế độ bắt buộc hash, yêu cầu ghim phụ thuộc và giới hạn của hash đối với độ an toàn mã.
6. [pip — HTTPS certificates](https://pip.pypa.io/en/stable/topics/https-certificates/): tra xác minh chứng chỉ và cách dùng bundle CA được duyệt thay vì bỏ kiểm tra HTTPS.
