# Chọn một nhánh Flask, Django hoặc FastAPI theo yêu cầu ứng dụng, kinh nghiệm nhóm và môi trường triển khai

> **Trọng tâm bài học:** Chọn một nhánh web bằng yêu cầu sản phẩm, năng lực bảo trì của nhóm và bằng chứng triển khai, không bằng độ phổ biến của framework. **Nguyên tắc cốt lõi:** Lọc ràng buộc cứng trước khi so sánh ưu tiên, rồi kiểm chứng rủi ro lớn nhất bằng một lát cắt đại diện trước khi cam kết vận hành.

## Mục tiêu học tập

- Chuyển mô tả sản phẩm thành ràng buộc cứng và tiêu chí ưu tiên có thể kiểm chứng.
- Phân biệt phạm vi của Flask, Django và FastAPI, đồng thời liệt kê các thành phần cần tích hợp thêm cho từng phương án.
- Kiểm tra lựa chọn với kỹ năng của nhóm và khả năng triển khai WSGI hoặc ASGI.
- Tính và giải thích điểm lựa chọn có trọng số, không để điểm cao bù cho điều kiện bắt buộc chưa đạt.
- Chốt một nhánh chính bằng bản ghi quyết định và thiết kế thử nghiệm kỹ thuật có điều kiện đạt, thất bại và xem xét lại rõ ràng.

Một ứng dụng Python có thể bắt đầu từ công cụ dòng lệnh rồi cần thêm giao diện web, hoặc được thiết kế ngay từ đầu để cung cấp API. Framework web giúp xử lý phần giao tiếp HTTP, nhưng lựa chọn đó còn ảnh hưởng cách tổ chức mã, kiểm thử, quản lý dữ liệu và phát hành ứng dụng. Vì vậy, câu hỏi cần trả lời không phải là “framework nào tốt nhất?”, mà là **“với yêu cầu và nguồn lực hiện tại, nhánh nào đưa ứng dụng vào vận hành với ít rủi ro nhất?”**.

Trong chương Lựa chọn framework web của module `PYTHON_APPLICATION_DEVELOPMENT`, kết quả cần đạt là một quyết định có thể giải thích và kiểm chứng, không phải bảng xếp hạng chung cho mọi dự án.

Bạn nên biết hàm, module, môi trường ảo Python và ý nghĩa cơ bản của HTTP request/response. Bài này không yêu cầu cài cả ba framework, không xây ba ứng dụng song song và không coi việc đổi framework là cách chữa mặc định cho mọi vấn đề hiệu năng.

## 1. Viết rõ bài toán trước khi xem framework

### 1.1. Mô tả một luồng sử dụng hoàn chỉnh

Cụm từ “làm một trang web quản lý” chưa đủ để chọn công nghệ. Hãy mô tả ai gửi yêu cầu, dữ liệu nào thay đổi và kết quả nào chứng minh tác vụ đã hoàn tất.

Ví dụ giả định:

> Nhân viên đăng nhập, tạo phiếu bảo trì cho một thiết bị và tra cứu tiến độ. Quản lý phân công người xử lý. Hệ thống ghi lịch sử thay đổi, gửi thông báo sau khi lưu thành công và cung cấp một số dữ liệu cho ứng dụng di động.

Từ mô tả này xuất hiện các đầu việc khác nhau: giao diện nhập liệu, xác thực người dùng, phân quyền, lưu dữ liệu quan hệ, giao dịch, thông báo và API. Nếu chỉ nhìn thấy chữ “API” ở cuối câu rồi quyết định ngay, nhóm có thể bỏ sót phần lớn công việc.

### 1.2. Lập phiếu yêu cầu ngắn

| Nhóm thông tin | Câu hỏi cần có câu trả lời | Bằng chứng nên thu thập |
|---|---|---|
| Người sử dụng | Trình duyệt, ứng dụng di động, hệ thống đối tác hay cả ba? | Một luồng sử dụng đại diện cho mỗi loại client |
| Giao diện | Máy chủ tạo HTML hay frontend riêng gọi JSON? Có trang quản trị nội bộ không? | Phác thảo màn hình và hợp đồng API dự kiến |
| Dữ liệu | Quan hệ giữa các thực thể, ràng buộc và giao dịch quan trọng là gì? | Mô hình dữ liệu nhỏ và một thao tác ghi nhiều bảng |
| Danh tính, quyền | Ai được xem hoặc thay đổi bản ghi nào? Đăng nhập sẵn có hay phải xây mới? | Ma trận vai trò và trường hợp bị từ chối |
| Đặc tính xử lý | Chủ yếu chờ mạng, truy vấn cơ sở dữ liệu hay tính toán CPU? | Phác họa đường đi của một request |
| Công việc dài | Việc nào cần tiếp tục dù tiến trình web khởi động lại? | Danh sách tác vụ cùng yêu cầu thử lại, chống trùng |
| Đội ngũ | Ai từng đưa stack tương tự vào production, ai sẽ bảo trì? | Kinh nghiệm cụ thể, không chỉ số năm viết Python |
| Triển khai | Nền tảng cho chạy loại tiến trình và server nào? | Cấu hình hoặc thử nghiệm trên môi trường đích |
| Giới hạn dự án | Ngày bàn giao, ngân sách, tài nguyên và phạm vi bản đầu tiên? | Các giới hạn đã thống nhất với người phụ trách |

Tách các tiêu chí thành hai loại:

- **Ràng buộc cứng:** không đáp ứng thì phương án chưa khả thi. Ví dụ, nền tảng hiện tại chỉ cho chạy ứng dụng WSGI và dự án không được thay nền tảng.
- **Ưu tiên:** có thể đánh đổi. Ví dụ, nhóm muốn giảm mã kiểm tra dữ liệu API nhưng chấp nhận viết thêm nếu đổi lại có sẵn giao diện quản trị phù hợp.

Không biến một sở thích thành ràng buộc cứng. “Tôi thích cú pháp ngắn” khác với “đơn vị vận hành không hỗ trợ tiến trình ASGI”. Cũng không chấm một tiêu chí chưa biết là đã đáp ứng; hãy đánh dấu cần kiểm chứng.

## 2. Hiểu đúng phần việc mỗi nhánh cung cấp

### 2.1. Flask: lõi gọn, nhóm chủ động ghép các thành phần

Flask là microframework: “micro” nói về lõi đơn giản và khả năng mở rộng, không giới hạn ứng dụng vào một file. Flask không tích hợp sẵn tầng trừu tượng cơ sở dữ liệu hay kiểm tra form; nhóm có thể bổ sung thư viện và extension. Flask tích hợp Jinja cho template. [Thiết kế của Flask](https://flask.palletsprojects.com/en/stable/design/).

Từ đặc điểm đó, có thể cân nhắc Flask khi phạm vi web tương đối tập trung hoặc nhóm đã có các thành phần dùng chung. Ví dụ, nhóm chỉ cần thêm một giao diện tra cứu và vài endpoint vào dịch vụ Python có sẵn, trong khi truy cập dữ liệu và xác thực đã được chuẩn hóa.

Chi phí cần nhìn thấy là **trách nhiệm lựa chọn và kết nối**. Cần người chịu trách nhiệm về cấu trúc ứng dụng, quản lý phiên cơ sở dữ liệu, migration, kiểm tra đầu vào, xác thực và quy ước trả lỗi. Một ứng dụng Flask với nhiều tính năng vẫn có thể hợp lý, nhưng phải đánh giá cả stack đã ghép, không chỉ phần lõi.

### 2.2. Django: nhiều thành phần phối hợp theo quy ước chung

Django cung cấp ORM để mô tả và truy cập dữ liệu, cơ chế migration, URL routing, view, template và giao diện admin dựa trên model. Admin hữu ích cho công việc quản trị dữ liệu nội bộ. [Tổng quan Django](https://docs.djangoproject.com/en/5.2/intro/overview/).

Hệ thống xác thực của Django có người dùng, nhóm và quyền. Dù dùng thành phần có sẵn, nhóm vẫn phải thiết kế và kiểm tra quyền nghiệp vụ, chẳng hạn nhân viên chỉ được đọc phiếu thuộc đơn vị mình. Có tài khoản đăng nhập không đồng nghĩa có quyền trên mọi bản ghi. [Xác thực và phân quyền trong Django](https://docs.djangoproject.com/en/5.2/topics/auth/default/).

Django đáng cân nhắc khi nhiều đầu việc của sản phẩm khớp với các thành phần này. Đổi lại, người học cần nắm cấu trúc project/app, settings và các quy ước của framework. Đừng mặc định admin là giao diện cuối cùng cho khách hàng: quy trình nhập liệu hoặc phê duyệt đặc thù vẫn có thể cần màn hình riêng.

### 2.3. FastAPI: tổ chức API quanh kiểu dữ liệu và hợp đồng HTTP

FastAPI hỗ trợ khai báo dữ liệu bằng type hints và Pydantic, sinh mô tả OpenAPI và tài liệu tương tác, đồng thời có cơ chế dependency injection. Những khả năng đó hữu ích khi nhiều client cần dùng chung một hợp đồng API rõ ràng. [Các tính năng của FastAPI](https://fastapi.tiangolo.com/features/).

FastAPI không bắt buộc một cơ sở dữ liệu hay ORM cụ thể. Nhóm có thể tích hợp thư viện truy cập dữ liệu phù hợp; việc lựa chọn ORM, thiết kế vòng đời session và quản lý migration vẫn cần được giải quyết trong kiến trúc ứng dụng. [Tích hợp cơ sở dữ liệu với FastAPI](https://fastapi.tiangolo.com/tutorial/sql-databases/).

Vì vậy, FastAPI đáng cân nhắc cho sản phẩm lấy API làm trọng tâm, nhất là khi frontend hoặc ứng dụng di động được phát triển riêng. Tuy nhiên, schema hợp lệ chỉ chứng minh dữ liệu phù hợp quy tắc khai báo. Nó không tự chứng minh người gọi được phép thực hiện hành động, số dư đủ để thanh toán hoặc thao tác không vi phạm quy tắc nghiệp vụ.

### 2.4. So sánh theo phần việc phải hoàn thành

Bảng sau là cách diễn giải để lựa chọn trong dự án, không phải bảng xếp hạng chất lượng:

| Điều dự án ưu tiên | Flask | Django | FastAPI |
|---|---|---|---|
| Tự lựa chọn các thành phần | Thuận lợi nếu nhóm có tiêu chuẩn ghép stack rõ | Cần xem quy ước sẵn có có khớp yêu cầu không | Linh hoạt ở tầng dữ liệu và dịch vụ đi kèm |
| CRUD dữ liệu và quản trị nội bộ | Tính cả công tích hợp và làm màn hình | Nên khảo sát sớm mức tận dụng được model/admin | Tính cả công làm hoặc tích hợp công cụ quản trị |
| Hợp đồng API cho nhiều client | Cần thống nhất cách mô tả và kiểm tra API | Cần xác định lớp API sử dụng thêm | Là điểm xuất phát đáng xem xét |
| Nhóm có stack đã vận hành ổn định | Lợi thế nếu stack đó là Flask | Lợi thế nếu stack đó là Django | Lợi thế nếu stack đó là FastAPI |
| Nhiều thư viện I/O đồng bộ hiện hữu | Đánh giá đường chạy WSGI quen thuộc | Đánh giá đường chạy đồng bộ và phần tích hợp | Vẫn có thể tích hợp, nhưng phải hiểu ranh giới sync/async |

Đừng dùng các lối tắt “Flask chỉ cho dự án nhỏ”, “Django không viết API được” hoặc “FastAPI chỉ cần cho máy học”. Cùng một framework có thể xuất hiện trong nhiều loại sản phẩm; khác biệt có ý nghĩa là tổng phần việc và rủi ro còn lại của chính nhóm bạn.

## 3. Kiểm tra sự phù hợp với mô hình thực thi và nơi triển khai

### 3.1. Framework, server ứng dụng và nền tảng là ba lớp khác nhau

Một đường đi triển khai thường có dạng:

```mermaid
flowchart LR
    C["Client"] --> P["Cổng vào HTTPS hoặc reverse proxy"]
    P --> S["Server ứng dụng WSGI hoặc ASGI"]
    S --> A["Ứng dụng Flask, Django hoặc FastAPI"]
    A --> D["Cơ sở dữ liệu"]
    A --> E["Dịch vụ ngoài"]
    A --> Q["Hàng đợi tác vụ nếu cần"]
```

Đừng lấy việc chạy được server phát triển trên laptop làm bằng chứng triển khai thành công. Cần biết nền tảng sẽ nạp ứng dụng như thế nào, tiến trình nào phục vụ request và ai quản lý khởi động lại.

- **Flask:** là ứng dụng WSGI. Production cần server WSGI hoặc nền tảng hosting phù hợp; server phát triển không dành cho production. [Triển khai Flask](https://flask.palletsprojects.com/en/stable/deploying/).
- **Django:** hỗ trợ cả WSGI lẫn ASGI. `runserver` là server phát triển, không phải phương án production. [Triển khai Django](https://docs.djangoproject.com/en/5.2/howto/deployment/).
- **FastAPI:** triển khai theo ASGI, thường qua server như Uvicorn. Ngoài server, còn phải giải quyết HTTPS, khởi động, khởi động lại và tài nguyên cho các tiến trình. [Các khái niệm triển khai FastAPI](https://fastapi.tiangolo.com/deployment/concepts/).

Nếu nền tảng chỉ hỗ trợ WSGI theo cấu hình được cấp, hãy đánh giá Flask và Django ở chế độ WSGI trước. Không chốt FastAPI rồi để việc xin hạ tầng ASGI đến cuối dự án. Các adapter có thể tồn tại, nhưng không nên coi một adapter chưa thử nghiệm là bằng chứng đáp ứng mọi đặc tính cần có.

Nếu bắt buộc có kết nối WebSocket, cần xác minh cả framework, thư viện bổ sung nếu có, server, proxy và giới hạn kết nối của nền tảng. Việc một ứng dụng có điểm vào ASGI không tự chứng minh toàn bộ stack đã cung cấp tính năng thời gian thực mong muốn.

### 3.2. `async def` không phải công tắc tăng tốc

Phân biệt ba tình huống:

| Loại công việc | Ví dụ | Điều cần đánh giá khi chọn nhánh |
|---|---|---|
| Chờ I/O | Gọi dịch vụ ngoài, chờ cơ sở dữ liệu | Thư viện có API bất đồng bộ không, cách giới hạn kết nối và timeout |
| Tính toán CPU | Biến đổi dữ liệu lớn, tạo báo cáo nặng | Thời gian CPU, bộ nhớ và khả năng tách tiến trình hoặc tác vụ |
| Công việc cần độ bền | Xử lý đơn đã tiếp nhận, gửi thông báo cần thử lại | Cơ chế lưu công việc, retry và chống xử lý trùng |

Trong Flask chạy theo mô hình WSGI, một async view vẫn chiếm một worker trong chu kỳ request/response. Async có thể giúp thực hiện các I/O đồng thời bên trong view, nhưng không tự làm tăng số request được xử lý đồng thời theo cách thường bị suy diễn. [Async trong Flask](https://flask.palletsprojects.com/en/stable/async-await/).

Django có async view và có thể có đường xử lý bất đồng bộ dưới ASGI; middleware đồng bộ và các thành phần khác trong đường đi có thể làm thay đổi lợi ích đó. Phải đọc giới hạn của đúng phiên bản, đặc biệt khi phối hợp ORM và giao dịch. [Hỗ trợ async của Django](https://docs.djangoproject.com/en/5.2/topics/async/).

Trong FastAPI, route và dependency viết bằng `def` được framework chạy trong thread pool. Một hàm tiện ích đồng bộ do bạn gọi trực tiếp bên trong `async def` không tự được chuyển sang thread pool; nếu nó chặn, nó có thể chặn event loop. Chọn `async def` khi đường đi dùng I/O có thể `await`, không chỉ vì tên framework. [Quy tắc sync/async của FastAPI](https://fastapi.tiangolo.com/async/).

Với tác vụ nặng hoặc cần tiếp tục sau khi tiến trình web chết, hãy đưa thiết kế tác vụ nền vào quyết định kiến trúc. Đừng đánh đồng “trả HTTP sớm rồi chạy một hàm” với hệ thống công việc có lưu trạng thái và thử lại. Dù chọn nhánh nào, cần xác định khi nào công việc đã được tiếp nhận bền vững và client tra cứu kết quả bằng cách nào.

### 3.3. Kiểm tra gói triển khai, không chỉ một endpoint

Trước khi chốt nhánh, cần chứng minh các điểm sau trên môi trường gần production:

1. Phiên bản Python, framework, thư viện dữ liệu và server tương thích với nhau.
2. Có điểm vào ứng dụng rõ ràng, cài được phụ thuộc từ một môi trường sạch và biết cách khóa phiên bản.
3. Cấu hình môi trường và bí mật không bị gắn cứng trong mã hoặc đưa vào log.
4. Có đường kết nối đến cơ sở dữ liệu; migration được chạy theo một bước phát hành có kiểm soát.
5. Static file, file người dùng tải lên và dữ liệu cần giữ lại có nơi lưu phù hợp.
6. Có cách thu log, kiểm tra tình trạng, khởi động lại và quay về bản ứng dụng trước khi cần.

Nếu tăng số worker, cần đo cả RAM và số kết nối cơ sở dữ liệu. Nhiều tiến trình thường có bộ nhớ riêng; không thể giả định một biến toàn cục là kho trạng thái dùng chung. [Tiến trình và bộ nhớ khi triển khai](https://fastapi.tiangolo.com/deployment/concepts/).

## 4. Đưa kinh nghiệm nhóm vào quyết định một cách thực chất

“Nhóm biết Python” chưa trả lời được nhóm có thể vận hành stack nào. Một người từng viết vài route khác với người từng xử lý lỗi migration, phát hành bản sửa hoặc điều tra một request bị treo.

Hãy hỏi từng thành viên về các công việc cụ thể:

- Có thể giải thích một request đi từ route tới tầng nghiệp vụ và dữ liệu không?
- Có thể viết test cho trường hợp bị từ chối quyền, lỗi dữ liệu và rollback giao dịch không?
- Có thể kiểm tra log, tìm cấu hình sai và khởi động ứng dụng bằng server production không?
- Có thể nâng cấp phụ thuộc và sửa mã dùng API đã thay đổi không?
- Ai tiếp quản nếu người thiết kế stack nghỉ hoặc chuyển dự án?

Nếu chỉ một thành viên hiểu async nhưng nhiều thành viên phải bảo trì các tích hợp đồng bộ, cần đưa thời gian học và review vào kế hoạch. Ngược lại, nếu nhóm đã có skeleton FastAPI, CI và quy trình deploy ASGI đã kiểm chứng, không nên bỏ qua lợi thế đó chỉ vì dự án có ít endpoint.

Có thể ước lượng công sức bằng các gói việc thay vì số dòng mã:

```text
Công sức thực tế = học và thống nhất quy ước
                + phát triển tính năng
                + tích hợp các thành phần
                + kiểm thử và khắc phục lỗi
                + phát hành, giám sát và bảo trì
```

Đây là khung suy nghĩ, không phải công thức dự đoán chính xác. Hãy ghi từng gói việc cùng người chịu trách nhiệm. Một thư viện có sẵn nhưng chưa ai biết cấu hình và cập nhật vẫn là công việc của dự án.

Nếu sản phẩm đang có mã nghiệp vụ dùng trong CLI, nên giữ các quy tắc nghiệp vụ có thể gọi được độc lập với HTTP. Route/view đóng vai trò nhận đầu vào, gọi nghiệp vụ và chuyển kết quả thành response. Cách tách này giúp kiểm thử và giảm chi phí thay đổi giao diện; nó không loại bỏ chi phí đổi framework, vì xác thực, middleware, ORM và triển khai vẫn có thể phụ thuộc sâu vào stack.

## 5. Quy trình chốt một nhánh có thể giải thích được

### 5.1. Lọc phương án không khả thi trước

Làm theo thứ tự:

1. Ghi ràng buộc cứng và yêu cầu bắt buộc của phiên bản đầu tiên.
2. Với mỗi ứng viên, đánh dấu “đáp ứng”, “cần kiểm chứng” hoặc “chưa đáp ứng”.
3. Với mục cần kiểm chứng, thiết kế một thử nghiệm có điều kiện đạt rõ ràng.
4. Chỉ chấm điểm các phương án đã qua ràng buộc cứng.
5. Chọn một nhánh chính; ghi phương án còn lại và lý do chưa chọn.

Ví dụ, nếu chưa biết nền tảng có cho mở tiến trình ASGI không, kết quả đúng là “chưa xác minh được điều kiện triển khai của FastAPI”, không phải “FastAPI được 3/5 điểm triển khai”. Điểm trung bình không bù được điều kiện không chạy nổi trên môi trường đích.

### 5.2. Chấm điểm theo ưu tiên riêng của ứng dụng

Giả sử một ứng dụng quản lý thiết bị cần nhiều màn hình quản trị, có API cho di động nhưng không cần WebSocket. Nhóm có kinh nghiệm Django production; môi trường container hỗ trợ cả WSGI và ASGI. Sau khảo sát ban đầu, cả ba ứng viên đều qua các ràng buộc cứng.

Bảng dưới đây là **đánh giá giả định của nhóm trong tình huống này**, không phải điểm số khách quan của framework. Thang điểm 1 là phù hợp thấp, 5 là phù hợp cao.

| Tiêu chí | Trọng số | Flask | Django | FastAPI |
|---|---:|---:|---:|---:|
| Khớp nhu cầu quản trị và dữ liệu nghiệp vụ | 30 | 3 | 5 | 3 |
| Thuận lợi cho hợp đồng API | 20 | 3 | 3 | 5 |
| Kinh nghiệm hiện có của nhóm | 25 | 4 | 5 | 2 |
| Phù hợp môi trường triển khai | 15 | 5 | 5 | 5 |
| Công sức bảo trì dự kiến | 10 | 3 | 4 | 3 |
| Tổng trọng số | 100 | | | |

Công thức:

```text
Điểm quy đổi = tổng(trọng số × điểm phù hợp) / tổng trọng số

Flask   = (30×3 + 20×3 + 25×4 + 15×5 + 10×3) / 100 = 3,55
Django  = (30×5 + 20×3 + 25×5 + 15×5 + 10×4) / 100 = 4,50
FastAPI = (30×3 + 20×5 + 25×2 + 15×5 + 10×3) / 100 = 3,45
```

Kết luận trong bối cảnh giả định: **chọn nhánh Django**. API là quan trọng nhưng không phải toàn bộ sản phẩm; khả năng tận dụng quản trị dữ liệu và kinh nghiệm của nhóm có trọng lượng lớn hơn.

Để bảng điểm có giá trị, mỗi điểm cần một câu giải thích hoặc bằng chứng. Chẳng hạn, “kinh nghiệm Django 5/5” phải dựa trên việc nhóm đã triển khai và bảo trì sản phẩm tương tự. Nếu điểm chỉ phản ánh cảm tình, phép tính làm quyết định trông chính xác hơn chứ không làm nó đáng tin hơn.

Khi hai phương án sát nhau, đừng thêm hàng loạt tiêu chí để đẩy phương án mình thích lên đầu. Hãy xác định điều chưa chắc chắn nhất, rồi kiểm chứng điều đó. Nếu thay đổi nhỏ ở trọng số làm kết quả đảo ngược, cần thừa nhận quyết định còn nhạy với giả định.

### 5.3. Ghi quyết định và giới hạn của nó

Có thể dùng bản ghi ngắn sau:

```text
Quyết định: chọn Django cho phiên bản đầu của hệ thống quản lý thiết bị.

Bối cảnh:
- Giao diện quản trị dữ liệu là phần lớn phạm vi ban đầu.
- Có API cho ứng dụng di động; chưa có nhu cầu WebSocket.
- Nhóm đã vận hành Django, có CI và quy trình migration.
- Nền tảng hỗ trợ server WSGI hoặc ASGI.

Lý do:
- Ưu tiên giảm phần phải ghép và giảm rủi ro bàn giao.
- Kinh nghiệm nhóm phù hợp các tính năng cần phát hành trước.

Đánh đổi chấp nhận:
- Phải thiết kế lớp API và kiểm tra hợp đồng với client.
- Admin không thay thế toàn bộ màn hình nghiệp vụ đặc thù.

Bằng chứng còn cần:
- Một luồng tạo phiếu, kiểm tra quyền và lưu dữ liệu trên staging.
- Kế hoạch migration, log và quay lui ứng dụng.

Điều kiện xem xét lại:
- Xuất hiện yêu cầu bắt buộc chưa có giải pháp đã kiểm chứng;
  hoặc thử nghiệm cho thấy stack không đạt tiêu chí đã thống nhất.
```

Phân biệt “chọn để thử nghiệm” và “đã đủ bằng chứng để triển khai”. Bản ghi trên chưa khẳng định hệ thống đã sẵn sàng production. Điều kiện xem xét lại cũng không phải lệnh tự động viết lại ứng dụng; trước tiên phải tìm nguyên nhân và so sánh chi phí các phương án sửa.

## 6. Ba tình huống minh họa và cách loại phương án

Các tình huống dưới đây độc lập, do bài học giả định để luyện suy luận. Không cộng gộp chúng thành một dự án.

### Tình huống A: đưa một công cụ nội bộ lên web

**Dữ kiện:** Công cụ Python đã có hàm đọc dữ liệu và sinh kết quả tra cứu. Nhóm hai người đã vận hành Flask. Bản đầu chỉ cần giao diện HTML đơn giản, bốn endpoint, tích hợp cơ chế danh tính nội bộ đã có và không cần quản trị dữ liệu mới. Nền tảng hiện tại có đường triển khai WSGI đã được phê duyệt.

**Chọn:** Flask.

**Lập luận:** Phần web có phạm vi tập trung, kinh nghiệm nhóm và hạ tầng sẵn có giúp giảm việc phải học và triển khai mới. Trong tình huống này, bổ sung một stack khác phải có lợi ích cụ thể đủ bù chi phí chuyển đổi.

**Vì sao chưa chọn Django:** Chưa có nhiều nhu cầu tận dụng bộ thành phần quản trị dữ liệu. **Vì sao chưa chọn FastAPI:** Không có yêu cầu API-first đủ mạnh để biện minh cho việc mở thêm đường triển khai.

**Cần xác minh:** cơ chế danh tính nội bộ có kiểm tra quyền đúng không, đầu vào được giới hạn ra sao, và một lần sinh kết quả có quá lâu để chạy trong request không. Nếu tính toán dài, việc cần làm đầu tiên có thể là tách tác vụ, không phải thay Flask.

### Tình huống B: cổng quản lý nghiệp vụ có nhiều vai trò

**Dữ kiện:** Hệ thống có nhân viên, trưởng bộ phận và quản trị viên. Có nhiều bảng dữ liệu liên quan, quy tắc phê duyệt và yêu cầu lưu lịch sử thay đổi. Nhóm quen Django; hạ tầng cho phép triển khai đường chạy đã dùng. API đối tác là một phần nhỏ của bản đầu.

**Chọn:** Django.

**Lập luận:** Nhóm có cơ hội tận dụng các thành phần quản trị và quy ước chung, đồng thời không phải học một stack vận hành mới. Phải dành thời gian cho các quy tắc nghiệp vụ riêng, lịch sử thay đổi và quyền theo phạm vi dữ liệu.

**Vì sao chưa chọn Flask hoặc FastAPI:** Với dữ kiện này, nhóm chưa chứng minh được lợi ích đủ lớn để đổi lấy công tích hợp và bàn giao thêm. Không loại hai framework đó về mặt khả năng; chỉ chưa chọn cho bối cảnh hiện tại.

**Cần xác minh:** tài khoản của bộ phận A không truy cập được bản ghi của bộ phận B; thay đổi trạng thái đúng quy trình; lỗi giữa giao dịch không để lại dữ liệu dở dang. Chỉ kiểm tra “đăng nhập được vào admin” là chưa đủ.

### Tình huống C: API tổng hợp cho ứng dụng di động

**Dữ kiện:** Frontend và ứng dụng di động có nhóm riêng. Backend cung cấp JSON với schema rõ ràng, gọi nhiều dịch vụ ngoài qua thư viện async và cần xử lý timeout từng dịch vụ. Đội backend quen type hints, Pydantic và vận hành ASGI. Không có nhu cầu admin nội bộ trong bản đầu; nền tảng hỗ trợ container và ASGI.

**Chọn:** FastAPI.

**Lập luận:** Hợp đồng API và cách tích hợp I/O phù hợp ưu tiên dự án, đồng thời nhóm có năng lực vận hành tương ứng. Lợi thế cần được kiểm chứng qua một endpoint đại diện, không suy ra từ tên “Fast”.

**Vì sao chưa chọn Flask hoặc Django:** Các lợi thế sẵn có của hai nhánh này chưa nổi trội trong phạm vi được mô tả; chưa có lý do đủ mạnh để thay stack nhóm đang làm chủ.

**Cần xác minh:** giới hạn số lời gọi ra ngoài, timeout, lỗi trả về và tài nguyên khi nhiều client cùng truy cập. Cần xác định thư viện nào còn chặn và việc nào phải tách khỏi request. Số lượng lời gọi đồng thời không được tăng vô hạn chỉ vì có thể dùng `await`.

## 7. Thử nghiệm kỹ thuật nhỏ để kiểm chứng quyết định

Một thử nghiệm tốt tìm câu trả lời cho rủi ro lớn nhất. Không cần viết sản phẩm đầy đủ hoặc dựng cả ba framework để so xem ai in “Hello” nhanh hơn.

### 7.1. Chọn một lát cắt có giá trị

Với hệ thống quản lý thiết bị, lát cắt có thể là:

```text
Nhận yêu cầu tạo phiếu
  -> xác định người gọi
  -> kiểm tra dữ liệu và quyền trên thiết bị
  -> áp dụng quy tắc nghiệp vụ
  -> lưu dữ liệu theo giao dịch
  -> trả mã phiếu cho client
  -> đưa công việc thông báo sang cơ chế phù hợp, nếu cần
```

Lát cắt phải chứa thành phần khó nhất của dự án. Nếu rủi ro chính là danh tính doanh nghiệp, hãy thử tích hợp danh tính. Nếu rủi ro là môi trường chỉ cho phép một kiểu tiến trình, hãy thử triển khai. Một route không dùng dữ liệu không kiểm chứng được ORM, migration hay giao dịch.

### 7.2. Thống nhất tiêu chí đạt trước khi viết thử

| Nhóm kiểm tra | Ví dụ tiêu chí đạt |
|---|---|
| Đường thành công | Người có quyền tạo được phiếu; phản hồi có mã tra cứu; đọc lại thấy dữ liệu đúng |
| Đầu vào lỗi | Thiếu trường bắt buộc hoặc giá trị ngoài miền cho phép bị từ chối theo hợp đồng đã chọn |
| Quyền truy cập | Người không có quyền không đọc hoặc sửa được dữ liệu, kể cả khi biết mã bản ghi |
| Nhất quán dữ liệu | Khi bước ghi thất bại, không tồn tại một phần dữ liệu trái với quy tắc giao dịch |
| Dịch vụ phụ thuộc | Timeout và lỗi ngoài hệ thống được xử lý có giới hạn; không treo request vô hạn |
| Khả năng tái lập | Một thành viên khác tạo môi trường sạch, cài phụ thuộc và chạy được test theo hướng dẫn |
| Triển khai | Staging chạy qua server và cổng vào dự kiến; lấy được log và kiểm tra được khởi động lại |

Mã HTTP, định dạng lỗi và cách xác thực cụ thể phải được thống nhất trong hợp đồng. Không bắt cả ba framework trả đúng một định dạng mặc định mà chưa có lớp chuyển đổi, rồi kết luận framework khác là sai.

Nếu cần đo hiệu năng, hãy dùng dữ liệu và công việc gần thực tế, ghi cấu hình CPU/RAM, số worker, lượng truy cập, tỷ lệ lỗi và độ trễ ở phân vị cần quan tâm. Chẳng hạn p95 là ngưỡng mà khoảng 95% request có độ trễ không vượt quá trong tập đo. Đặt mục tiêu theo yêu cầu sản phẩm trước, không lấy kết quả của một route rỗng làm bảo đảm cho toàn hệ thống.

### 7.3. Giữ phạm vi thử nghiệm nhỏ và kết luận trung thực

Kết thúc thử nghiệm bằng một trong các kết luận:

- **Đủ cơ sở chọn nhánh:** các rủi ro bắt buộc đã được kiểm chứng; phần còn lại có kế hoạch và người phụ trách.
- **Cần một thử nghiệm bổ sung:** chỉ rõ điều chưa biết và vì sao nó có thể thay đổi quyết định.
- **Phương án chưa đáp ứng:** nêu tiêu chí thất bại, bằng chứng và thay đổi cần có nếu muốn tiếp tục.

Không tự nâng kết quả “chạy được trên máy cá nhân” thành “đã sẵn sàng production”. Cũng không tiếp tục kéo dài thử nghiệm chỉ để tránh chốt một lựa chọn đã có đủ bằng chứng.

## 8. Sản phẩm mẫu: hồ sơ chọn nhánh cho hệ thống quản lý thiết bị

### 8.1. Từ dữ kiện đến kết quả có thể tái lập

Dùng đúng tình huống giả định ở mục 5.2: cần quản trị thiết bị và phiếu bảo trì, có API di động, không cần WebSocket; nhóm đã vận hành Django. Container đích hỗ trợ cả WSGI và ASGI. Đầu vào gồm năm trọng số `30, 20, 25, 15, 10`, điểm từng ứng viên và kết quả kiểm tra ràng buộc triển khai. Trong mẫu, cả ba được đánh dấu `pass` theo giả định của đề, **không phải kết quả đo trên một hạ tầng có thật**.

Sản phẩm đầu ra là một hồ sơ quyết định gồm bảng điểm tái lập bằng Python, bản ghi chọn Django để thử nghiệm và điều kiện nghiệm thu lát cắt. Đây là công cụ hỗ trợ lựa chọn, không phải backend hoàn chỉnh hay công cụ tự chứng nhận production. Lưu mã sau thành `choose_framework.py`; chương trình chỉ dùng thư viện chuẩn, không cần cài cả ba framework.

```python
def choose_framework(weights, scores, deployment):
    if not weights or any(type(w) is not int or w <= 0 for w in weights):
        raise ValueError("Trọng số phải là các số nguyên dương.")
    if not scores or set(scores) != set(deployment):
        raise ValueError("Mỗi ứng viên phải có điểm và trạng thái triển khai.")

    for name, values in scores.items():
        if len(values) != len(weights) or any(
            type(value) is not int or not 1 <= value <= 5 for value in values
        ):
            raise ValueError(f"Điểm của {name} phải đủ tiêu chí và thuộc 1..5.")
        if deployment[name] not in {"pass", "fail", "unknown"}:
            raise ValueError(f"Trạng thái triển khai không hợp lệ: {name}.")

    unknown = sorted(name for name in scores if deployment[name] == "unknown")
    if unknown:
        raise ValueError("Cần xác minh triển khai trước: " + ", ".join(unknown))

    totals = [
        (sum(w * value for w, value in zip(weights, values)), name)
        for name, values in scores.items()
        if deployment[name] == "pass"
    ]
    if not totals:
        raise ValueError("Không có ứng viên vượt ràng buộc cứng.")
    totals.sort(key=lambda item: (-item[0], item[1]))
    tied = len(totals) > 1 and totals[0][0] == totals[1][0]
    winner = None if tied else totals[0][1]
    ranking = [(name, total / sum(weights)) for total, name in totals]
    return winner, ranking


if __name__ == "__main__":
    weights = [30, 20, 25, 15, 10]
    scores = {
        "Flask": [3, 3, 4, 5, 3],
        "Django": [5, 3, 5, 5, 4],
        "FastAPI": [3, 5, 2, 5, 3],
    }
    deployment = {"Flask": "pass", "Django": "pass", "FastAPI": "pass"}
    try:
        winner, ranking = choose_framework(weights, scores, deployment)
    except ValueError as error:
        raise SystemExit(str(error))
    for name, score in ranking:
        print(f"{name}: {score:.2f}")
    if winner is None:
        print("Chưa chốt: đồng điểm, cần kiểm chứng rủi ro phân biệt.")
    else:
        print(f"Chọn để thử nghiệm: {winner}")
```

Chạy bằng `python choose_framework.py` trong môi trường Python của bạn. Với đầu vào trên, đầu ra dự kiến là:

```text
Django: 4.50
Flask: 3.55
FastAPI: 3.45
Chọn để thử nghiệm: Django
```

Bốn điểm thiết kế cần chú ý:

1. **Cửa kiểm tra đứng trước xếp hạng.** `fail` loại ứng viên khỏi bảng kết quả; `unknown` dừng việc chốt để bổ sung bằng chứng. Mẫu chọn cách thận trọng: không âm thầm coi ứng viên chưa khảo sát là đã thua.
2. **Điểm số có dữ liệu đi kèm.** Thứ tự năm điểm phải khớp năm tiêu chí ở mục 5.2; kiểm tra số lượng và miền điểm ngăn nhập thiếu hoặc dùng thang 10 lẫn thang 5. Chương trình không kiểm chứng được tính trung thực của bằng chứng do người chấm cung cấp.
3. **So tổng nguyên trước khi định dạng.** Các ứng viên dùng cùng trọng số; so tổng tích số nguyên đủ xác định đồng điểm mà không phụ thuộc cách làm tròn khi in hai chữ số thập phân. Thứ tự tên chỉ làm bảng ổn định, không phá hòa để chọn người thắng.
4. **Tách phép tính khỏi quyết định vận hành.** Hàm thuần cho phép kiểm tra đầu vào khác; dòng kết luận chỉ là chọn nhánh để làm thử. Danh tính, quyền, giao dịch và đường triển khai vẫn cần bằng chứng riêng.

**Ngoại lệ để tự kiểm chứng:** Đổi `deployment["Django"]` thành `"unknown"` thì chương trình dừng với thông báo cần xác minh, không in kết luận Flask thắng. Nếu cả ba là `"fail"`, chương trình báo không có ứng viên khả thi; cần thay đổi ràng buộc hoặc tìm phương án khác. Nếu cho Flask cùng bộ điểm với Django và cả ba vẫn `pass`, hai ứng viên đầu đồng điểm nên chương trình không tự chọn theo thứ tự chữ cái. Đây là các ca kiểm tra đề xuất, không phải biên bản đã chạy trên máy học viên.

### 8.2. Bản ghi quyết định hoàn chỉnh cho vòng thử nghiệm

| Trường | Nội dung của hồ sơ mẫu |
|---|---|
| Mã và trạng thái | ADR-WEB-01; chấp thuận chọn nhánh để thử nghiệm, chưa chấp thuận phát hành production |
| Chủ sở hữu | Trưởng nhóm backend chịu trách nhiệm tổng hợp bằng chứng; người phụ trách vận hành kiểm tra staging |
| Quyết định | Dùng Django cho lát cắt tạo và tra cứu phiếu bảo trì; giữ nghiệp vụ độc lập với view khi có thể |
| Căn cứ | Nhu cầu quản trị/dữ liệu có trọng số cao; nhóm đã vận hành Django; hạ tầng phù hợp theo dữ kiện giả định; điểm 4,50 là cao nhất trong bảng hiện tại |
| Phương án chưa chọn | Flask cần thêm công tích hợp quản trị trong bối cảnh này; FastAPI có lợi thế hợp đồng API nhưng không bù phần kinh nghiệm và quản trị ở phạm vi bản đầu |
| Đánh đổi | Phải thiết kế lớp API, kiểm thử hợp đồng với client và viết màn hình riêng cho quy trình không khớp admin |
| Việc còn mở | Backend chứng minh quyền theo đơn vị và giao dịch; vận hành kiểm tra cài từ môi trường sạch, server, log và khởi động lại; nhóm thống nhất cơ chế thông báo bền vững nếu cần retry |
| Điều kiện xem xét lại | Lát cắt không đạt điều kiện bắt buộc; giả định triển khai không đúng; hoặc phạm vi đổi sang yêu cầu chưa có giải pháp được kiểm chứng |

Luồng nghiệm thu đi từ nhân viên đã xác thực gửi yêu cầu tạo phiếu, qua kiểm tra quyền trên thiết bị và giao dịch ghi dữ liệu, tới mã tra cứu rồi đọc lại phiếu. Các điều kiện tối thiểu cho hồ sơ này:

| Given | When | Then cần kiểm chứng |
|---|---|---|
| Nhân viên thuộc đơn vị A, thiết bị thuộc A, dữ liệu hợp lệ | Gửi yêu cầu tạo phiếu và đọc lại theo mã | Phiếu được lưu đúng một lần cho yêu cầu này, gắn đúng người/thiết bị và đọc được nội dung đã lưu |
| Nhân viên A biết mã thiết bị hoặc phiếu của đơn vị B | Yêu cầu tạo hoặc đọc bằng mã đó | Bị từ chối theo hợp đồng đã chọn; không tạo phiếu trái quyền và không lộ nội dung của B |
| Thao tác tạo phiếu và ghi lịch sử nằm trong một giao dịch | Bước ghi lịch sử thất bại có kiểm soát trong test | Cả thao tác rollback, không để lại phiếu thiếu lịch sử |
| Cấu hình, phụ thuộc và server staging đã được khai báo | Thành viên khác cài môi trường sạch rồi khởi động lại tiến trình | Chạy được test và luồng đại diện qua cổng vào dự kiến; dữ liệu đã lưu còn tồn tại, có log nhưng không lộ bí mật |

Nếu yêu cầu thành công lần đầu nhưng gửi lại do mất mạng, điều kiện “đúng một lần cho yêu cầu này” chưa chứng minh chống trùng giữa nhiều request. Khi nghiệp vụ cần chống trùng, phải bổ sung khóa idempotency hoặc ràng buộc nghiệp vụ và test gửi lại trước khi tuyên bố đạt. Hồ sơ chỉ chuyển sang đủ cơ sở triển khai khi các bằng chứng được thu thập thật, không vì bảng điểm hay ADR đã được điền đủ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chọn FastAPI chỉ vì sản phẩm có một API | Đồng nhất một giao diện với toàn bộ phạm vi; bỏ sót admin, quyền và chi phí tích hợp | Liệt kê luồng người dùng và các thành phần cần có; so tổng stack thay vì chỉ so route JSON |
| Cho điểm cao để bù việc nền tảng chưa hỗ trợ ASGI | Trộn ràng buộc bắt buộc với ưu tiên; phương án thắng nhưng không triển khai được | Lọc cứng trước: `unknown` → thử khởi động trên môi trường đích; `fail` → chưa đưa vào chấm điểm |
| Đổi hàm CPU nặng hoặc lời gọi đồng bộ chặn thành `async def` rồi kỳ vọng hết chậm | Nhầm cú pháp với song song và không xác định nút thắt; có thể chặn event loop | Đo CPU/I/O trước; dùng I/O hỗ trợ `await`, ranh giới thread phù hợp cho I/O đồng bộ, hoặc tách tiến trình/tác vụ cho CPU nặng |
| Coi Django admin hoặc schema FastAPI là đã có đủ quyền nghiệp vụ | Nhầm công cụ có sẵn với quy tắc phạm vi dữ liệu; có nguy cơ đọc/sửa bản ghi của đơn vị khác | Viết ma trận vai trò và test người A truy cập bản ghi B, không chỉ test đăng nhập hoặc dữ liệu hợp lệ |
| Thử mỗi endpoint rỗng bằng server phát triển rồi chốt production | Chưa thử dữ liệu, giao dịch, phụ thuộc và server thật; đánh giá sai độ trễ và khả năng phát hành | Chạy lát cắt đại diện với database, trường hợp lỗi, cấu hình và server dự kiến trên staging |
| Gửi việc quan trọng vào một hàm nền trong tiến trình web rồi coi là chắc chắn hoàn thành | Không có lưu công việc hay retry; restart có thể làm mất việc đã hứa với client | Chọn cơ chế lưu bền công việc, quy tắc retry/chống trùng và test khôi phục sau restart trước khi xác nhận đảm bảo đó |
| Đổi framework vì một người thích công nghệ mới, không ghi người bảo trì | Bỏ qua thời gian học và bàn giao; đội vận hành phụ thuộc một cá nhân | Ghi từng gói việc, người chính/người thay thế và buổi tái lập từ môi trường sạch trong hồ sơ quyết định |

## Bài thực hành

### Đề bài

Với mỗi ca 1–3, hãy chọn **một nhánh chính**, nêu hai lý do, một đánh đổi và một kiểm chứng có điều kiện đạt. Ca 4 yêu cầu chẩn đoán trước khi quyết định; ca 5 tổng hợp thành hồ sơ lựa chọn. Các ca độc lập với nhau, không cộng gộp dữ kiện.

**Ca 1.** Nhóm đã có ứng dụng Django và quy trình phát hành ổn định. Cần thêm API cho ba màn hình di động; phần quản trị và cơ sở dữ liệu hiện tại vẫn giữ nguyên. Không có yêu cầu mới về kết nối thời gian thực.

**Ca 2.** Nhóm quen Flask, nhận một công cụ Python thuần đã có test. Cần thêm biểu mẫu nhập tham số và trang trả kết quả; người dùng nội bộ qua cơ chế danh tính có sẵn. Môi trường đích chỉ hỗ trợ WSGI. Chưa biết thời gian tính toán tối đa của công cụ.

**Ca 3.** Một dịch vụ mới chỉ cung cấp JSON cho các client độc lập. Nhóm đã làm chủ FastAPI và ASGI. Cần schema và tài liệu API thống nhất, tích hợp nhiều dịch vụ qua thư viện async; chưa có nhu cầu quản trị dữ liệu. Nền tảng hỗ trợ ASGI.

**Ca 4.** Một ứng dụng đang phản hồi chậm khi tạo báo cáo tính toán CPU kéo dài. Có đề xuất đổi toàn bộ framework và đổi tất cả hàm thành `async def` để giải quyết. Chưa có số đo chi tiết.

Đầu ra ca 4: kết luận có nên cam kết đổi framework ngay không, ba số đo cần thu thập, một hướng xử lý nếu xác nhận CPU là nút thắt và điều kiện để kiểm tra lại kết quả.

**Ca 5.** Một nhóm khác làm cổng quản lý thiết bị, cần admin và API di động, đã quen Django, không cần WebSocket. Họ dùng cùng trọng số và điểm ở mục 5.2 nhưng **chưa xác minh** quyền chạy tiến trình ASGI trên hạ tầng; Flask/Django qua WSGI đã được xác nhận khả thi. Đầu ra: viết bản ghi quyết định tối đa một trang gồm trạng thái, nhánh đề xuất, hai lý do, đánh đổi, người chịu trách nhiệm theo vai trò và hai điều kiện nghiệm thu thành công/ngoại lệ. Nêu bước cần làm với FastAPI trước khi coi bảng điểm là so sánh đầy đủ. Không tự đổi “chưa xác minh” thành “không hỗ trợ”.

Khi áp dụng quy trình vào ứng dụng bạn đang học hoặc xây dựng, hãy viết bản ghi quyết định tương tự. Không biết một thông tin thì ghi “chưa xác minh” và cách kiểm chứng, thay vì tự điền giả định thành sự thật.

<details>
<summary>Đáp án gợi ý cho 5 ca thực hành</summary>

**Ca 1:** Điểm xuất phát hợp lý là giữ nhánh Django và thiết kế lớp API trên hệ thống hiện có. Hai lý do là tái sử dụng nghiệp vụ/dữ liệu và giữ quy trình phát hành đã ổn định. Đánh đổi là cần công việc riêng cho hợp đồng và kiểm thử API. Kiểm chứng một luồng di động gồm xác thực và quyền trên bản ghi: người hợp lệ đọc được dữ liệu của mình, người khác không đọc được cùng bản ghi bằng cách thay mã. Có API mới chưa đủ để biện minh cho việc tách thêm một dịch vụ hoặc framework.

**Ca 2:** Chọn Flask để tận dụng kinh nghiệm nhóm và môi trường WSGI. Đánh đổi là nhóm chịu trách nhiệm phần kiểm tra đầu vào và tích hợp theo yêu cầu cụ thể. Phải đo thời gian và tài nguyên của công cụ, xác định giới hạn đầu vào; nếu một lần tính toán quá dài, cần thiết kế tác vụ ngoài request thay vì để người dùng chờ vô hạn. Trước phép đo, thống nhất ngân sách thời gian/RAM và kích thước đầu vào được hỗ trợ; chỉ coi đạt khi tải đại diện nằm trong giới hạn đó và đầu vào vượt giới hạn bị từ chối có kiểm soát. Đề chưa cho ngân sách nên không tự khẳng định một con số đã đạt.

**Ca 3:** Chọn FastAPI dựa trên trọng tâm API và stack mà nhóm đã làm chủ. Đánh đổi là các thành phần dữ liệu, phân quyền nghiệp vụ và công việc nền nếu phát sinh vẫn cần thiết kế. Kiểm chứng endpoint có lời gọi async thực, timeout và hành vi lỗi theo hợp đồng: giả lập một dịch vụ phụ thuộc không trả lời; endpoint phải kết thúc trong hạn đã cấu hình, trả lỗi đúng hợp đồng và không sinh vô hạn lời gọi lại. Không suy ra mức tải chịu được nếu chưa đo.

**Ca 4:** Chưa có căn cứ đổi framework. Trước hết đo đường tạo báo cáo để xác nhận nút thắt: thời gian/CPU tiêu thụ của bước tính toán, thời gian/số lượng truy vấn và độ trễ request theo kích thước đầu vào ở cùng mức tải. Nếu CPU là nút thắt đã xác nhận, xem xét tối ưu, tạo báo cáo theo tác vụ hoặc tách tài nguyên tính toán. `async def` không tự làm phép tính CPU nhẹ hơn. Đo lại cùng dữ liệu, cấu hình và tải trước/sau sửa, đối chiếu ngân sách độ trễ/tài nguyên đã thống nhất; nếu tách tác vụ thì kiểm tra cả tiếp nhận, tra cứu kết quả và khôi phục khi worker dừng. Quyết định thay framework chỉ nên được xem xét khi có bằng chứng về giới hạn liên quan và chi phí chuyển đổi hợp lý.

**Ca 5:** Trạng thái phù hợp là “đề xuất Django cho thử nghiệm, còn điều kiện chưa xác minh”, không phải “đã chốt mọi so sánh”. Hai lý do là phù hợp nhu cầu quản trị và tận dụng kinh nghiệm nhóm; điểm 4,50 chỉ bổ trợ lập luận. Đánh đổi là phải thiết kế API và quyền nghiệp vụ. Trưởng nhóm backend chịu trách nhiệm lát cắt: nhân viên có quyền tạo/đọc được phiếu; nhân viên khác đơn vị bị từ chối và không làm phát sinh dữ liệu. Người phụ trách vận hành xác minh đường chạy và khả năng triển khai ASGI cho FastAPI, rồi cập nhật trạng thái `pass` hoặc `fail` bằng bằng chứng. Không gán điểm để che `unknown`. Nếu theo đúng công cụ mẫu, trạng thái này dừng việc xếp hạng đầy đủ; vẫn có thể ghi nhánh đề xuất để khảo sát nhưng không gọi đó là kết quả chốt của chương trình.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “microframework” không đồng nghĩa Flask chỉ dùng cho ứng dụng một file?
2. Django admin và hệ thống xác thực có sẵn chưa giải quyết những phần nào của quyền nghiệp vụ và giao diện sản phẩm?
3. Schema đầu vào của FastAPI hợp lệ có chứng minh một giao dịch được phép thực hiện không? Vì sao?
4. Một nền tảng nhận ứng dụng ASGI đã đủ chứng minh yêu cầu WebSocket chạy được đầu-cuối chưa?
5. Vì sao một công việc chạy sau khi trả HTTP chưa chắc là công việc được tiếp nhận bền vững?
6. Nếu thay đổi nhỏ trọng số làm đổi nhánh đứng đầu, nên kết luận gì về quyết định và bước tiếp theo?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. “Micro” mô tả lõi gọn và cách mở rộng, không giới hạn cấu trúc mã. Ứng dụng vẫn có thể tách module và lớp nghiệp vụ; nhóm phải chịu trách nhiệm quy ước tích hợp nhất quán.
2. Có sẵn người dùng/nhóm/quyền không tự đặt đúng giới hạn theo đơn vị, chủ sở hữu hoặc trạng thái phiếu. Admin phục vụ quản trị nội bộ, còn luồng phê duyệt hay màn hình khách hàng có thể cần thiết kế riêng và test từ chối quyền.
3. Không. Schema kiểm tra hình dạng và các ràng buộc dữ liệu đã khai báo; quyền người gọi, trạng thái nghiệp vụ và tính nhất quán khi ghi dữ liệu vẫn phải được kiểm tra ở các lớp phù hợp.
4. Chưa. Phải xác minh chức năng của framework hoặc thư viện thêm, server, proxy và giới hạn kết nối; một điểm vào ASGI không thay thế kiểm thử kết nối và hành vi ngắt/kết nối lại trên stack đích.
5. Việc đó có thể chỉ nằm trong bộ nhớ tiến trình web và mất khi tiến trình chết. Yêu cầu bền vững đòi hỏi xác định nơi lưu trạng thái công việc, thời điểm xác nhận tiếp nhận, retry và chống trùng theo nghiệp vụ.
6. Quyết định nhạy với giả định chứ chưa có người thắng chắc chắn. Ghi rõ độ nhạy, tìm tiêu chí có bằng chứng yếu nhưng ảnh hưởng lớn và làm thử nghiệm phân biệt; không thêm trọng số tùy tiện để bảo vệ phương án ưa thích.

</details>

## Checklist trước khi xuất bản

Checklist này nghiệm thu **hồ sơ lựa chọn nhánh**, không thay thế toàn bộ checklist an toàn của một ứng dụng production.

- [ ] Có phạm vi bản đầu, ít nhất một luồng người dùng đầu-cuối và loại client rõ ràng.
- [ ] Ràng buộc cứng tách khỏi ưu tiên; từng ứng viên có bằng chứng `pass`, `fail` hoặc việc cần xác minh, không để trạng thái mơ hồ thành điểm số.
- [ ] Đã liệt kê phần có sẵn và phần phải tích hợp thêm: dữ liệu/migration, danh tính/quyền, API, admin và tác vụ nền nếu có.
- [ ] Trọng số, thang điểm và phép tính nhất quán; ghi được bằng chứng cho điểm và cách xử lý đồng điểm hoặc kết quả nhạy trọng số.
- [ ] Có một nhánh chính hoặc nhánh đề xuất kèm trạng thái chưa chốt; ghi lý do chưa chọn các phương án còn lại, không tuyên bố framework nào luôn tốt nhất.
- [ ] Mô tả được đường request qua cổng vào, server và ứng dụng; xác minh WSGI/ASGI, WebSocket nếu cần và khả năng chạy trên môi trường đích.
- [ ] Có người chịu trách nhiệm bảo trì, người thay thế và bước cài/test từ môi trường sạch với phụ thuộc được khóa phù hợp.
- [ ] Lát cắt thử nghiệm có điều kiện đạt cho đường thành công, dữ liệu sai, truy cập trái quyền và rollback khi ghi thất bại.
- [ ] I/O, công việc CPU và tác vụ cần độ bền đã được phân loại; có kế hoạch timeout, giới hạn tài nguyên và retry/chống trùng khi nghiệp vụ yêu cầu.
- [ ] Hồ sơ chỉ rõ bằng chứng đã có, việc còn mở, chủ sở hữu và điều kiện xem xét lại; không dùng server phát triển hay kết quả endpoint rỗng để chứng nhận production.

## 9. Kết thúc lựa chọn bằng một quyết định có chủ sở hữu

Trước khi đi sâu vào nhánh Flask, Django hoặc FastAPI, bạn cần có:

- Một mô tả phạm vi bản đầu tiên và các ràng buộc cứng đã xác nhận.
- Một nhánh chính, lý do chọn và lý do chưa chọn hai nhánh còn lại.
- Danh sách thành phần phải tích hợp thêm, người phụ trách và rủi ro chưa đóng.
- Bằng chứng từ một lát cắt đại diện trên môi trường gần production.
- Bản ghi đánh đổi và điều kiện xem xét lại, không phải lời hứa rằng framework sẽ giải quyết mọi nhu cầu tương lai.

Nguyên tắc xuyên suốt là **chọn theo ứng dụng, đội ngũ và đường triển khai cùng lúc**. Khi các yếu tố đó phù hợp, nhóm có thể dành thời gian cho dữ liệu, nghiệp vụ, kiểm thử và phát hành thay vì liên tục thay bộ khung của ứng dụng.

## Tài liệu tham khảo

Các tài liệu Django dưới đây cố định theo phiên bản 5.2 để đối chiếu nội dung; dự án dùng phiên bản khác phải chọn đúng nhánh tài liệu tương ứng. Các trang `stable` hoặc tài liệu không gắn phiên bản có thể thay đổi theo lần phát hành.

1. [Flask — Design Decisions](https://flask.palletsprojects.com/en/stable/design/): Tra cứu triết lý lõi gọn, khả năng mở rộng và đối tượng ứng dụng để xác định phần việc nhóm phải tự ghép.
2. [Flask — Deploying to Production](https://flask.palletsprojects.com/en/stable/deploying/): Tra cứu vai trò WSGI server, nền tảng hosting và lý do không dùng server phát triển cho production.
3. [Django 5.2 — Django at a glance](https://docs.djangoproject.com/en/5.2/intro/overview/): Tra cứu các thành phần ORM, migration, view, template và admin khi đánh giá mức tận dụng cho sản phẩm.
4. [Django 5.2 — How to deploy Django](https://docs.djangoproject.com/en/5.2/howto/deployment/): Tra cứu đường triển khai WSGI/ASGI và các bước cấu hình liên quan trước khi chọn hạ tầng.
5. [FastAPI — Features](https://fastapi.tiangolo.com/features/): Tra cứu schema, OpenAPI, tài liệu tương tác và dependency injection để đánh giá yêu cầu API-first.
6. [FastAPI — Concurrency and async / await](https://fastapi.tiangolo.com/async/): Tra cứu ranh giới `def`/`async def`, thread pool và sự khác nhau giữa chờ I/O với xử lý CPU.
