# Giới hạn băng thông tải xuống bằng limit_rate

Một máy chủ có thể xử lý request nhanh nhưng vẫn làm nghẽn đường truyền nếu nhiều client tải tệp lớn cùng lúc. Trong trường hợp này, giới hạn số request mỗi giây không giải quyết trực tiếp vấn đề: một request tải tệp 2 GB có thể giữ băng thông trong nhiều phút dù client chỉ gửi đúng một request.

Nginx có directive **limit_rate** để điều tiết tốc độ gửi response tới client. Cơ chế này hữu ích cho tải tệp tĩnh, bản sao lưu, gói cài đặt và response lớn từ backend. Có thể kết hợp **limit_rate_after** để cho phép truyền một phần đầu nhanh hơn rồi mới giới hạn phần còn lại.

Điểm quan trọng nhất: **limit_rate giới hạn tốc độ truyền response cho từng request**. Nó không tự đặt một hạn mức băng thông tổng hợp cho toàn bộ người dùng, một địa chỉ IP hay toàn bộ máy chủ. Cần hiểu phạm vi đó trước khi chọn giá trị và kết hợp với các cơ chế bảo vệ khác.

## 1. limit_rate kiểm soát điều gì?

Directive **limit_rate** giới hạn tốc độ Nginx gửi phần body của response tới client. Giá trị được tính theo byte mỗi giây; có thể dùng hậu tố kích thước như **k** hoặc **m** để biểu diễn đơn vị lớn hơn. Ví dụ:

~~~nginx
location /downloads/ {
    limit_rate 200k;
}
~~~

Trong ví dụ, Nginx điều tiết response ở mức xấp xỉ 200 KiB mỗi giây cho **mỗi request** thuộc location này. Giá trị mặc định là 0, nghĩa là không áp dụng giới hạn tốc độ.

Cơ chế này có thể áp dụng cho response do Nginx phục vụ trực tiếp, chẳng hạn file tĩnh, và response được chuyển tiếp từ upstream qua reverse proxy. Nó điều tiết dữ liệu gửi về phía client; không phải giới hạn tốc độ client upload request body lên Nginx.

### 1.1. Giới hạn theo request, không phải tổng băng thông client

Giả sử một client mở đồng thời ba request tải tệp, mỗi response được giới hạn ở 200 KiB/s. Tổng tốc độ mà client quan sát có thể xấp xỉ 600 KiB/s, tùy trạng thái mạng, bộ đệm và cách truyền dữ liệu.

Điều này cũng có thể xảy ra khi client dùng nhiều kết nối hoặc nhiều stream HTTP/2. Mỗi response được điều tiết riêng. Vì vậy:

- Một request tải tệp lớn có thể bị giới hạn ở tốc độ đã đặt.
- Nhiều request tải đồng thời có thể cộng dồn tốc độ.
- Nhiều client khác nhau có thể cùng truyền ở mức giới hạn riêng của từng request.
- Một client có thể chia tệp thành nhiều HTTP Range request song song; mỗi request vẫn có giới hạn riêng.

Nếu mục tiêu là giới hạn tổng băng thông của từng người dùng, chỉ đặt **limit_rate** là chưa đủ. Có thể kết hợp **limit_conn** để giới hạn số request tải đang hoạt động theo một khóa, nhưng đây chỉ là cách gián tiếp khống chế mức cộng dồn. Nếu cần quota băng thông theo tài khoản hoặc một trần băng thông tổng hợp chính xác trên nhiều Nginx instance, cần cơ chế ở tầng ứng dụng, API gateway, CDN hoặc hệ thống quản lý lưu lượng mạng có trạng thái phù hợp.

### 1.2. Phân biệt với limit_req và limit_conn

| Cơ chế | Đại lượng được giới hạn | Ví dụ |
|---|---|---|
| **limit_req** | Tốc độ request đến Nginx theo thời gian | Tối đa trung bình 5 request/giây theo khóa |
| **limit_conn** | Số request đang được xử lý đồng thời theo khóa | Tối đa 3 request tải đang hoạt động |
| **limit_rate** | Tốc độ gửi response cho từng request | Mỗi response tải xuống tối đa 200 KiB/s |
| **limit_rate_after** | Lượng dữ liệu đầu response được gửi trước khi áp dụng limit_rate | Gửi 1 MiB đầu không giới hạn, phần sau giới hạn ở 200 KiB/s |

Một endpoint tải tệp có thể cần cả ba cơ chế đầu tiên: **limit_req** để tránh request mới đến dồn dập, **limit_conn** để giới hạn số lượt tải đồng thời của một client, và **limit_rate** để điều tiết tốc độ từng response. Mỗi directive giải quyết một vấn đề riêng.

## 2. Cấu hình limit_rate cho file tải xuống

### 2.1. Giới hạn mọi response trong một location

Giả sử Nginx phục vụ file từ thư mục /srv/downloads/:

~~~nginx
server {
    listen 80;
    server_name files.example.com;

    location /downloads/ {
        alias /srv/downloads/;
        limit_rate 200k;
    }
}
~~~

Khi client yêu cầu /downloads/archive.zip, Nginx tìm file tương ứng trong thư mục được ánh xạ và điều tiết tốc độ gửi response theo giới hạn đã đặt. Với cấu hình alias ở trên, đường dẫn file được ghép từ phần URI sau /downloads/ với thư mục /srv/downloads/.

Hãy bảo đảm user chạy Nginx có quyền đọc file và đường dẫn ánh xạ đúng. Trong môi trường thực tế, nên dùng HTTPS và kiểm soát quyền truy cập đối với file riêng tư.

### 2.2. Chỉ giới hạn một nhóm file

Có thể áp dụng giới hạn cho một location cụ thể, giữ các nội dung khác theo cấu hình thông thường:

~~~nginx
server {
    listen 443 ssl;
    server_name files.example.com;

    location /public/ {
        alias /srv/public/;
    }

    location /large-downloads/ {
        alias /srv/large-downloads/;
        limit_rate 150k;
    }
}
~~~

Ở đây, file trong /public/ không nhận giới hạn do location này đặt ra, còn response thuộc /large-downloads/ được giới hạn theo từng request. Cách phân chia location giúp chọn chính sách theo loại nội dung, ví dụ gói cài đặt lớn hoặc bản sao lưu.

Cần kiểm tra quy tắc khớp location và cấu hình kế thừa thực tế để chắc chắn request được xử lý bởi location dự kiến. Một location con khác có thể có chính sách riêng.

### 2.3. Kết hợp limit_rate_after

Nếu muốn client nhận phần đầu của file nhanh để bắt đầu xử lý, sau đó giảm tốc độ phần còn lại, dùng **limit_rate_after**:

~~~nginx
location /downloads/ {
    alias /srv/downloads/;

    limit_rate_after 1m;
    limit_rate 200k;
}
~~~

Với cấu hình này, Nginx truyền 1 MiB đầu tiên mà chưa áp dụng giới hạn tốc độ; dữ liệu tiếp theo được điều tiết ở mức 200 KiB/s cho request đó. Nếu file nhỏ hơn ngưỡng ban đầu, toàn bộ response có thể được gửi trước khi giới hạn bắt đầu có tác dụng.

**limit_rate_after** không phải kích thước tối đa của file và cũng không phải một lượng burst được chia sẻ giữa nhiều request. Đây là ngưỡng byte đầu tiên của từng response. Mỗi request mới có phần đầu riêng.

Một số trường hợp dùng được:

- Tải gói cài đặt: cho phép client nhận phần đầu nhanh rồi điều tiết phần lớn dữ liệu.
- Tải bản sao lưu: giảm tốc độ truyền kéo dài trong khi vẫn cho phép response bắt đầu nhanh.
- Phân phối nội dung lớn: giảm mức sử dụng băng thông kéo dài trong khi vẫn cho phép response bắt đầu nhanh.

Chọn ngưỡng dựa trên kích thước file, nhu cầu ứng dụng và mức băng thông có thể cấp. Nếu ngưỡng quá lớn so với file, chính sách giới hạn có thể hầu như không tác động.

## 3. Áp dụng giới hạn cho response từ reverse proxy

Nginx cũng có thể điều tiết response do backend tạo ra:

~~~nginx
upstream report_backend {
    server 127.0.0.1:9000;
}

server {
    listen 443 ssl;
    server_name app.example.com;

    location /exports/ {
        proxy_pass http://report_backend;
        proxy_buffering on;

        limit_rate_after 512k;
        limit_rate 300k;
    }
}
~~~

Ví dụ này chuyển request /exports/ tới backend báo cáo. Nginx cho phép truyền 512 KiB đầu của response trước khi giới hạn phần tiếp theo ở mức 300 KiB/s cho request đó.

### 3.1. Ảnh hưởng của proxy_buffering

Khi **proxy_buffering on** (mặc định trong cấu hình proxy thông thường), Nginx có thể đọc response từ upstream vào các buffer rồi gửi tới client theo tốc độ bị giới hạn. Nếu response lớn hơn vùng buffer, một phần dữ liệu có thể được ghi vào file tạm theo cấu hình proxy temp path.

Cách này giúp client tải chậm không nhất thiết buộc backend phải truyền dữ liệu với cùng tốc độ trong toàn bộ thời gian. Tuy nhiên, cần theo dõi dung lượng bộ nhớ, dung lượng đĩa tạm và lưu lượng đọc/ghi khi có nhiều response lớn.

Khi **proxy_buffering off**, response được chuyển tiếp đồng bộ hơn theo tốc độ nhận từ upstream và gửi tới client. Một client tải chậm có thể khiến việc đọc response từ backend bị chậm theo, làm kết nối hoặc tài nguyên upstream được giữ lâu hơn. Hãy thử nghiệm với workload thật trước khi tắt buffering cho endpoint tải lớn.

Không nên bật hoặc tắt buffering chỉ để làm cho con số limit_rate có vẻ chính xác hơn. Hãy chọn buffering theo yêu cầu về độ trễ, bộ nhớ, đĩa tạm, streaming và khả năng chịu tải của backend.

### 3.2. Tải xuống từ backend có thể cần chính sách riêng

Một số backend tự phát header hoặc cơ chế streaming, range request và response động. Khi đặt giới hạn tại Nginx, cần xác minh:

- Response vẫn có status code và header phù hợp.
- Tải tiếp tục hoặc tải theo byte range hoạt động đúng nếu ứng dụng hỗ trợ.
- Client không nhận dữ liệu bị cắt khi kết nối chậm hoặc timeout.
- Backend không bị giữ kết nối quá lâu do buffering và tốc độ truyền.
- Các response lỗi vẫn được xử lý đúng và không bị nhầm thành file tải thành công.

Nginx điều tiết phần response truyền tới client. Nó không thay thế logic sinh file, quyền tải file, xác thực, kiểm tra quyền sở hữu dữ liệu hay quota nghiệp vụ trong backend.

## 4. Điều chỉnh tốc độ theo URI hoặc điều kiện

Từ Nginx 1.17.0, tham số của **limit_rate** có thể chứa biến. Nhờ đó, có thể chọn tốc độ theo URI hoặc điều kiện đã được xác định trong cấu hình.

Ví dụ: chỉ áp dụng giới hạn cho đường dẫn tải file lớn:

~~~nginx
http {
    map $uri $download_rate {
        default                 0;
        ~^/downloads/large/     150k;
        ~^/downloads/archive/   300k;
    }

    server {
        listen 443 ssl;
        server_name files.example.com;

        location /downloads/ {
            alias /srv/downloads/;
            limit_rate $download_rate;
        }
    }
}
~~~

Trong ví dụ:

- URI không thuộc hai nhóm được ánh xạ nhận giá trị 0, nghĩa là không áp dụng giới hạn.
- URI bắt đầu bằng /downloads/large/ nhận mức 150 KiB/s cho mỗi request.
- URI bắt đầu bằng /downloads/archive/ nhận mức 300 KiB/s cho mỗi request.

Các biểu thức map được đánh giá theo thứ tự ưu tiên của Nginx; hãy kiểm tra các mẫu URI để tránh một mẫu rộng che khuất mẫu cụ thể. Nên dùng URI đã chuẩn hóa và thử với các đường dẫn thực tế.

### 4.1. Chọn tốc độ theo gói dịch vụ

Về mặt kỹ thuật, có thể ánh xạ một biến đã được xác thực sang tốc độ khác nhau, chẳng hạn gói cơ bản và gói trả phí. Nhưng không được tin một header do client tự gửi để quyết định tốc độ hoặc quyền lợi. Nếu client tự đặt X-Plan: premium, họ có thể tự cấp cho mình mức ưu tiên cao hơn.

Một thiết kế phù hợp cần có nguồn dữ liệu đáng tin cậy:

1. Xác thực người dùng hoặc API key.
2. Backend hoặc lớp xác thực xác định gói dịch vụ và quyền tải.
3. Nginx nhận một biến/metadata đã được thiết lập bởi thành phần đáng tin cậy.
4. Chính sách rate được chọn từ biến đó.
5. Log ghi nhận chính sách áp dụng để phục vụ kiểm tra và hỗ trợ.

Nginx OSS không tự hiểu ngữ nghĩa gói dịch vụ của ứng dụng. Nếu chưa có luồng xác thực và truyền metadata tin cậy, hãy áp dụng giới hạn theo URI hoặc location thay vì giả lập phân loại người dùng bằng header tùy ý.

### 4.2. Không dùng giá trị biến thiếu kiểm soát

Khi dùng biến trong **limit_rate**, hãy định nghĩa giá trị mặc định rõ ràng và giới hạn tập giá trị có thể nhận. Tránh để dữ liệu đầu vào tùy ý của client trở thành giá trị cấu hình. Một giá trị sai định dạng hoặc không phù hợp có thể làm cấu hình hoạt động sai hoặc tạo ra chính sách không mong muốn.

Sau khi thay đổi map hoặc directive, kiểm tra cú pháp bằng:

~~~bash
sudo nginx -t
~~~

Chỉ reload khi kiểm tra thành công và xác nhận request thử nghiệm đi vào đúng server/location.

## 5. Chọn tốc độ dựa trên năng lực và trải nghiệm

Không có một con số phù hợp cho mọi hệ thống. Một mức giới hạn nên xét đến:

- Băng thông outbound thực tế của máy chủ hoặc cụm.
- Số client dự kiến tải đồng thời.
- Kích thước file và thời gian tải mà người dùng chấp nhận.
- Mức ưu tiên của nội dung, chẳng hạn bản cập nhật khẩn cấp so với bản sao lưu.
- Năng lực đĩa và proxy buffer nếu response được lưu tạm.
- Khả năng kết nối của client ở mạng di động hoặc đường truyền có độ trễ cao.

Ví dụ, nếu một response có giới hạn 200 KiB/s, một file 100 MiB cần ít nhất khoảng 512 giây cho phần dữ liệu bị giới hạn, chưa tính overhead và thời gian mạng. Nếu có nhiều request cùng tải, tổng băng thông có thể tăng theo số response đồng thời.

### 5.1. Ước lượng số lượt tải đồng thời

Giả sử một máy chủ dành khoảng 20 MiB/s cho nhóm tải xuống. Nếu mỗi response bị giới hạn ở 200 KiB/s, phép chia đơn giản cho ra khoảng 100 response cùng truyền ở tốc độ mục tiêu:

~~~text
20 MiB/s ÷ 200 KiB/s ≈ 100 response
~~~

Đây chỉ là ước lượng ban đầu. Thực tế còn có overhead giao thức, tải khác trên máy, tốc độ client, hiệu quả buffering và biến động mạng. Nếu 100 response cùng đạt mức tối đa, nhóm tải xuống có thể dùng gần hết ngân sách 20 MiB/s. Cần chừa headroom cho traffic khác và kiểm chứng bằng số liệu vận hành.

Nếu đặt thêm **limit_conn** với giới hạn 2 request tải đồng thời cho mỗi khóa client, một client dùng đúng khóa đó có thể có tối đa hai response bị giới hạn ở 200 KiB/s mỗi response. Mức cộng dồn xấp xỉ 400 KiB/s trong điều kiện cả hai response đều truyền liên tục. Đây không phải quota byte chính xác theo tài khoản hoặc theo ngày.

### 5.2. Giới hạn tốc độ và thời gian tải

Giới hạn quá thấp có thể khiến tải file kéo dài, làm người dùng hủy request hoặc gặp timeout ở proxy, CDN hay client. Hãy tính thời gian dự kiến cho file lớn, so sánh với timeout và chính sách resume. Với tải rất dài, cân nhắc hỗ trợ Range request và khả năng tiếp tục tải sau khi mất kết nối.

Không đặt timeout ngắn hơn thời gian tải dự kiến nếu muốn client tải file lớn qua một response liên tục. Cũng không nên tăng timeout vô hạn; hãy xác định vòng đời kết nối, cơ chế retry/resume và tài nguyên được giữ trong suốt request.

## 6. Theo dõi hiệu quả giới hạn băng thông

### 6.1. Ghi byte đã gửi và thời gian request

Có thể ghi kích thước body gửi tới client và thời gian xử lý request:

~~~nginx
log_format download_audit
    '$time_iso8601 '
    'status=$status '
    'uri="$uri" '
    'body_bytes=$body_bytes_sent '
    'request_time=$request_time '
    'remote_addr=$remote_addr';

access_log /var/log/nginx/download_audit.log download_audit;
~~~

Các trường hữu ích:

- **$body_bytes_sent**: số byte body response đã gửi tới client, không tính response header.
- **$request_time**: thời gian từ khi Nginx đọc byte đầu tiên của request tới khi ghi log sau khi hoàn tất gửi response.
- **$status**: status code của response.
- **$uri**: URI đã chuẩn hóa, thường hữu ích hơn việc ghi toàn bộ query string nếu query có thể chứa dữ liệu nhạy cảm.

Có thể dùng log aggregation để xem phân bố kích thước file, thời gian tải, số request hoàn tất và nhóm client. Không nên lấy phép chia $body_bytes_sent cho $request_time làm phép đo chính xác tuyệt đối của tốc độ truyền được giới hạn: request time có thể bao gồm thời gian xử lý, chờ upstream và các yếu tố khác. Dùng số liệu mạng và phép đo phía client để xác nhận throughput thực tế.

### 6.2. Quan sát từ client

Dùng curl để đo một lần tải thử:

~~~bash
curl -L -o /dev/null \
  -w 'status=%{http_code} size=%{size_download} speed=%{speed_download}B/s total=%{time_total}s\n' \
  https://files.example.com/downloads/archive.zip
~~~

Các trường cho biết status, số byte tải, tốc độ trung bình và tổng thời gian theo góc nhìn client. Hãy thử file đủ lớn để phần dữ liệu sau limit_rate_after chiếm phần đáng kể của response. Nếu file quá nhỏ, client có thể hoàn tất trước khi giới hạn bắt đầu.

Khi thử nghiệm, ghi nhận cả tốc độ trung bình lẫn tốc độ trong từng khoảng thời gian nếu công cụ hỗ trợ. Một phép đo ngắn có thể bị ảnh hưởng bởi phần dữ liệu đầu không bị giới hạn, cache phía client, mạng và thời gian khởi tạo kết nối.

### 6.3. Thử nhiều request đồng thời

Thực hiện các kịch bản trên staging:

1. Một client tải một file lớn để kiểm tra tốc độ của một response.
2. Một client tải nhiều file song song để quan sát mức cộng dồn giữa các request.
3. Nhiều client tải cùng lúc để xem tổng outbound bandwidth.
4. Tải một file nhỏ hơn limit_rate_after để xác nhận phần response ngắn không bị điều tiết như file lớn.
5. Tải file qua reverse proxy để so sánh buffering bật và tắt.

Theo dõi CPU, RAM, network throughput, disk I/O, dung lượng proxy temp file, số kết nối upstream và status code. Khi tốc độ client thấp hơn cấu hình, nguyên nhân có thể là mạng client hoặc backend chậm; không phải lúc nào cũng do Nginx đang áp giới hạn.

## 7. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| limit_rate giới hạn tổng băng thông của một IP | Giới hạn áp dụng cho từng request; nhiều request có thể cộng dồn |
| limit_rate giới hạn số request/giây | Đây là giới hạn tốc độ gửi response body; dùng limit_req cho tốc độ request |
| limit_rate_after là burst của rate limit | Đây là số byte đầu response được gửi trước khi áp dụng limit_rate |
| limit_rate kiểm soát tốc độ upload | Nó điều tiết dữ liệu response gửi từ Nginx tới client |
| limit_conn và limit_rate là cùng một cơ chế | limit_conn đếm request đang hoạt động; limit_rate giới hạn tốc độ truyền của mỗi response |
| Một mức limit_rate bảo đảm client nhận đúng tốc độ đó | Đây là mức trần điều tiết; mạng, client và backend có thể làm tốc độ thực tế thấp hơn |
| Đặt limit_rate trong location là đủ để giới hạn toàn cụm | Mỗi Nginx instance và mỗi request có phạm vi riêng; cần cơ chế tập trung nếu cần quota toàn cụm |

### 7.1. Giới hạn tốc độ không thay thế quota dữ liệu

Nếu yêu cầu nghiệp vụ là mỗi tài khoản chỉ được tải 10 GiB mỗi ngày, **limit_rate** không thể tự đếm tổng byte theo ngày và khóa tài khoản khi vượt quota. Cần hệ thống xác thực, ghi nhận dung lượng và quản lý quota ở tầng ứng dụng hoặc dịch vụ chuyên trách.

Tương tự, nếu yêu cầu là tổng outbound của cả máy không vượt 100 MiB/s, giới hạn từng response không đảm bảo tổng đó. Nhiều request và nhiều người dùng vẫn có thể cộng dồn vượt mức. Hãy dùng traffic shaping ở hệ điều hành, thiết bị mạng, nền tảng cloud hoặc CDN để quản lý trần băng thông tổng thể.

## 8. Bài thực hành: điều tiết tải file lớn

**Tình huống:** Nginx phục vụ các gói cài đặt và file sao lưu. Nhóm vận hành muốn cho phép 1 MiB đầu được gửi nhanh, sau đó giới hạn mỗi response tải xuống ở 250 KiB/s. Nhóm cũng muốn quan sát ảnh hưởng khi một client tải nhiều file cùng lúc.

**Thực hiện:**

1. Chuẩn bị một file thử nghiệm lớn hơn nhiều so với 1 MiB và đặt tại thư mục mà Nginx có quyền đọc.
2. Tạo location /downloads/ ánh xạ tới thư mục file.
3. Cấu hình **limit_rate_after 1m** và **limit_rate 250k**.
4. Kiểm tra cú pháp bằng **nginx -t**, reload và xác nhận URL trả đúng file.
5. Dùng curl đo một lượt tải đơn; ghi kích thước, tốc độ trung bình và thời gian.
6. Tải cùng lúc nhiều file từ một client để quan sát tốc độ cộng dồn theo request.
7. Thử một file nhỏ hơn 1 MiB và xác nhận nó có thể hoàn tất trước khi phần giới hạn bắt đầu.
8. Nếu file được phục vụ qua upstream, thử lại với proxy buffering bật; quan sát network, đĩa tạm và thời gian backend giữ kết nối.
9. Ghi log, so sánh tốc độ thực tế và điều chỉnh giới hạn theo ngân sách băng thông.

Ví dụ cấu hình:

~~~nginx
server {
    listen 443 ssl;
    server_name files.example.com;

    location /downloads/ {
        alias /srv/downloads/;
        limit_rate_after 1m;
        limit_rate 250k;
    }
}
~~~

Nếu yêu cầu bổ sung là tối đa hai lượt tải đồng thời cho mỗi IP, có thể khai báo **limit_conn_zone** ở khối **http** và áp dụng **limit_conn** trong location. Hãy nhớ rằng giới hạn theo IP có thể ảnh hưởng người dùng dùng chung NAT, còn nhiều instance Nginx không chia sẻ trạng thái với nhau.

**Tiêu chí hoàn thành:**

- Giải thích được limit_rate tính theo byte/giây và áp dụng theo request.
- Giải thích được limit_rate_after tác động lên phần đầu response.
- Chứng minh được nhiều request đồng thời có thể cộng dồn băng thông.
- Phân biệt được giới hạn response với giới hạn request rate, concurrency và upload.
- Kiểm tra được tốc độ từ client và log của Nginx.
- Có nhận xét về ảnh hưởng của proxy buffering và ngân sách băng thông.

## 9. Câu hỏi tự kiểm tra

1. Nếu một response được giới hạn ở 200 KiB/s, client mở bốn request tải song song thì tổng tốc độ có thể là bao nhiêu trong điều kiện lý tưởng?
2. Vì sao limit_rate không tạo ra quota băng thông tổng hợp theo tài khoản?
3. limit_rate_after 1m có ý nghĩa gì với một file chỉ có 700 KiB?
4. Khi proxy_buffering bật, Nginx có thể xử lý response upstream và truyền tới client như thế nào?
5. Vì sao một client tải chậm có thể làm backend giữ tài nguyên lâu hơn khi proxy_buffering tắt?
6. Khi nào nên kết hợp limit_rate với limit_conn?
7. Cần dùng loại cơ chế nào nếu yêu cầu là giới hạn tổng outbound bandwidth của cả máy chủ?

Giới hạn băng thông tải xuống là công cụ điều tiết response, giúp phân bổ đường truyền và giảm tác động của các lượt tải lớn. Hãy xác định rõ muốn giới hạn từng response, từng client hay toàn bộ hệ thống; chọn directive đúng phạm vi, thử với nhiều request đồng thời và đo từ cả Nginx lẫn client trước khi áp dụng rộng rãi.
