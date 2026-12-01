# Phân biệt shell form với exec form trong Dockerfile

Trong chương **Viết Dockerfile và cấu hình khởi chạy ứng dụng**, shell form và exec form là hai cách khai báo lệnh cho các chỉ thị RUN, CMD và ENTRYPOINT. Cú pháp nhìn gần giống nhau nhưng cách Docker thực thi khác nhau: shell form chạy lệnh thông qua một shell, còn exec form gọi trực tiếp chương trình với danh sách đối số đã khai báo.

Sự khác biệt này ảnh hưởng đến việc mở rộng biến môi trường, sử dụng pipe và redirect, truyền tham số khi khởi chạy container, nhận tín hiệu dừng và quản lý tiến trình PID 1. Với **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, nắm vững hai dạng này giúp xây dựng image có thể tái tạo, khởi chạy ứng dụng đúng cách và quản lý vòng đời container an toàn.

## 1. Hai dạng cú pháp trong Dockerfile

Shell form viết lệnh dưới dạng chuỗi thông thường:

~~~dockerfile
RUN apt-get update
CMD echo "Application started"
ENTRYPOINT java -jar /app/app.jar
~~~

Docker thực thi shell form thông qua shell mặc định. Trên Linux, mặc định thường là **/bin/sh -c**; trên Windows, shell mặc định thường là **cmd /S /C**. Có thể thay đổi shell mặc định bằng chỉ thị SHELL.

Exec form viết lệnh dưới dạng JSON array, trong đó phần tử đầu tiên là executable và các phần tử tiếp theo là đối số:

~~~dockerfile
RUN ["apt-get", "update"]
CMD ["java", "-jar", "/app/app.jar"]
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Docker gọi executable trực tiếp, không tự khởi chạy shell. Vì vậy, các chức năng của shell như mở rộng biến, pipe, redirect, command substitution và globbing không tự động có hiệu lực trong exec form.

| Đặc điểm | Shell form | Exec form |
|---|---|---|
| Cú pháp | Chuỗi lệnh | JSON array |
| Cách chạy | Qua shell mặc định | Gọi executable trực tiếp |
| Shell expansion | Có, nếu shell hỗ trợ | Không tự động |
| Pipe và redirect | Dùng trực tiếp | Cần gọi shell tường minh nếu cần |
| Truyền tín hiệu | Shell có thể trở thành tiến trình chính và không chuyển tiếp signal như mong muốn | Chương trình được gọi trực tiếp và thường trở thành tiến trình chính |
| Đối số runtime | Phụ thuộc chỉ thị và shell | Có quy tắc ghép CMD/ENTRYPOINT rõ ràng |
| Phù hợp | Lệnh build cần cú pháp shell hoặc wrapper ngắn | Chạy ứng dụng chính và khai báo tham số rõ ràng |

Cả hai dạng đều hợp lệ. Lựa chọn phụ thuộc vào chỉ thị đang dùng và hành vi mong muốn.

## 2. Shell form được thực thi như thế nào?

Với shell form, Docker yêu cầu shell chạy chuỗi lệnh. Ví dụ:

~~~dockerfile
CMD echo "Hello from container"
~~~

Trên Linux, hành vi tương đương khái quát với:

~~~bash
/bin/sh -c 'echo "Hello from container"'
~~~

Shell phân tích chuỗi lệnh và thực hiện các chức năng như:

- Mở rộng biến môi trường, ví dụ **$HOME**.
- Chuyển hướng đầu ra bằng **>**, **2>** hoặc **>>**.
- Nối lệnh bằng **&&**, **||** hoặc **;**.
- Dùng pipe bằng **|**.
- Thay thế kết quả lệnh bằng cú pháp command substitution.
- Mở rộng wildcard như **\*.log**, nếu shell hỗ trợ và có file phù hợp.

Ví dụ một lệnh build cần pipe:

~~~dockerfile
RUN find /var/log -type f | sort > /tmp/log-files.txt
~~~

Shell form phù hợp vì lệnh sử dụng pipe và redirect. Nếu viết cùng chuỗi đó trong exec form mà không gọi shell, Docker sẽ không tự phân tích các toán tử shell.

Shell form cũng có thể dùng biến:

~~~dockerfile
ENV APP_HOME=/opt/app
RUN mkdir -p "$APP_HOME"
~~~

Ở đây shell mở rộng biến APP_HOME khi thực thi lệnh RUN. Lưu ý Docker có cơ chế thay thế biến cho một số chỉ thị Dockerfile; điều đó khác với việc shell tự mở rộng biến trong chuỗi lệnh.

## 3. Exec form được thực thi như thế nào?

Exec form biểu diễn lệnh thành executable và từng đối số riêng biệt:

~~~dockerfile
CMD ["java", "-jar", "/app/app.jar"]
~~~

Docker gọi Java trực tiếp với các đối số tương ứng. Không có shell trung gian để phân tích chuỗi. Điều này giúp tránh việc shell diễn giải ký tự đặc biệt hoặc thay đổi cách truyền tham số.

Ví dụ:

~~~dockerfile
CMD ["echo", "Hello from container"]
~~~

Docker gọi chương trình echo và truyền chuỗi còn lại làm đối số. Nếu một đối số chứa dấu cách, nó vẫn là một đối số duy nhất vì JSON array đã xác định ranh giới phần tử.

Exec form phải tuân theo cú pháp JSON:

- Dùng dấu ngoặc vuông để khai báo array.
- Dùng dấu ngoặc kép cho tên executable và mọi chuỗi.
- Dùng dấu phẩy để phân tách các phần tử.
- Escape ký tự đặc biệt theo quy tắc JSON.
- Không viết đối số dạng shell tách rời ngoài array.

Ví dụ đúng:

~~~dockerfile
CMD ["python", "-m", "http.server", "8080"]
~~~

Ví dụ sai:

~~~dockerfile
CMD [python, -m, http.server, 8080]
~~~

Dạng sai không phải JSON hợp lệ vì các chuỗi không được đặt trong dấu ngoặc kép.

## 4. Khác biệt về mở rộng biến và cú pháp shell

Một lỗi thường gặp là kỳ vọng exec form tự mở rộng biến môi trường:

~~~dockerfile
ENV APP_HOME=/opt/app
CMD ["sh", "-c", "echo $APP_HOME"]
~~~

Ví dụ này vẫn mở rộng biến vì lệnh đã gọi shell tường minh bằng **sh -c**. Ngược lại:

~~~dockerfile
ENV APP_HOME=/opt/app
CMD ["echo", "$APP_HOME"]
~~~

Exec form gọi echo trực tiếp. Giá trị **$APP_HOME** được truyền như chuỗi đối số; Docker không tự chạy shell để thay thế nó.

Nếu cần dùng biến môi trường trong exec form, có thể để chính ứng dụng đọc biến, hoặc gọi shell rõ ràng:

~~~dockerfile
CMD ["sh", "-c", "echo \"$APP_HOME\""]
~~~

Trong ví dụ này, shell là một phần của danh sách executable và đối số được khai báo. Người viết chủ động yêu cầu shell diễn giải chuỗi.

Tương tự, pipe và redirect cũng cần shell:

~~~dockerfile
CMD ["sh", "-c", "echo ready > /tmp/status.txt"]
~~~

Nếu viết:

~~~dockerfile
CMD ["echo", "ready", ">", "/tmp/status.txt"]
~~~

thì ký tự **>** chỉ là đối số của echo. Không có file redirect nào được tạo.

Khi cần thực thi một lệnh phức tạp, hãy cân nhắc đưa logic vào script có tên rõ ràng, lưu script trong repository và gọi script bằng exec form. Cách này giúp quy trình dễ review và kiểm thử hơn một chuỗi shell dài nằm trong Dockerfile.

## 5. Shell form và exec form trong RUN

Chỉ thị RUN thực thi lệnh trong giai đoạn build image. Nó không phải lệnh khởi chạy ứng dụng khi container được tạo.

Shell form:

~~~dockerfile
RUN apt-get update && apt-get install -y curl
~~~

Shell xử lý toán tử **&&**. Nếu lệnh apt-get update thất bại, lệnh cài đặt phía sau không chạy và bước build báo lỗi.

Exec form:

~~~dockerfile
RUN ["apt-get", "update"]
~~~

Docker gọi apt-get trực tiếp. Không có shell trung gian, nên không thể viết nhiều lệnh với **&&** trong array theo cách shell form vẫn làm.

Nếu cần nhiều lệnh và vẫn muốn dùng exec form, có thể gọi shell một cách tường minh:

~~~dockerfile
RUN ["/bin/sh", "-c", "apt-get update && apt-get install -y curl"]
~~~

Tuy nhiên, nếu chỉ cần một lệnh đơn giản, exec form có thể làm rõ executable và đối số. Nếu cần pipe, redirect hoặc điều kiện shell, shell form thường ngắn gọn và dễ đọc hơn.

Với image dựa trên Debian hoặc Ubuntu, một mẫu RUN phổ biến là:

~~~dockerfile
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*
~~~

Việc ghép cập nhật package index, cài package và dọn cache trong cùng RUN giúp tránh giữ lại package index trong layer cuối cùng. Đây là vấn đề quản lý image layers và dung lượng, không phải khác biệt về vòng đời PID 1 vì RUN diễn ra trong quá trình build.

## 6. Shell form và exec form trong CMD

CMD xác định lệnh mặc định hoặc các đối số mặc định cho container khi không có lệnh thay thế từ lúc chạy.

### 6.1. CMD shell form

Ví dụ:

~~~dockerfile
CMD echo "Container is running"
~~~

Docker chạy chuỗi qua shell mặc định. Cách này tiện cho lệnh ngắn cần shell expansion hoặc toán tử shell.

Tuy nhiên, khi CMD shell form được dùng làm lệnh chính, shell có thể trở thành PID 1. Ứng dụng được gọi từ shell có thể là tiến trình con. Tín hiệu dừng gửi tới container sẽ được gửi tới tiến trình chính; shell không nhất thiết chuyển tiếp tín hiệu tới ứng dụng con như mong muốn.

### 6.2. CMD exec form

Ví dụ:

~~~dockerfile
CMD ["nginx", "-g", "daemon off;"]
~~~

Docker gọi nginx trực tiếp. Nginx trở thành tiến trình chính trong container và nhận tín hiệu dừng theo cơ chế runtime. Với dịch vụ server, đây thường là cách khai báo rõ ràng hơn.

Một ví dụ cho ứng dụng Java:

~~~dockerfile
CMD ["java", "-jar", "/app/app.jar"]
~~~

Nếu chạy:

~~~bash
docker run my-java-app java -jar /app/app.jar --spring.profiles.active=prod
~~~

Vì image chỉ khai báo CMD mà không có ENTRYPOINT, nội dung sau tên image thay thế toàn bộ CMD mặc định. Do đó, lệnh trên cung cấp lại executable và các đối số đầy đủ. Nếu muốn giữ executable cố định rồi chỉ thay đối số, hãy kết hợp ENTRYPOINT exec form với CMD exec form như phần tiếp theo.

### 6.3. CMD không phải cơ chế chạy nhiều lệnh độc lập

CMD chỉ xác định một lệnh mặc định cho container. Nếu cần chuẩn bị môi trường rồi chạy ứng dụng, hãy dùng script entrypoint hoặc đóng gói bước chuẩn bị vào build. Tránh dùng một chuỗi shell dài trong CMD để làm nhiều công việc không liên quan.

Nếu cần shell form, hãy giữ chuỗi ngắn, kiểm soát lỗi rõ ràng và bảo đảm tiến trình cuối cùng được thay thế bằng exec khi phù hợp.

## 7. Shell form và exec form trong ENTRYPOINT

ENTRYPOINT xác định executable chính mà image được thiết kế để chạy. Nó thường dùng để đóng gói một dịch vụ hoặc một công cụ có mục đích cụ thể.

### 7.1. ENTRYPOINT exec form

Ví dụ:

~~~dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Khi chạy:

~~~bash
docker run catalog-api
~~~

Docker khởi chạy Java với các đối số đã khai báo.

Có thể truyền thêm đối số:

~~~bash
docker run catalog-api --spring.profiles.active=prod
~~~

Các đối số bổ sung được nối vào sau ENTRYPOINT exec form. Ứng dụng nhận chúng như đối số dòng lệnh.

### 7.2. ENTRYPOINT shell form

Ví dụ:

~~~dockerfile
ENTRYPOINT java -jar /app/app.jar
~~~

Docker chạy lệnh thông qua shell mặc định. Shell có thể trở thành PID 1 và Java trở thành tiến trình con. Điều này có thể làm việc nhận và chuyển tiếp SIGTERM không như mong muốn.

Một hệ quả khác là shell form ENTRYPOINT không sử dụng CMD hoặc đối số dòng lệnh của docker run theo cách kết hợp thông thường. Nếu cần kết hợp một executable cố định với đối số mặc định có thể thay đổi, hãy dùng ENTRYPOINT exec form cùng CMD exec form.

### 7.3. Kết hợp ENTRYPOINT và CMD

Mẫu thường dùng:

~~~dockerfile
ENTRYPOINT ["python", "-m", "http.server"]
CMD ["8080"]
~~~

Nếu chạy:

~~~bash
docker run web-server
~~~

lệnh thực thi tương đương:

~~~bash
python -m http.server 8080
~~~

Nếu chạy:

~~~bash
docker run web-server 9000
~~~

CMD mặc định được thay bằng đối số **9000**, tạo lệnh:

~~~bash
python -m http.server 9000
~~~

Quy tắc cần nhớ:

- ENTRYPOINT exec form xác định chương trình chính.
- CMD exec form cung cấp đối số mặc định cho ENTRYPOINT.
- Đối số được truyền sau tên image khi chạy container thay thế CMD mặc định.
- Nếu dùng shell form ENTRYPOINT, không dựa vào CMD hoặc đối số runtime để cấu hình chương trình như mẫu trên.

| Khai báo | Vai trò |
|---|---|
| Chỉ có CMD | Lệnh mặc định của container |
| Chỉ có ENTRYPOINT exec form | Chương trình cố định; có thể nhận đối số khi chạy |
| ENTRYPOINT exec form + CMD exec form | Chương trình cố định cùng đối số mặc định có thể thay thế |
| ENTRYPOINT shell form | Chuỗi chạy qua shell; hạn chế khả năng ghép CMD và đối số runtime |

## 8. Tác động tới tín hiệu và PID 1

Đây là khác biệt quan trọng nhất giữa hai dạng khi khai báo lệnh chạy ứng dụng.

Khi container chạy, tiến trình chính thường có PID 1 trong PID namespace của container. Docker stop gửi tín hiệu dừng tới tiến trình chính, mặc định thường là SIGTERM. Nếu tiến trình không kết thúc trong thời gian chờ, Docker gửi SIGKILL.

Với exec form:

~~~dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Java được gọi trực tiếp làm tiến trình chính. Ứng dụng có thể nhận SIGTERM và thực hiện shutdown hook, đóng kết nối, hoàn tất request đang xử lý và flush dữ liệu.

Với shell form:

~~~dockerfile
ENTRYPOINT java -jar /app/app.jar
~~~

shell được khởi chạy để thực thi chuỗi. Nếu shell vẫn là PID 1 và Java là tiến trình con, tín hiệu gửi tới PID 1 có thể không được chuyển tiếp như ứng dụng mong đợi. Khi hết thời gian chờ, Docker có thể buộc dừng tiến trình bằng SIGKILL.

Điều này không có nghĩa shell form luôn thất bại trong mọi trường hợp. Một số shell hoặc cách viết lệnh có thể thay thế shell bằng tiến trình cuối cùng, nhưng không nên dựa vào tối ưu hóa hoặc hành vi riêng của shell để bảo đảm quản lý tín hiệu. Exec form thể hiện rõ ý định chạy ứng dụng trực tiếp.

## 9. Dùng exec trong entrypoint script

Đôi khi ứng dụng cần script chuẩn bị trước khi khởi chạy: kiểm tra cấu hình, tạo thư mục, chờ một dependency hoặc chuyển đổi tham số. Có thể dùng shell script làm ENTRYPOINT, rồi dùng lệnh exec để thay thế shell bằng ứng dụng.

Ví dụ file entrypoint:

~~~sh
#!/bin/sh
set -eu

echo "Preparing application"

if [ -n "$APP_CONFIG" ]; then
    echo "Using application configuration"
fi

exec "$@"
~~~

Dockerfile:

~~~dockerfile
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["java", "-jar", "/app/app.jar"]
~~~

Khi container chạy, entrypoint script thực hiện phần chuẩn bị. Sau đó **exec "$@"** thay thế shell bằng chương trình và các đối số được cung cấp qua CMD hoặc dòng lệnh runtime. Ứng dụng trở thành tiến trình chính và nhận tín hiệu trực tiếp hơn.

Script phải được lưu với line ending và quyền thực thi phù hợp. Nếu script được tạo trên Windows, cần chú ý line ending CRLF có thể làm shebang không hoạt động như mong đợi trong Linux container. Dùng LF và kiểm tra executable permission khi build.

Không phải mọi script đều cần exec. Nếu script phải tiếp tục giám sát child process hoặc quản lý nhiều tiến trình, nó cần triển khai xử lý tín hiệu, wait và truyền mã thoát rõ ràng. Với container chạy một ứng dụng chính, exec thường là lựa chọn đơn giản.

## 10. Chỉ thị SHELL và môi trường Windows

Chỉ thị SHELL thay đổi shell được sử dụng cho các chỉ thị shell form tiếp theo, gồm RUN, CMD và ENTRYPOINT.

Trên Linux, có thể chọn Bash nếu image có cài Bash:

~~~dockerfile
SHELL ["/bin/bash", "-o", "pipefail", "-c"]

RUN set -euo pipefail \
    && echo "Build started" \
    && printf '%s\n' "Build completed"
~~~

Ở đây shell form của RUN dùng Bash theo cấu hình SHELL. Tùy chọn pipefail giúp pipeline trả lỗi nếu một lệnh trong pipe thất bại, thay vì chỉ dựa vào mã thoát của lệnh cuối.

Trên Windows, shell mặc định thường là cmd. Có thể cấu hình PowerShell cho shell form:

~~~dockerfile
SHELL ["powershell", "-Command"]
RUN Write-Host "Building image"
~~~

Exec form vẫn gọi executable trực tiếp và không tự dùng SHELL để phân tích chuỗi. Nếu cần PowerShell trong exec form, phải khai báo PowerShell như executable và truyền các đối số cần thiết trong JSON array.

SHELL không biến exec form thành shell form. Nó chỉ thay đổi shell được dùng cho các chỉ thị đang ở shell form.

## 11. Chọn dạng phù hợp theo từng chỉ thị

Có thể dùng các quy tắc thực tế sau:

| Tình huống | Cách khai báo nên cân nhắc | Lý do |
|---|---|---|
| RUN một executable và đối số đơn giản | Exec form hoặc shell form | Chọn dạng rõ ràng theo nhu cầu |
| RUN có pipe, redirect hoặc điều kiện shell | Shell form | Shell xử lý cú pháp trực tiếp |
| CMD chạy ứng dụng server | Exec form | Ứng dụng làm tiến trình chính |
| ENTRYPOINT chạy ứng dụng chính | Exec form | Truyền tín hiệu và đối số rõ ràng |
| ENTRYPOINT cần chuẩn bị môi trường | Script + exec | Script chuẩn bị rồi thay thế chính nó bằng ứng dụng |
| ENTRYPOINT cố định và CMD là đối số mặc định | Cả hai dùng exec form | Quy tắc ghép đối số dễ dự đoán |
| Lệnh cần shell expansion khi chạy | Shell form hoặc gọi shell tường minh | Biến và toán tử được shell diễn giải |

Một nguyên tắc hữu ích là chọn cú pháp làm rõ executable và ranh giới đối số. Dùng shell khi thực sự cần tính năng shell; với tiến trình chính của container, ưu tiên exec form hoặc wrapper kết thúc bằng exec.

## 12. Những lỗi thường gặp

**Dùng exec form nhưng mong biến tự mở rộng.** Trong array, chuỗi chứa $HOME được truyền nguyên dạng nếu không có shell hoặc ứng dụng xử lý nó. Hãy gọi shell tường minh hoặc để ứng dụng đọc biến môi trường.

**Dùng pipe trong exec form như thể đang viết shell.** Các ký tự pipe và redirect chỉ là đối số nếu không có shell. Hãy chuyển lệnh sang shell form hoặc gọi shell với tham số phù hợp.

**Dùng shell form ENTRYPOINT rồi mong CMD thay đổi đối số.** Shell form ENTRYPOINT không kết hợp CMD và đối số runtime theo quy tắc thông thường. Dùng ENTRYPOINT và CMD đều ở exec form nếu cần cấu trúc chương trình cố định cùng đối số mặc định.

**Dùng shell form để chạy server rồi bỏ qua tín hiệu dừng.** Shell có thể giữ vai trò PID 1 và không chuyển tiếp SIGTERM tới ứng dụng con. Dùng exec form hoặc script kết thúc bằng exec.

**Viết JSON array không hợp lệ.** Exec form yêu cầu chuỗi có dấu ngoặc kép và escape đúng quy tắc JSON. Kiểm tra dấu phẩy, dấu ngoặc và dấu gạch chéo ngược.

**Đặt nhiều dịch vụ trong một chuỗi CMD dài.** Một container thường nên có một tiến trình chính rõ ràng. Nếu cần nhiều tiến trình, hãy dùng supervisor phù hợp hoặc tách dịch vụ thành các container riêng.

**Cho rằng RUN exec form làm thay đổi cách ứng dụng chạy sau khi container khởi động.** RUN chỉ chạy trong giai đoạn build. CMD và ENTRYPOINT mới xác định lệnh khởi chạy mặc định khi tạo container.

## 13. Bài thực hành: quan sát khác biệt giữa hai dạng

Bài thực hành dùng Alpine để so sánh shell expansion và hành vi của tiến trình chính.

### 13.1. Quan sát mở rộng biến

Chạy shell form:

~~~bash
docker run --rm alpine:3.20 sh -c 'export APP_MODE=training; echo "$APP_MODE"'
~~~

Kết quả in ra giá trị của APP_MODE do shell mở rộng.

Chạy một lệnh exec form trực tiếp:

~~~bash
docker run --rm alpine:3.20 echo '$APP_MODE'
~~~

Lệnh echo nhận chuỗi **$APP_MODE** như một đối số. Docker không tự mở rộng biến trong chuỗi này.

Gọi shell tường minh trong exec form:

~~~bash
docker run --rm alpine:3.20 sh -c 'APP_MODE=training; echo "$APP_MODE"'
~~~

Lúc này shell thực hiện mở rộng biến vì chính lệnh đã yêu cầu chạy sh.

### 13.2. So sánh CMD trong Dockerfile

Tạo một Dockerfile thử nghiệm với shell form:

~~~dockerfile
FROM alpine:3.20
ENV APP_MODE=training
CMD echo "mode=$APP_MODE"
~~~

Build và chạy:

~~~bash
docker build -t form-shell .
docker run --rm form-shell
~~~

Tạo Dockerfile khác dùng exec form:

~~~dockerfile
FROM alpine:3.20
ENV APP_MODE=training
CMD ["echo", "mode=$APP_MODE"]
~~~

Build và chạy:

~~~bash
docker build -t form-exec .
docker run --rm form-exec
~~~

Ở image thứ hai, echo nhận chuỗi chứa biến chưa được shell mở rộng. Có thể sửa thành CMD gọi sh tường minh nếu muốn shell thực hiện việc mở rộng.

### 13.3. Quan sát tín hiệu dừng

Tạo Dockerfile:

~~~dockerfile
FROM alpine:3.20
CMD ["sh", "-c", "trap 'echo received TERM; exit 0' TERM; while :; do sleep 1; done"]
~~~

Build và chạy container:

~~~bash
docker build -t signal-lab .
docker run -d --name signal-lab signal-lab
~~~

Dừng container:

~~~bash
docker stop --time 5 signal-lab
docker logs signal-lab
docker inspect --format '{{.State.ExitCode}}' signal-lab
~~~

Ở ví dụ này, shell được gọi tường minh và làm tiến trình chính. Shell script có trap để xử lý SIGTERM. Quan sát log và exit code để thấy ứng dụng có thể kết thúc có kiểm soát khi nhận tín hiệu.

Thử thay CMD bằng một chương trình chạy trực tiếp ở exec form, hoặc dùng entrypoint script kết thúc bằng exec. So sánh cách tiến trình chính nhận tín hiệu và kết thúc.

Dọn container sau khi quan sát:

~~~bash
docker rm signal-lab
~~~

## 14. Checklist trước khi hoàn thiện Dockerfile

- [ ] Đã xác định chỉ thị đang khai báo là RUN, CMD hay ENTRYPOINT.
- [ ] Đã chọn shell form khi cần shell syntax hoặc exec form khi cần gọi trực tiếp.
- [ ] Exec form là JSON array hợp lệ, dùng dấu ngoặc kép đúng chuẩn.
- [ ] Không kỳ vọng exec form tự mở rộng biến, pipe hoặc redirect.
- [ ] Nếu cần shell trong exec form, đã gọi shell tường minh.
- [ ] Tiến trình chính của container được xác định rõ và có thể nhận tín hiệu dừng.
- [ ] ENTRYPOINT và CMD được kết hợp theo quy tắc đối số mong muốn.
- [ ] Wrapper script dùng exec khi chỉ cần chuẩn bị rồi chạy một ứng dụng chính.
- [ ] Shell mặc định phù hợp với hệ điều hành base image và chỉ thị SHELL nếu có.
- [ ] Đã kiểm tra hành vi start, stop, exit code và log trong môi trường thử nghiệm.

## 15. Kết luận

Shell form yêu cầu shell phân tích và chạy chuỗi lệnh. Nó thuận tiện khi cần biến môi trường, pipe, redirect hoặc điều kiện shell. Exec form gọi executable trực tiếp với các đối số được khai báo rõ ràng, không tự mở rộng cú pháp shell và thường phù hợp hơn cho CMD hoặc ENTRYPOINT chạy ứng dụng chính.

Trong Dockerfile, RUN thực hiện công việc ở giai đoạn build, còn CMD và ENTRYPOINT quyết định cách container khởi chạy. Khi kết hợp ENTRYPOINT exec form với CMD exec form, có thể định nghĩa chương trình cố định và đối số mặc định dễ thay thế. Nếu cần script chuẩn bị môi trường, hãy để script kết thúc bằng exec để ứng dụng trở thành tiến trình chính. Những lựa chọn này giúp container nhận tín hiệu đúng cách, trả exit code đáng tin cậy và có vòng đời dễ vận hành.
