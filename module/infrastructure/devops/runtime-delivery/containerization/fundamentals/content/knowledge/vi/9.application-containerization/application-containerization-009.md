# Thiết lập locale, múi giờ và encoding theo yêu cầu ứng dụng

## 1. Mục tiêu và phạm vi

Ứng dụng chạy trong container vẫn phải xử lý văn bản, ngày giờ và dữ liệu theo quy tắc xác định. Một tiến trình có thể chạy thành công nhưng hiển thị tiếng Việt sai dấu, sắp xếp chuỗi không đúng, ghi log lệch múi giờ hoặc đọc tệp với encoding không như mong đợi nếu môi trường runtime thiếu cấu hình phù hợp.

Ba khái niệm thường bị gộp chung là **locale**, **timezone** và **encoding**. Chúng có liên quan nhưng giải quyết những vấn đề khác nhau:

- **Locale** quy định các quy tắc theo ngôn ngữ và vùng như định dạng ngày, số, tiền tệ, cách sắp xếp và một số hành vi phân loại ký tự.
- **Timezone** quy định cách chuyển thời điểm tuyệt đối thành giờ địa phương, bao gồm độ lệch UTC và quy tắc thay đổi theo lịch sử.
- **Encoding** quy định cách biểu diễn ký tự thành byte, ví dụ UTF-8.

Thiết lập các giá trị này cần xét cả base image, thư viện hệ thống và runtime của ứng dụng. Chỉ đặt biến môi trường không bảo đảm locale đã được cài, timezone database đã có hoặc dữ liệu cũ đã được chuyển sang UTF-8.

Bài học thuộc module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, tập trung vào cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Việc chuẩn bị locale, timezone và encoding là một phần của cấu hình ứng dụng để image hoạt động nhất quán giữa máy phát triển, CI và môi trường triển khai.

Sau bài học, người học có thể:

- Phân biệt locale, timezone và encoding.
- Chọn giá trị mặc định phù hợp cho ứng dụng chạy trong container.
- Cài và cấu hình locale, tzdata trên Debian, Alpine và image tối giản.
- Thiết lập biến môi trường cho Docker, Compose và Kubernetes.
- Nhận diện khác biệt giữa hành vi của hệ điều hành và runtime Java, Node.js, Python, .NET hoặc Go.
- Kiểm tra lỗi ký tự, định dạng và thời gian trong chính image runtime cuối cùng.

## 2. Phân biệt locale, timezone và encoding

### 2.1. Locale là quy tắc ngôn ngữ và vùng

Locale có thể ảnh hưởng đến nhiều hành vi của chương trình:

| Thành phần locale | Ảnh hưởng |
|---|---|
| LC_CTYPE | Phân loại ký tự, xử lý ký tự và quy ước encoding trong môi trường locale |
| LC_TIME | Định dạng ngày, tháng, tên thứ và thời gian |
| LC_NUMERIC | Dấu thập phân và dấu phân nhóm số |
| LC_MONETARY | Định dạng số tiền và ký hiệu tiền tệ |
| LC_COLLATE | Quy tắc so sánh và sắp xếp chuỗi |
| LC_MESSAGES | Ngôn ngữ thông báo của một số chương trình |
| LANG | Locale mặc định cho các category chưa được đặt riêng |
| LC_ALL | Ghi đè tất cả category locale |

Ví dụ, cùng một giá trị số có thể được định dạng theo dấu thập phân khác nhau giữa các locale. Ngày 1 tháng 12 cũng có thể được hiển thị theo thứ tự ngày/tháng/năm hoặc tháng/ngày/năm. Các quy tắc này hữu ích ở giao diện và báo cáo dành cho người dùng.

Đối với dữ liệu máy đọc, nên dùng định dạng có quy tắc rõ ràng như ISO 8601, số thập phân với dấu chấm theo giao thức hoặc định dạng được schema quy định. Không nên để kết quả xử lý dữ liệu nghiệp vụ phụ thuộc ngầm vào locale của máy chạy.

### 2.2. Timezone là quy tắc giờ địa phương

Timezone ánh xạ một thời điểm UTC sang giờ địa phương. Một timezone có thể có độ lệch UTC và quy tắc thay đổi theo thời gian. Các quy tắc này được lưu trong cơ sở dữ liệu timezone, thường gọi là tzdata hoặc zoneinfo.

Ví dụ:

- Etc/UTC biểu diễn múi giờ UTC.
- Asia/Ho_Chi_Minh là tên timezone IANA dùng cho giờ Việt Nam.
- America/New_York có quy tắc daylight saving time thay đổi theo lịch sử và quy định địa phương.

Timezone không thay đổi đồng hồ hệ thống của kernel. Container thông thường dùng chung clock của host; biến TZ hoặc file /etc/localtime chỉ ảnh hưởng cách thư viện và ứng dụng diễn giải hoặc hiển thị giờ địa phương.

Không nên thay timezone bằng một độ lệch cố định như UTC+7 khi ứng dụng cần xử lý quy tắc vùng theo thời gian. Tên IANA cho phép thư viện tra cứu quy tắc lịch sử và các thay đổi được cập nhật trong tzdata.

### 2.3. Encoding là cách biến ký tự thành byte

Encoding xác định cách biểu diễn ký tự trong dữ liệu. UTF-8 là lựa chọn phổ biến cho ứng dụng web và hệ thống phân tán vì tương thích tốt với ASCII, hỗ trợ Unicode và được nhiều giao thức sử dụng.

Một ký tự tiếng Việt có dấu có thể được biểu diễn bằng nhiều byte UTF-8. Nếu chương trình đọc các byte UTF-8 như một encoding khác, kết quả thường là chuỗi ký tự sai (mojibake). Đặt LANG không tự chuyển đổi byte của tệp đã tồn tại; việc chuyển đổi cần được thực hiện rõ ràng bằng công cụ hoặc logic ứng dụng.

Cần phân biệt:

- Encoding của source file, cấu hình, CSV, log hoặc dữ liệu đầu vào.
- Encoding mặc định mà runtime dùng khi đọc/ghi.
- Encoding khai báo trong giao thức, ví dụ Content-Type của HTTP.
- Encoding và collation của database.
- Locale mà ứng dụng dùng để định dạng hoặc sắp xếp.

Các lớp này phải nhất quán theo hợp đồng dữ liệu. Ví dụ, API có thể trao đổi JSON UTF-8 trong khi giao diện người dùng định dạng ngày và số theo locale vi-VN.

## 3. Chọn mặc định cho ứng dụng container

### 3.1. Dùng UTC cho dịch vụ và log

Với backend service, worker và job nền, UTC thường là lựa chọn mặc định dễ vận hành:

- Log từ nhiều node có thể đối chiếu theo cùng một trục thời gian.
- Timestamp lưu trữ không phụ thuộc timezone của container hoặc host.
- Tránh nhầm lẫn khi triển khai ở nhiều khu vực.
- Không phải xử lý thay đổi giờ mùa hè khi lưu thời điểm tuyệt đối.

Có thể đặt:

~~~dockerfile
ENV TZ=Etc/UTC
~~~

Ứng dụng nên lưu timestamp theo UTC hoặc kiểu dữ liệu biểu diễn thời điểm tuyệt đối. Khi hiển thị cho người dùng, chuyển sang timezone phù hợp ở lớp giao diện hoặc nghiệp vụ.

Nếu nghiệp vụ yêu cầu lịch theo giờ địa phương, ví dụ lịch làm việc tại Việt Nam, hãy lưu timezone IANA cùng quy tắc hoặc dữ liệu lịch cần thiết. Một thời điểm và một giờ địa phương không phải cùng một loại dữ liệu: giờ địa phương có thể mơ hồ khi timezone đổi độ lệch.

### 3.2. Chọn locale riêng cho nhu cầu người dùng

Không phải backend nào cũng cần locale vi-VN. Có thể chia nhu cầu thành:

- **Dịch vụ xử lý dữ liệu máy:** ưu tiên định dạng bất biến, thường dùng UTC và UTF-8; dùng Locale.ROOT hoặc quy tắc của giao thức cho thao tác kỹ thuật.
- **Dịch vụ tạo nội dung tiếng Việt:** có thể cần locale vi-VN cho định dạng ngày, số hoặc thông báo.
- **Dịch vụ đa ngôn ngữ:** nhận locale từ yêu cầu hoặc hồ sơ người dùng và định dạng ở tầng ứng dụng; không nên thay đổi locale toàn tiến trình theo từng request nếu thư viện có trạng thái toàn cục.
- **Worker xử lý file:** cần xác định encoding đầu vào theo hợp đồng file, không đoán từ locale của container.

### 3.3. Thiết lập encoding nhất quán

Đối với hệ thống mới, nên thống nhất UTF-8 ở các ranh giới dữ liệu:

- Source code và file cấu hình được lưu dưới UTF-8.
- JSON và nội dung HTTP dùng UTF-8 theo chuẩn giao thức.
- Database, connection và driver được cấu hình phù hợp với Unicode.
- CSV hoặc file trao đổi ghi rõ encoding và quy ước BOM nếu có.
- Log được ghi bằng UTF-8 và thu thập theo định dạng nhất quán.

Biến LANG hoặc LC_CTYPE có thể ảnh hưởng đến chương trình dựa vào locale hệ điều hành, nhưng không thay thế việc khai báo encoding ở API, database hoặc định dạng file.

## 4. Các biến môi trường locale thường gặp

### 4.1. LANG

LANG đặt locale mặc định. Ví dụ:

~~~dockerfile
ENV LANG=C.UTF-8
~~~

C.UTF-8 thường được dùng khi cần môi trường UTF-8 mà không yêu cầu đầy đủ quy tắc vùng của một locale ngôn ngữ cụ thể. Khả năng có sẵn và cách triển khai phụ thuộc base image/libc, vì vậy phải xác minh trên image đang dùng.

Nếu ứng dụng cần định dạng theo tiếng Việt, có thể dùng locale cụ thể như vi_VN.UTF-8 trên hệ thống có locale đó được cài và sinh dữ liệu.

### 4.2. LC_ALL

LC_ALL ghi đè mọi category locale. Ví dụ:

~~~dockerfile
ENV LC_ALL=C.UTF-8
~~~

Khi đặt LC_ALL, các giá trị LC_TIME, LC_NUMERIC hoặc LC_COLLATE riêng lẻ không còn được ưu tiên. Vì vậy, không nên đặt LC_ALL một cách máy móc nếu ứng dụng cần các category khác nhau. Một cấu hình thường linh hoạt hơn là đặt LANG làm mặc định và chỉ đặt riêng category thực sự cần.

### 4.3. LC_CTYPE và LANGUAGE

LC_CTYPE liên quan đến phân loại ký tự và encoding theo locale. LANGUAGE là biến mở rộng thường được GNU gettext dùng để chọn ngôn ngữ thông báo; nó không thay thế LANG và không điều khiển toàn bộ định dạng ngày/số.

Ví dụ cấu hình:

~~~dockerfile
ENV LANG=vi_VN.UTF-8
ENV LC_CTYPE=vi_VN.UTF-8
ENV LC_TIME=vi_VN.UTF-8
ENV LC_NUMERIC=vi_VN.UTF-8
ENV LANGUAGE=vi:en
~~~

Các giá trị trên chỉ có hiệu lực đúng như mong muốn nếu locale vi_VN.UTF-8 có trong hệ thống và ứng dụng dùng các category tương ứng. Nếu locale chưa được cài, một số chương trình glibc có thể cảnh báo hoặc quay về locale khác.

## 5. Cài locale và timezone trên Debian/Ubuntu

### 5.1. Cài locale tiếng Việt và tzdata

Các image Debian/Ubuntu dùng glibc. Để sinh locale vi_VN.UTF-8, có thể cài package locales và bật locale tương ứng. Đồng thời cài tzdata nếu ứng dụng cần cơ sở dữ liệu timezone của hệ điều hành.

~~~dockerfile
FROM debian:bookworm-slim

RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
       locales \
       tzdata \
       ca-certificates \
    && sed -i '/^# vi_VN.UTF-8 UTF-8/s/^# //' /etc/locale.gen \
    && locale-gen vi_VN.UTF-8 \
    && rm -rf /var/lib/apt/lists/*

ENV LANG=vi_VN.UTF-8
ENV TZ=Asia/Ho_Chi_Minh

WORKDIR /app
COPY app /app/app
ENTRYPOINT ["/app/app"]
~~~

Lệnh locale-gen sinh dữ liệu locale từ cấu hình /etc/locale.gen. Nếu không cần định dạng vùng tiếng Việt mà chỉ cần UTF-8, có thể chọn C.UTF-8 nếu base image cung cấp sẵn và kiểm tra được bằng locale -a.

DEBIAN_FRONTEND=noninteractive được đặt cho lệnh cài package để tránh prompt tương tác trong lúc build. Không cần lưu biến này thành ENV lâu dài trong image runtime.

### 5.2. Thiết lập timezone file

Biến TZ thường đủ cho nhiều runtime và thư viện, nhưng một số chương trình đọc /etc/localtime hoặc cần file zoneinfo. Khi cần thiết lập rõ timezone hệ điều hành, có thể tạo liên kết:

~~~dockerfile
RUN ln -snf /usr/share/zoneinfo/Asia/Ho_Chi_Minh /etc/localtime \
    && echo "Asia/Ho_Chi_Minh" > /etc/timezone
~~~

Lệnh này cần được thực hiện sau khi tzdata đã được cài. /etc/timezone chủ yếu là metadata được một số công cụ sử dụng; /etc/localtime là file hoặc liên kết mà nhiều thư viện libc đọc để xác định timezone mặc định.

Không nên thay đổi timezone trong container đang chạy bằng cách sửa file hệ thống thủ công nếu có thể tạo image mới với cấu hình rõ ràng. Cấu hình có thể kiểm tra và tái lập tốt hơn khi được khai báo trong Dockerfile hoặc deployment.

## 6. Cấu hình trên Alpine và musl

Alpine dùng musl libc và BusyBox, nên mô hình locale khác với glibc. Không thể mặc định rằng các hướng dẫn locale-gen hoặc bộ locale archive của Debian sẽ áp dụng nguyên vẹn trên Alpine.

musl có hỗ trợ UTF-8 trong mô hình locale của nó, nhưng các quy tắc locale vùng như collation, định dạng ngày/số và dữ liệu locale không tương đương đầy đủ với mọi locale glibc. Nếu ứng dụng cần xử lý vùng/ngôn ngữ phức tạp, phải kiểm tra thư viện ứng dụng và gói bổ sung có sẵn cho đúng phiên bản Alpine.

Ví dụ cài tzdata trên Alpine:

~~~dockerfile
FROM alpine:3.21

RUN apk add --no-cache tzdata ca-certificates

ENV TZ=Asia/Ho_Chi_Minh

RUN cp /usr/share/zoneinfo/Asia/Ho_Chi_Minh /etc/localtime \
    && echo "Asia/Ho_Chi_Minh" > /etc/timezone

WORKDIR /app
COPY app /app/app
ENTRYPOINT ["/app/app"]
~~~

Với Alpine, hãy kiểm tra locale thực tế mà ứng dụng nhìn thấy, không suy ra từ việc biến LANG đã được đặt. Nếu yêu cầu chỉ là UTF-8, xác minh bằng một chương trình thực tế đọc/ghi ký tự tiếng Việt. Nếu yêu cầu định dạng vùng phức tạp, cân nhắc base image glibc hoặc dùng thư viện locale/ICU ở tầng ứng dụng.

## 7. Distroless và scratch

### 7.1. Distroless

Distroless thường không có shell hoặc package manager. Vì vậy, không thể vào container rồi chạy apt/apk để cài locale hoặc tzdata. Cần chọn đúng biến thể runtime và kiểm tra thành phần có sẵn, hoặc copy dữ liệu cần thiết từ build stage.

Ví dụ khái quát dùng multi-stage build để copy timezone data:

~~~dockerfile
FROM debian:bookworm-slim AS assets
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends tzdata \
    && rm -rf /var/lib/apt/lists/*

FROM gcr.io/distroless/base-debian12:nonroot AS runtime
ENV TZ=Asia/Ho_Chi_Minh
COPY --from=assets /usr/share/zoneinfo/Asia/Ho_Chi_Minh /usr/share/zoneinfo/Asia/Ho_Chi_Minh
COPY --from=assets /usr/share/zoneinfo/Etc/UTC /usr/share/zoneinfo/Etc/UTC
COPY --from=assets /usr/share/zoneinfo/UTC /usr/share/zoneinfo/UTC
COPY --chown=65532:65532 app /app
ENTRYPOINT ["/app"]
~~~

Đây là ví dụ minh họa; phải xác nhận đường dẫn, user, runtime và các file khác của biến thể distroless cụ thể. Nếu ứng dụng dùng locale glibc cụ thể, việc copy riêng một file timezone không tạo ra locale đó. Cần dùng biến thể có dữ liệu phù hợp hoặc đóng gói các thành phần locale cần thiết theo cách được hỗ trợ.

Distroless có thể đã bao gồm một số dữ liệu timezone hoặc trust store tùy biến thể. Hãy kiểm tra nội dung image và phiên bản thực tế trước khi copy trùng lặp hoặc giả định file tồn tại.

### 7.2. Scratch

Scratch không có filesystem hệ thống mặc định. Khi dùng scratch, mọi file cần thiết phải được copy hoặc tạo ra trong Dockerfile, chẳng hạn:

- Binary ứng dụng.
- CA bundle nếu gọi HTTPS.
- Zoneinfo hoặc file timezone cần thiết nếu runtime dựa vào dữ liệu đó.
- File cấu hình hoặc thư mục ghi mà ứng dụng yêu cầu.

Ví dụ với ứng dụng Go:

~~~dockerfile
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY . .
RUN CGO_ENABLED=0 go build -o /out/server ./cmd/server

FROM scratch AS runtime
COPY --from=build /out/server /server
COPY --from=build /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/
ENV TZ=Etc/UTC
USER 65532:65532
ENTRYPOINT ["/server"]
~~~

Trong Go, nếu ứng dụng dùng time.LoadLocation với tên timezone và runtime image không có zoneinfo, có thể nhúng dữ liệu timezone bằng package time/tzdata:

~~~go
import _ "time/tzdata"
~~~

Cách này làm tăng kích thước binary nhưng giúp ứng dụng có dữ liệu timezone dự phòng mà không cần copy toàn bộ thư mục zoneinfo. Cần kiểm tra ứng dụng thực sự dùng API timezone nào và dữ liệu tzdata được cập nhật khi nào.

Scratch không cung cấp locale hệ điều hành. Go cũng không tự động áp dụng đầy đủ quy tắc locale từ LANG như một số chương trình dựa trên libc. Nếu cần định dạng theo vùng/ngôn ngữ, ứng dụng phải dùng thư viện phù hợp hoặc tự quản lý quy tắc đó.

## 8. Thiết lập timezone và locale theo runtime

Các runtime có thể dùng dữ liệu hệ điều hành hoặc dữ liệu riêng. Vì vậy, cùng một biến TZ hay LANG có thể không tạo ra hành vi giống nhau ở mọi ứng dụng.

### 8.1. Java

Java sử dụng timezone database và locale data của runtime. Phiên bản JDK hiện đại có dữ liệu locale và timezone tích hợp, nhưng cấu hình hệ thống và thư viện native vẫn có thể ảnh hưởng đến một số hành vi. Java 18 trở lên dùng UTF-8 làm charset mặc định theo JEP 400 trong phần lớn môi trường; ứng dụng cũ hoặc runtime đặc thù cần xác minh.

Có thể cấu hình JVM rõ ràng:

~~~dockerfile
ENV TZ=Etc/UTC
ENTRYPOINT ["java", "-Duser.timezone=Etc/UTC", "-Dfile.encoding=UTF-8", "-jar", "/app/app.jar"]
~~~

Nếu cần locale mặc định tiếng Việt, có thể đặt thuộc tính:

~~~bash
-Duser.language=vi -Duser.country=VN
~~~

Locale mặc định không nên được dùng thay cho Locale.ROOT trong thao tác kỹ thuật như parse định danh, protocol hoặc số theo định dạng cố định. Với dữ liệu hiển thị, dùng API formatter có locale tường minh để tránh phụ thuộc cấu hình toàn tiến trình.

### 8.2. Node.js

Node.js hỗ trợ biến TZ trên các nền tảng được hỗ trợ và dùng ICU cho nhiều chức năng quốc tế hóa qua Intl. Khả năng định dạng theo locale phụ thuộc dữ liệu ICU được cung cấp cùng bản build Node.js.

Có thể kiểm tra:

~~~bash
node -p "process.env.TZ"
node -p "process.versions.icu"
node -e "console.log(new Intl.DateTimeFormat('vi-VN', { timeZone: 'Asia/Ho_Chi_Minh', dateStyle: 'full' }).format(new Date()))"
~~~

Nên truyền locale và timezone rõ ràng vào Intl.DateTimeFormat khi định dạng theo người dùng, thay vì dựa vào default locale của container. Khi đọc file, API fs trả Buffer nếu không chỉ định encoding; truyền 'utf8' khi muốn giải mã thành chuỗi UTF-8.

### 8.3. Python

Python có thể dùng locale của hệ điều hành cho một số API và dùng zoneinfo cho timezone. Trên Linux, zoneinfo thường đọc dữ liệu từ hệ thống; nếu không có, có thể dùng package tzdata của Python làm nguồn dự phòng.

Ví dụ:

~~~dockerfile
ENV LANG=C.UTF-8
ENV TZ=Etc/UTC
ENV PYTHONUTF8=1
ENV PYTHONIOENCODING=utf-8
~~~

Kiểm tra trong ứng dụng:

~~~python
import locale
import os
from datetime import datetime
from zoneinfo import ZoneInfo

print("LANG:", os.getenv("LANG"))
print("locale:", locale.setlocale(locale.LC_ALL, None))
print("default encoding:", __import__("sys").getdefaultencoding())
print("local time:", datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")))
~~~

PYTHONUTF8 bật UTF-8 mode trong các phiên bản Python hỗ trợ; PYTHONIOENCODING kiểm soát encoding của standard input/output. Chúng không tự chuyển đổi file dữ liệu đã có encoding khác. Với Python zoneinfo, cài tzdata khi image không có zoneinfo hệ thống và ứng dụng cần tên timezone.

### 8.4. .NET

Ứng dụng .NET trên Linux có thể cần ICU cho các thao tác globalization như so sánh chuỗi, định dạng ngày/số và xử lý culture. Nếu dùng image rất tối giản, cần kiểm tra ICU và timezone data có trong runtime image hay không.

Biến DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1 bật chế độ invariant globalization trong một số cấu hình .NET. Chế độ này có thể giảm dependency nhưng làm hạn chế các hành vi theo culture; không bật nếu ứng dụng cần định dạng tiếng Việt, collation hoặc dữ liệu globalization đầy đủ.

Ứng dụng cần timezone địa phương cũng phải có dữ liệu timezone phù hợp. Hãy kiểm thử DateTime, DateTimeOffset và TimeZoneInfo trên image cuối cùng; ưu tiên lưu thời điểm theo UTC và dùng timezone IANA khi chuyển đổi cho người dùng.

### 8.5. Go

Go không dựa vào locale hệ điều hành để tự động định dạng ngày, số và sắp xếp theo mọi ngôn ngữ. Ứng dụng thường dùng layout rõ ràng cho time.Format và thư viện bổ sung như golang.org/x/text cho xử lý locale, Unicode hoặc collation.

Timezone có thể lấy từ biến TZ và dữ liệu zoneinfo. Khi dùng scratch, có thể copy zoneinfo hoặc nhúng package time/tzdata. Không nên giả định đặt LANG=vi_VN.UTF-8 sẽ khiến mọi formatter trong Go tự động đổi sang định dạng tiếng Việt.

## 9. Thiết lập trong Dockerfile, Compose và Kubernetes

### 9.1. Dockerfile

Có thể đặt cấu hình mặc định trong image:

~~~dockerfile
FROM debian:bookworm-slim

RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
       locales tzdata ca-certificates \
    && sed -i '/^# vi_VN.UTF-8 UTF-8/s/^# //' /etc/locale.gen \
    && locale-gen vi_VN.UTF-8 \
    && rm -rf /var/lib/apt/lists/*

ENV LANG=vi_VN.UTF-8
ENV TZ=Etc/UTC

WORKDIR /app
COPY app.jar /app/app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Trong ví dụ này, locale mặc định là tiếng Việt nhưng timezone vận hành là UTC. Hai lựa chọn độc lập và có thể được kết hợp theo nhu cầu ứng dụng.

### 9.2. Docker Compose

Compose có thể ghi đè biến môi trường theo từng service:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    environment:
      LANG: vi_VN.UTF-8
      TZ: Etc/UTC

  report-worker:
    image: registry.example.com/team/report-worker:1.0
    environment:
      LANG: vi_VN.UTF-8
      LC_TIME: vi_VN.UTF-8
      TZ: Asia/Ho_Chi_Minh
~~~

Service report-worker dùng timezone địa phương cho nghiệp vụ báo cáo. Nếu image không có locale vi_VN.UTF-8 hoặc tzdata tương ứng, chỉ đặt biến môi trường sẽ không bổ sung dữ liệu còn thiếu.

Không nên dùng environment variable để truyền secret. Locale và timezone không phải secret, nhưng các cấu hình nhạy cảm nên được quản lý bằng cơ chế secret/config phù hợp.

### 9.3. Kubernetes

Pod có thể đặt các biến môi trường cho container:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: report-api
  template:
    metadata:
      labels:
        app: report-api
    spec:
      containers:
        - name: api
          image: registry.example.com/team/report-api:1.0
          env:
            - name: LANG
              value: "vi_VN.UTF-8"
            - name: TZ
              value: "Etc/UTC"
~~~

Kubernetes truyền environment variable vào container. Nó không tự cài locale archive, tzdata hoặc ICU vào image. Các dependency phải có trong image hoặc được cung cấp bằng cách phù hợp với nền tảng và chính sách vận hành.

Nếu cần timezone data được quản lý ngoài image, có thể mount dữ liệu cấu hình đã được chuẩn bị, nhưng cần kiểm soát phiên bản tzdata và quyền truy cập. Với đa số dịch vụ, đóng gói dependency cần thiết trong image giúp triển khai nhất quán hơn.

## 10. Kiểm tra locale, timezone và encoding

### 10.1. Kiểm tra biến môi trường và locale hệ điều hành

Trong image có shell và tiện ích locale:

~~~bash
printenv | grep -E '^(LANG|LC_|LANGUAGE|TZ)='
locale
locale -a
~~~

- printenv cho biết biến môi trường thực tế của tiến trình.
- locale hiển thị locale đang được áp dụng cho từng category.
- locale -a liệt kê các locale mà libc nhận diện được.

Nếu LANG được đặt nhưng locale -a không có locale tương ứng, có thể cấu hình chưa hoàn chỉnh. Trên Alpine/musl, kết quả và khả năng locale khác glibc; hãy diễn giải theo libc của image.

### 10.2. Kiểm tra timezone

~~~bash
date
date -u
date '+%Y-%m-%dT%H:%M:%S%z'
readlink /etc/localtime
~~~

So sánh date với date -u để xem độ lệch hiển thị. Kiểm tra /etc/localtime nếu ứng dụng hoặc libc dựa vào file này. Nếu image không có lệnh date hoặc readlink, dùng một chương trình kiểm tra trong build/test stage hoặc quan sát từ công cụ phù hợp.

Đối với ứng dụng, hãy kiểm tra cả chuyển đổi giữa UTC và timezone nghiệp vụ, đặc biệt tại các mốc lịch sử có thay đổi timezone hoặc daylight saving time.

### 10.3. Kiểm tra encoding của file

Có thể dùng:

~~~bash
file -bi input.csv
iconv -f ISO-8859-1 -t UTF-8 input.csv > output.csv
~~~

Lệnh iconv chỉ là ví dụ chuyển đổi khi đã biết encoding nguồn. Không nên đoán encoding rồi chuyển hàng loạt file vì có thể làm hỏng dữ liệu. Trước khi chuyển đổi, xác định encoding từ hợp đồng nguồn, metadata hoặc kiểm tra mẫu có kiểm soát; giữ bản gốc và xác minh nội dung sau chuyển đổi.

Nếu file đã là UTF-8, không cần chuyển đổi chỉ vì locale container khác. Nếu một ứng dụng nhận UTF-8 qua HTTP, hãy xác nhận header và cách driver/runtime giải mã payload.

### 10.4. Kiểm tra trong runtime cuối cùng

Các image distroless hoặc scratch thường không có shell, locale, date, file hoặc iconv. Không thể coi việc lệnh debug không tồn tại là lỗi ứng dụng. Hãy tạo bài kiểm thử trong CI hoặc một binary kiểm tra nhỏ được build riêng, sau đó chạy đúng image runtime để xác nhận:

- Ký tự tiếng Việt được đọc/ghi nguyên vẹn.
- API trả Content-Type và dữ liệu Unicode đúng.
- Timestamp được chuyển đổi theo timezone mong muốn.
- Sắp xếp hoặc định dạng số dùng locale phù hợp.
- Ứng dụng không phụ thuộc tiện ích chỉ có trong build image.

## 11. Các lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Tiếng Việt hiển thị thành ký tự lỗi | Encoding nguồn và encoding đọc không khớp | Xác định encoding thật, chuẩn hóa UTF-8 và kiểm tra ranh giới dữ liệu |
| LANG đã đặt nhưng locale vẫn là C | Locale chưa được sinh hoặc libc không hỗ trợ locale đó | Kiểm tra locale -a, cài/generate đúng locale hoặc chọn base phù hợp |
| Định dạng số/ngày khác mong đợi | Locale mặc định hoặc category không đúng | Đặt locale tường minh ở ứng dụng hoặc category cần thiết |
| Log lệch giờ so với hệ thống khác | Container dùng timezone khác hoặc ứng dụng tự đặt timezone | Dùng UTC cho log và kiểm tra timezone trong ứng dụng |
| TZ đã đặt nhưng timezone tên vùng không hoạt động | Thiếu tzdata/zoneinfo hoặc runtime không đọc TZ như dự kiến | Cài/copy tzdata và kiểm thử bằng runtime thực tế |
| Python zoneinfo báo không tìm thấy timezone | Thiếu zoneinfo hệ thống và package tzdata | Cài tzdata hệ điều hành hoặc package tzdata Python |
| Java hiển thị ngày theo locale không mong muốn | Default locale JVM khác mong đợi | Đặt locale trong ứng dụng hoặc thuộc tính JVM, kiểm thử formatter |
| .NET thiếu culture hoặc format khác | Thiếu ICU hoặc đang bật invariant globalization | Cung cấp ICU phù hợp và tắt invariant mode nếu cần |
| Alpine khác kết quả Debian | Khác biệt musl và glibc hoặc dữ liệu locale | Kiểm thử riêng trên Alpine, cân nhắc base glibc hoặc ICU ứng dụng |
| Scratch không tìm được timezone | Không có zoneinfo | Copy dữ liệu cần thiết hoặc nhúng tzdata trong ứng dụng |
| Chỉ một số node hiển thị giờ khác | Image, tzdata hoặc runtime giữa các node không đồng nhất | Pin image digest, đồng bộ rollout và theo dõi phiên bản tzdata |

### Tình huống 1: log tiếng Việt bị lỗi dấu

Ứng dụng đọc CSV từ hệ thống cũ, dữ liệu nguồn dùng encoding Windows-1258 nhưng worker mặc định đọc UTF-8. Đặt LANG=vi_VN.UTF-8 không tự sửa byte đầu vào. Cách xử lý là xác định encoding theo hợp đồng nguồn, chuyển đổi có kiểm soát sang UTF-8 hoặc cấu hình parser đọc đúng encoding gốc, rồi ghi dữ liệu ra UTF-8.

### Tình huống 2: báo cáo lệch một ngày

Một worker chạy ở UTC nhưng code nghiệp vụ lấy ngày hiện tại theo UTC trong khi báo cáo cần ngày địa phương Việt Nam. Các bản ghi gần nửa đêm UTC có thể thuộc ngày khác theo giờ Việt Nam. Cần chuyển timestamp sang Asia/Ho_Chi_Minh trước khi xác định ngày báo cáo, đồng thời lưu thời điểm gốc theo UTC.

### Tình huống 3: image tối giản không có timezone data

Binary chạy trong scratch và hiển thị UTC đúng, nhưng time.LoadLocation không tìm thấy Asia/Ho_Chi_Minh. Image không có zoneinfo. Có thể copy dữ liệu timezone từ build stage hoặc nhúng package time/tzdata trong binary Go, rồi kiểm thử lại trên image cuối.

## 12. Thực hành tốt khi triển khai

1. **Chuẩn hóa encoding:** dùng UTF-8 cho source, cấu hình, API và file trao đổi mới; ghi rõ encoding cho nguồn dữ liệu cũ.
2. **Dùng UTC cho thời điểm lưu trữ và log:** chuyển sang timezone người dùng tại lớp hiển thị hoặc nghiệp vụ.
3. **Dùng tên timezone IANA:** tránh tự cộng/trừ một offset cố định cho các quy tắc vùng.
4. **Đặt locale theo nhu cầu:** dùng C.UTF-8 khi chỉ cần UTF-8 nếu base hỗ trợ; dùng locale vùng khi ứng dụng thật sự cần quy tắc định dạng tương ứng.
5. **Không nhầm biến môi trường với dependency:** LANG không sinh locale, TZ không cài tzdata, và UTF-8 mode không chuyển đổi file.
6. **Kiểm tra libc:** Debian/glibc và Alpine/musl có mô hình locale khác nhau.
7. **Đóng gói đúng dữ liệu cho image tối giản:** distroless và scratch có thể cần copy timezone, CA hoặc thư viện mà ứng dụng phụ thuộc.
8. **Cấu hình runtime rõ ràng:** dùng API formatter với locale/timezone tường minh cho dữ liệu người dùng.
9. **Giữ các dịch vụ nhất quán:** pin image digest và cập nhật tzdata/base image theo quy trình.
10. **Kiểm thử image cuối:** kiểm tra Unicode, TLS, timezone, locale và hành vi ứng dụng sau khi đã chuyển sang runtime image tối giản.

## 13. Checklist trước khi phát hành image

- Source code, Dockerfile và file cấu hình có encoding đã xác định.
- Dữ liệu đầu vào có hợp đồng encoding; không dựa vào LANG để đoán byte.
- Locale được chọn có sẵn trong libc hoặc runtime cần dùng.
- LC_ALL không vô tình ghi đè các category locale riêng.
- Timezone dùng tên IANA phù hợp với nghiệp vụ.
- tzdata hoặc zoneinfo có trong runtime image nếu thư viện cần.
- Java, Node.js, Python, .NET hoặc Go đã được kiểm tra theo hành vi riêng.
- Log và timestamp lưu trữ dùng quy ước thống nhất.
- Image distroless/scratch đã được kiểm thử mà không dựa vào shell.
- Các bài test chạy trên chính digest image dự kiến triển khai.
- Base image và tzdata có quy trình cập nhật, quét và truy vết.

## 14. Kết luận

Locale, timezone và encoding là ba cấu hình khác nhau. Locale quyết định quy tắc ngôn ngữ và vùng; timezone chuyển đổi thời điểm sang giờ địa phương theo dữ liệu quy tắc; encoding xác định cách ký tự được biểu diễn thành byte. Việc đặt LANG, TZ hoặc biến encoding chỉ có tác dụng khi libc, runtime và dữ liệu cần thiết đã sẵn sàng.

Với dịch vụ backend, UTC và UTF-8 là mặc định dễ phối hợp; locale vùng nên được chọn khi nghiệp vụ hoặc nội dung hiển thị cần đến nó. Debian/glibc, Alpine/musl, distroless và scratch có mức hỗ trợ khác nhau, vì vậy cần kiểm tra dependency thực tế và đóng gói locale/tzdata phù hợp. Java, Node.js, Python, .NET và Go cũng có cách sử dụng locale và timezone riêng.

Một image được chuẩn bị tốt phải xử lý đúng Unicode, định dạng dữ liệu và thời gian trong chính môi trường runtime cuối cùng. Hãy kiểm thử các trường hợp tiếng Việt có dấu, chuyển đổi timezone, dữ liệu ngày giờ và hành vi của runtime trước khi phát hành để tránh lỗi chỉ xuất hiện khi container chạy trên môi trường production.
