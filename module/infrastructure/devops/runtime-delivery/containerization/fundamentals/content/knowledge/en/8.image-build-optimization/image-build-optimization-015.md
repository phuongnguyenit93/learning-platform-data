# Đo thời gian build và kiểm chứng tối ưu bằng cùng một bộ đầu vào

Một thay đổi trong Dockerfile chỉ thực sự có ích khi có thể đo được tác động của nó trong điều kiện có thể so sánh. Build nhanh hơn trên máy của một kỹ sư chưa đủ để kết luận rằng cách tổ chức layer, cache, build context hoặc multi-stage build đã được tối ưu. Thời gian build chịu ảnh hưởng của image nền, dependency, mạng, cache, builder, tài nguyên máy và trạng thái filesystem. Nếu các yếu tố này khác nhau giữa hai lần đo, kết quả dễ gây hiểu lầm.

Để kiểm chứng một tối ưu, cần giữ ổn định bộ đầu vào và môi trường đo, phân biệt build lạnh với build nóng, lặp lại phép đo, ghi nhận cache hit cùng thời gian từng bước và xác minh image đầu ra vẫn đáp ứng yêu cầu. Cách làm này giúp nhóm quyết định dựa trên dữ liệu thay vì cảm giác.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Đo thời gian build có hệ thống giúp tối ưu quy trình tạo image và duy trì khả năng phát hành lặp lại.

## 1. Cần đo điều gì?

Thời gian build tổng là một chỉ số quan trọng nhưng không giải thích được nguyên nhân nhanh hoặc chậm. Một lần build có thể nhanh vì cache được dùng lại, vì context nhỏ hơn, vì dependency đã có sẵn hoặc vì máy đang ít tải. Cần thu thập thêm chỉ số để hiểu phần nào thực sự được cải thiện.

| Chỉ số | Ý nghĩa | Cách dùng |
|---|---|---|
| Tổng thời gian build | Thời gian từ lúc bắt đầu đến khi lệnh build hoàn tất | So sánh trải nghiệm tổng thể trong cùng điều kiện |
| Thời gian từng bước | Thời gian của COPY, RUN, tải dependency, biên dịch và export | Tìm bước chiếm nhiều thời gian |
| Cache hit/miss | Bước nào được tái sử dụng hoặc phải thực thi lại | Đánh giá hiệu quả cache và phạm vi invalidation |
| Dung lượng build context | Dữ liệu được gửi hoặc chuẩn bị cho builder | Đánh giá tác động của .dockerignore và context |
| Dữ liệu tải xuống | Image nền, package và dependency phải lấy từ mạng | Phân biệt thời gian CPU với thời gian chờ mạng |
| Dung lượng image đầu ra | Kích thước logic hoặc dung lượng lưu trữ được công cụ báo cáo | Đánh giá tác động của multi-stage và dọn file |
| Tài nguyên máy | CPU, RAM, I/O và mức tải hệ thống | Phát hiện phép đo bị ảnh hưởng bởi cạnh tranh tài nguyên |
| Tính đúng của artifact | Kiểm thử, cấu hình, kiến trúc và nội dung image | Bảo đảm tối ưu không làm hỏng sản phẩm |

Không nên dùng một chỉ số duy nhất để tuyên bố tối ưu thành công. Ví dụ, build nóng có thể giảm từ vài phút xuống vài giây nhờ cache nhưng build lạnh vẫn không thay đổi. Đây là cải thiện hữu ích cho vòng lặp phát triển, song không chứng minh pipeline build sạch hoặc builder mới được tối ưu.

## 2. Vì sao phải dùng cùng một bộ đầu vào?

Khi so sánh Dockerfile trước và sau tối ưu, mọi đầu vào không nằm trong thay đổi đang kiểm tra cần được giữ ổn định. Nếu không, không thể biết chênh lệch thời gian đến từ Dockerfile hay từ một yếu tố khác.

Một bộ đầu vào chuẩn nên ghi nhận:

- Cùng source snapshot hoặc commit Git.
- Cùng tập file trong build context, trừ chính thay đổi context đang được đo.
- Cùng image nền được pin bằng digest.
- Cùng phiên bản dependency và lockfile.
- Cùng giá trị build arguments, biến môi trường build và target stage.
- Cùng nền tảng đích, ví dụ linux/amd64 hoặc linux/arm64.
- Cùng phiên bản Docker Engine, Buildx, BuildKit frontend và builder driver.
- Cùng cấu hình cache, secret mount, SSH mount và cache mount.
- Cùng cách export kết quả, ví dụ cùng dùng --load hoặc cùng push đến registry.
- Cùng giới hạn CPU, RAM, dung lượng đĩa và điều kiện mạng.

Ví dụ, nếu bản baseline dùng image nền được tham chiếu bằng tag có thể thay đổi, còn bản tối ưu dùng digest cố định, hai lần build có thể dùng nội dung nền khác nhau. Tương tự, nếu lockfile thay đổi giữa hai lần đo, thời gian cài dependency không còn là phép so sánh công bằng.

### 2.1. Cố định source snapshot

Nên chọn một commit cụ thể làm bộ đầu vào và giữ nguyên commit đó trong toàn bộ phép đo:

~~~bash
git rev-parse HEAD
git status --short
~~~

Ghi nhận commit hash và xác nhận working tree sạch hoặc lưu rõ các thay đổi cục bộ có chủ đích. Nếu cần so sánh hai Dockerfile khác nhau, tạo hai biến thể Dockerfile nhưng dùng cùng source snapshot và cùng các file ứng dụng. Không để một nhánh có thêm thay đổi source không liên quan.

Có thể tạo archive từ một commit để giữ snapshot nhất quán:

~~~bash
git archive --format=tar HEAD -o source-input.tar
~~~

Archive này giúp cố định các file được Git quản lý. Nếu build phụ thuộc file không được Git theo dõi, cần đưa chúng vào bộ đầu vào có kiểm soát hoặc ghi nhận rõ cách cung cấp. Không dùng archive này nếu quy trình build cần file sinh ra ngoài Git mà chưa chuẩn bị chúng.

### 2.2. Pin image nền và dependency

Tag như một phiên bản major/minor có thể được cập nhật theo thời gian. Để so sánh hai cấu hình build, nên dùng image nền cùng digest hoặc cùng một bản đã được pull trước. Dependency ứng dụng nên được khóa bằng lockfile và package quan trọng nên có phiên bản xác định.

Nếu mục tiêu của phép đo là đánh giá tác động của cập nhật image nền hoặc dependency, thay đổi đó chính là biến đang được kiểm tra. Khi ấy phải ghi rõ nó trong báo cáo và không gộp kết quả với phép đo tối ưu Dockerfile thuần túy.

### 2.3. Cùng platform và cùng kiểu output

Build cho một nền tảng và build đa nền tảng có thể có thời gian rất khác nhau. Cross-compilation, QEMU emulation, tải nhiều image nền và tạo nhiều manifest đều ảnh hưởng kết quả. Luôn ghi rõ platform và giữ nguyên nó giữa baseline với candidate.

Tương tự, build chỉ tạo image trong builder, build với --load và build với --push có các công việc cuối khác nhau. Export, nén và truyền lên registry có thể chiếm phần lớn thời gian. Hãy dùng cùng kiểu output hoặc đo riêng giai đoạn export/push.

## 3. Phân biệt build lạnh và build nóng

Cache làm thay đổi mạnh thời gian build. Vì vậy, không nên trộn số liệu build lạnh và build nóng vào cùng một nhóm.

### 3.1. Build lạnh

Build lạnh mô phỏng tình huống builder chưa có cache layer phù hợp cho bộ đầu vào. Các bước cần chạy sẽ được thực thi thay vì lấy kết quả từ cache. Đây là phép đo hữu ích để đánh giá:

- Thời gian cài dependency và biên dịch từ đầu.
- Tác động của việc giảm số file trong context.
- Tác động của multi-stage build và các bước RUN.
- Thời gian tạo artifact khi chưa có layer cache.

Có thể dùng tùy chọn --no-cache để tránh tái sử dụng cache layer trong một lần build:

~~~bash
docker build --no-cache --progress=plain -t example/app:cold .
~~~

Với Buildx:

~~~bash
docker buildx build --no-cache --progress=plain --load -t example/app:cold .
~~~

--no-cache không có nghĩa mọi nguồn dữ liệu đều hoàn toàn mới. Image nền có thể đã có trên máy, package manager hoặc cache mount có thể giữ dữ liệu riêng, và filesystem host vẫn có cache I/O. Nếu cần mô phỏng builder mới hoàn toàn, hãy dùng builder thử nghiệm riêng không có cache được import và xác định rõ trạng thái cache mount. Không xóa cache hoặc dữ liệu builder đang phục vụ workload khác chỉ để tạo phép đo.

### 3.2. Build nóng

Build nóng đo tình huống builder đã có cache từ lần build trước. Đây là trải nghiệm phổ biến trong phát triển hằng ngày và pipeline có cache liên tục.

Quy trình đơn giản:

1. Chạy một lần build để tạo cache.
2. Chạy lại với cùng bộ đầu vào và cùng builder.
3. Ghi nhận thời gian và các bước được đánh dấu dùng cache.
4. Lặp lại để đánh giá độ ổn định.

Nếu toàn bộ bước được cache, lần build sau có thể rất nhanh. Tuy nhiên, đây là số liệu của trạng thái không thay đổi. Nên đo thêm tình huống thay đổi có kiểm soát, ví dụ chỉ source code thay đổi hoặc chỉ lockfile thay đổi, để biết cache được giữ lại đến đâu.

### 3.3. Build có cache một phần

Trong công việc thực tế, một thay đổi thường chỉ làm mất cache từ một bước trở đi. Ví dụ Dockerfile copy lockfile và cài dependency trước khi copy source. Khi source thay đổi, bước cài dependency có thể vẫn được cache; khi lockfile thay đổi, bước cài dependency phải chạy lại.

Nên có ít nhất ba kịch bản:

| Kịch bản | Thay đổi đầu vào | Điều cần đo |
|---|---|---|
| Cold build | Không có cache layer phù hợp | Chi phí build đầy đủ |
| Warm build, không đổi source | Không thay đổi đầu vào | Chi phí của cache hit |
| Incremental build | Chỉ thay đổi một nhóm file được xác định | Phạm vi cache invalidation và thời gian build lại |

Mỗi kịch bản trả lời một câu hỏi khác nhau. Không lấy thời gian warm build của candidate so với cold build của baseline.

## 4. Thiết lập môi trường benchmark

Trước khi đo, cần cố định builder và môi trường chạy. BuildKit có thể chạy qua driver khác nhau; builder local, docker-container và builder từ xa có thể có cấu hình cache, CPU, RAM, mạng và storage khác nhau.

Ghi nhận các thông tin cơ bản:

~~~bash
docker version
docker buildx version
docker buildx ls
docker info
~~~

Trong báo cáo, lưu:

- Phiên bản client, server, Buildx và builder.
- Driver và tên builder được chọn.
- Hệ điều hành, kiến trúc CPU và số CPU được cấp.
- RAM, loại ổ đĩa và filesystem chứa cache.
- Platform build.
- Cấu hình proxy, registry mirror và mạng nếu có ảnh hưởng.
- Trạng thái cache layer, cache mount và image nền.

### 4.1. Dùng cùng một builder

Nếu mục tiêu là so sánh hai Dockerfile, nên dùng cùng builder trong cùng khoảng thời gian và cùng giới hạn tài nguyên. Nếu muốn so sánh hai builder hoặc hai loại máy, đó là một thí nghiệm khác; phải giữ nguyên Dockerfile và bộ đầu vào rồi thay đổi duy nhất builder.

Không chạy đồng thời nhiều benchmark trên cùng builder nếu chúng tranh chấp CPU, I/O hoặc cache. Chạy tuần tự hoặc dùng môi trường được cô lập để tránh một phép đo làm nhiễu phép đo còn lại.

### 4.2. Kiểm soát mạng và image nền

Thời gian tải image nền và dependency có thể biến động theo mạng, registry, mirror và rate limit. Có hai cách đo:

- **Đo build compute:** chuẩn bị sẵn cùng image nền và dependency cần thiết, rồi đo thời gian build trong điều kiện mạng ít ảnh hưởng.
- **Đo pipeline end-to-end:** tính cả pull image nền, tải dependency và push artifact; dùng cùng registry, cùng vùng mạng và cùng chính sách cache.

Hai cách đo không thể thay thế nhau. Nếu mục tiêu là giảm thời gian pipeline phát hành, end-to-end thường quan trọng. Nếu mục tiêu là đánh giá một bước RUN hoặc cấu trúc layer, cần tách ảnh hưởng mạng để thấy chi phí thực thi.

### 4.3. Giữ tài nguyên và tải máy ổn định

Không nên đo baseline khi máy đang nhàn và candidate khi máy đang chạy nhiều workload. Đóng các tác vụ không liên quan hoặc dùng runner chuyên dụng. Nếu CI cấp giới hạn CPU/RAM, dùng cùng giới hạn cho cả hai bản.

Ghi lại nhiệt độ hoặc throttling CPU nếu benchmark trên máy có cơ chế điều chỉnh xung nhịp. Với build lớn, tốc độ đĩa và dung lượng trống cũng có thể ảnh hưởng đáng kể.

## 5. Đo tổng thời gian build

Có thể dùng log BuildKit ở chế độ plain để xem từng bước và thời gian tương ứng:

~~~bash
docker buildx build --progress=plain --load -t example/app:baseline .
~~~

Log chi tiết giúp nhận ra bước nào dùng cache, bước nào chạy thật và bước nào mất nhiều thời gian. Tuy nhiên, log tiến trình không thay thế phép đo tổng thời gian của toàn lệnh.

### 5.1. Đo trên Linux

Trên Linux, GNU time có thể ghi thời gian thực, CPU và mức sử dụng bộ nhớ tối đa:

~~~bash
/usr/bin/time -f 'elapsed=%e user=%U sys=%S max_rss_kb=%M' docker buildx build --progress=plain --load -t example/app:baseline .
~~~

Trong đó:

- elapsed là thời gian thực từ lúc bắt đầu đến khi lệnh kết thúc.
- user là thời gian CPU ở user mode.
- sys là thời gian CPU trong kernel.
- max_rss_kb là mức resident memory tối đa mà tiến trình được đo sử dụng theo báo cáo của time.

Khi dùng GNU time, xác nhận đường dẫn và định dạng tùy chọn có sẵn trên bản phân phối. Một số shell có lệnh time tích hợp với đầu ra khác.

### 5.2. Đo trên Windows PowerShell

Trên Windows PowerShell, có thể dùng Measure-Command để đo thời gian thực:

~~~powershell
$result = Measure-Command {
    docker buildx build --progress=plain --load -t example/app:baseline .
}
$result.TotalSeconds
~~~

Nếu cần lưu log, chuyển output của lệnh build vào file riêng và ghi nhận exit code của lệnh. Không để một build thất bại bị tính như một phép đo thành công chỉ vì Measure-Command vẫn trả về thời gian thực thi.

### 5.3. Ghi lại trạng thái build và digest đầu ra

Với Buildx, có thể yêu cầu builder ghi metadata của kết quả:

~~~bash
docker buildx build --progress=plain --metadata-file build-metadata.json --load -t example/app:baseline .
~~~

Metadata giúp lưu thông tin kết quả build như digest image trong các phiên bản Buildx hỗ trợ. Nó không thay thế đồng hồ đo thời gian tổng. Nên lưu cùng log, exit code, commit hash, cấu hình build và các chỉ số khác để có thể truy vết một lần đo.

## 6. Thiết kế phép đo baseline và candidate

Giả sử nhóm muốn kiểm tra một thay đổi: đưa cài dependency lên trước COPY source để cache dependency được giữ lại khi source thay đổi. Cần tạo hai biến thể Dockerfile:

**Baseline**

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY . .
RUN npm ci --omit=dev
CMD ["node", "src/server.js"]
~~~

**Candidate**

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY src/ ./src/
CMD ["node", "src/server.js"]
~~~

Hai bản cần được kiểm tra với cùng source snapshot, lockfile, image nền, platform và builder. Candidate giả định ứng dụng chỉ cần các file được copy; nếu ứng dụng cần thêm cấu hình hoặc tài nguyên, phải đưa chúng vào đúng bước COPY. Không được so sánh thời gian nhanh hơn nếu candidate vô tình bỏ qua file hoặc bước build cần thiết.

### 6.1. Giữ chung build context

Có thể đặt hai Dockerfile cạnh nhau trong cùng repository và chọn bằng tùy chọn -f:

~~~bash
docker buildx build -f Dockerfile.baseline --progress=plain --load -t example/app:baseline .
docker buildx build -f Dockerfile.candidate --progress=plain --load -t example/app:candidate .
~~~

Trong hai lệnh trên, dấu chấm chỉ cùng build context. Nếu có tệp ignore riêng cho từng Dockerfile, hãy ghi nhận nội dung của chúng vì tập file hiệu lực có thể khác nhau. Nếu đang đo tối ưu .dockerignore, sự khác biệt về tập file được gửi chính là biến cần kiểm tra; các file ứng dụng và source snapshot vẫn phải giống nhau.

### 6.2. Đo cold build công bằng

Để đo cold build, chạy cả baseline và candidate với cùng chính sách không dùng cache layer, cùng image nền đã chuẩn bị hoặc cùng điều kiện pull. Dùng cùng kiểu export và cùng platform. Lặp lại theo thứ tự luân phiên để giảm ảnh hưởng của biến động mạng và tải máy.

Ví dụ:

~~~bash
docker buildx build --no-cache --progress=plain --load -f Dockerfile.baseline -t example/app:baseline .
docker buildx build --no-cache --progress=plain --load -f Dockerfile.candidate -t example/app:candidate .
~~~

Nếu build dùng cache mount, cần xác định cache mount có được giữ giữa các lần chạy không. --no-cache không nên được hiểu là xóa sạch mọi dữ liệu cache của builder hoặc filesystem. Khi cần so sánh hoàn toàn lạnh, dùng builder thử nghiệm riêng hoặc dọn cache mount trong môi trường benchmark theo cách có kiểm soát.

### 6.3. Đo warm build công bằng

Với warm build, mỗi biến thể cần có cache riêng được làm nóng bằng một lần build đầu tiên. Sau đó chạy các lần đo lặp lại với cùng đầu vào. Không dùng chung tag hoặc ghi đè kết quả nếu điều đó làm thay đổi trạng thái cache ngoài ý muốn.

Ví dụ dùng tag riêng:

~~~bash
docker buildx build --progress=plain --load -f Dockerfile.baseline -t example/app:baseline .
docker buildx build --progress=plain --load -f Dockerfile.candidate -t example/app:candidate .
~~~

Sau lần làm nóng, chạy lại từng lệnh để đo cache hit. Ghi nhận log cho biết những bước nào được tái sử dụng. Nếu muốn đo incremental build, thay đổi đúng một file hoặc nhóm file được xác định, tạo cùng thay đổi đó cho cả baseline và candidate rồi đo lại.

## 7. Lặp lại phép đo và tổng hợp kết quả

Một lần đo có thể bị ảnh hưởng bởi tải nền, DNS, registry, I/O hoặc tiến trình khác. Nên lặp lại mỗi kịch bản ít nhất vài lần; với benchmark quan trọng, dùng 5 đến 10 lần hoặc nhiều hơn tùy độ biến động.

Không nên chỉ báo cáo lần chạy nhanh nhất. Lần nhanh nhất thường phản ánh điều kiện thuận lợi bất thường. Nên dùng median làm chỉ số trung tâm vì ít nhạy với một lần chậm đột biến; có thể bổ sung mean, min, max và độ phân tán.

Ví dụ bảng kết quả:

| Biến thể | Chế độ | Lần 1 | Lần 2 | Lần 3 | Lần 4 | Lần 5 | Median |
|---|---|---:|---:|---:|---:|---:|---:|
| Baseline | Cold | 180 s | 176 s | 188 s | 181 s | 179 s | 180 s |
| Candidate | Cold | 154 s | 151 s | 160 s | 156 s | 153 s | 154 s |
| Baseline | Warm | 12 s | 11 s | 13 s | 12 s | 12 s | 12 s |
| Candidate | Warm | 8 s | 8 s | 9 s | 8 s | 8 s | 8 s |

Các số liệu chỉ là ví dụ minh họa. Khi báo cáo thật, ghi rõ đơn vị, cấu hình builder, bộ đầu vào và số lần lặp.

### 7.1. Tính phần trăm cải thiện

Nếu thời gian baseline là T_b và candidate là T_c, tỷ lệ giảm thời gian có thể tính:

\[
\text{Giảm thời gian (\%)} = \frac{T_b - T_c}{T_b} \times 100
\]

Với ví dụ cold build, baseline 180 giây và candidate 154 giây:

\[
\frac{180 - 154}{180} \times 100 \approx 14.4\%
\]

Candidate giảm khoảng 14,4% thời gian cold build trong bộ số liệu minh họa. Không nên chỉ báo tỷ lệ phần trăm; cần báo cả thời gian tuyệt đối để người đọc hiểu tác động thực tế.

### 7.2. Ghi nhận độ biến động

Nếu kết quả giữa các lần đo dao động lớn, hãy điều tra nguyên nhân trước khi kết luận. Có thể cần:

- Tăng số lần lặp.
- Chạy lại trên runner chuyên dụng.
- Tách thời gian pull dependency khỏi thời gian build.
- Kiểm tra CPU throttling, I/O và dung lượng đĩa.
- Kiểm tra cache có cùng trạng thái hay không.
- Chạy baseline và candidate xen kẽ thay vì đo toàn bộ baseline trước rồi mới đo candidate.

Khi độ biến động lớn hơn mức cải thiện quan sát được, kết quả chưa đủ mạnh để xác nhận tối ưu.

## 8. Kiểm chứng cache và từng bước build

Tổng thời gian cho biết kết quả cuối, còn log chi tiết giải thích lý do. Với BuildKit, dùng progress plain để quan sát các bước:

~~~bash
docker buildx build --progress=plain --load -t example/app:measure .
~~~

Quan sát:

- Bước nào có trạng thái CACHED.
- Bước RUN nào thực sự chạy.
- Bước COPY nào bị invalidated do file đầu vào thay đổi.
- Thời gian tải image nền và dependency.
- Thời gian biên dịch, đóng gói và export.
- Dung lượng context được gửi hoặc xử lý.

Nếu candidate được cho là tối ưu cache nhưng log cho thấy các bước cài dependency vẫn chạy lại khi chỉ source thay đổi, cần kiểm tra thứ tự COPY, lockfile, build arguments và các file được tham chiếu.

### 8.1. Kiểm tra incremental build

Để kiểm chứng cache trong trường hợp thường gặp, có thể tạo các biến thể đầu vào:

| Thử nghiệm | File thay đổi | Kỳ vọng cần xác minh |
|---|---|---|
| Chỉ đổi source | Một file trong src | Bước cài dependency vẫn được cache |
| Đổi lockfile | package-lock.json hoặc lockfile tương ứng | Bước cài dependency phải chạy lại |
| Đổi build argument | Một ARG ảnh hưởng đến bước build | Những bước phụ thuộc ARG có thể phải chạy lại |
| Đổi image nền | Digest FROM thay đổi | Các bước phía sau có thể cần build lại |
| Đổi file cấu hình | Một file được COPY riêng | Chỉ các bước phụ thuộc file đó cần invalidation |

Thay đổi phải được áp dụng tương đương cho baseline và candidate. Không thay source giữa hai biến thể, và không dùng file ngẫu nhiên thay cho thay đổi được kiểm soát.

### 8.2. Xem lịch sử và kích thước layer

Có thể dùng các lệnh sau để hiểu cấu trúc image:

~~~bash
docker history --no-trunc example/app:measure
docker image ls
docker system df -v
~~~

docker history giúp quan sát các bước và kích thước layer được báo cáo. docker system df -v giúp phân biệt phần layer dùng chung và phần riêng theo cách engine thống kê. Những số liệu này hỗ trợ giải thích kết quả nhưng không phải phép đo trực tiếp thời gian build.

Nếu mục tiêu là tối ưu multi-stage build, hãy so sánh image cuối cùng cùng loại output, kiểm tra stage cuối chỉ chứa artifact cần thiết và xác minh các công cụ build không bị đưa vào runtime image ngoài dự kiến.

## 9. Xác minh artifact đầu ra tương đương

Build nhanh hơn không có ý nghĩa nếu image bị thiếu file, sai cấu hình hoặc không chạy được. Sau mỗi candidate, cần kiểm tra chất lượng đầu ra bằng cùng bộ kiểm thử.

Một bộ xác minh tối thiểu có thể gồm:

1. Build kết thúc với exit code 0.
2. Image được tạo đúng tag và digest được ghi nhận.
3. Image có đúng platform và kiến trúc.
4. Các file, thư viện, chứng thư CA, timezone hoặc tài nguyên ứng dụng cần thiết có mặt.
5. Ứng dụng khởi chạy và health check đạt yêu cầu.
6. Kiểm thử smoke hoặc integration chạy trên image đã build.
7. Cấu hình user, entrypoint, command, port metadata và quyền filesystem vẫn đúng.
8. Quét lỗ hổng và kiểm tra thành phần không phát hiện suy giảm ngoài chính sách.

Nếu tối ưu thay đổi cách đóng gói, cần kiểm tra hành vi ứng dụng trên image cuối, không chỉ kiểm tra stage build thành công. Ví dụ, multi-stage build có thể quên copy chứng thư CA hoặc file cấu hình mà ứng dụng cần lúc chạy.

### 9.1. So sánh digest và kích thước

Digest của image sẽ khác nếu nội dung image khác, kể cả thay đổi metadata. Vì vậy, không yêu cầu digest baseline và candidate phải giống nhau khi đang kiểm tra một thay đổi Dockerfile. Thay vào đó, xác nhận khác biệt là có chủ đích, ghi lại digest của từng kết quả và so sánh nội dung/hành vi theo tiêu chí đã chọn.

Kích thước image nên được đọc cùng loại số liệu. docker image ls thường hiển thị kích thước logic theo layer của image; docker system df -v có thể cho biết shared và unique size. Khi so sánh, dùng cùng engine và cùng cách báo cáo, không cộng lặp các layer dùng chung.

## 10. Đo tối ưu build context và .dockerignore

Khi thay đổi .dockerignore, cần phân biệt kích thước thư mục làm việc với dữ liệu builder thực sự nhận. du hoặc Explorer đo thư mục trên host và không áp dụng quy tắc ignore. Log buildx ở chế độ plain có thể cho thấy bước truyền context và dung lượng được báo cáo.

Để kiểm chứng:

1. Dùng cùng source snapshot và cùng Dockerfile.
2. Chạy build với .dockerignore baseline và ghi nhận context được gửi.
3. Áp dụng candidate .dockerignore chỉ loại các file đã xác định không cần thiết.
4. Build lại với cùng builder, platform, output và trạng thái cache.
5. So sánh dung lượng context, thời gian chuẩn bị, tổng thời gian và cache behavior.
6. Xác nhận COPY, ADD và RUN bind mount vẫn nhận đủ file cần thiết.

Nếu context giảm nhưng tổng thời gian gần như không đổi, có thể thời gian chủ yếu nằm ở tải dependency hoặc biên dịch. Đây vẫn là một cải thiện về dữ liệu truyền và phạm vi đầu vào, nhưng không nên tuyên bố đã giảm đáng kể thời gian build nếu số liệu không chứng minh điều đó.

## 11. Đo tối ưu RUN và multi-stage build

Với tối ưu RUN, hãy xác định rõ mục tiêu:

- Gộp cài package và dọn cache trong cùng RUN để tránh lưu file tạm trong layer.
- Sắp xếp COPY để dependency cache không bị invalidated khi source thay đổi.
- Dùng BuildKit cache mount để tái sử dụng package download.
- Dùng secret hoặc SSH mount để cấp credential mà không ghi vào layer.
- Chuyển compiler và công cụ build sang stage riêng rồi chỉ copy artifact sang runtime stage.

Đo từng mục tiêu bằng chỉ số tương ứng. Ví dụ, cache mount có thể giảm thời gian tải dependency trong các lần build sau nhưng không nhất thiết làm image nhỏ hơn. Multi-stage build có thể giảm image runtime nhưng cold build có thể tốn thời gian hơn vì phải chạy thêm stage biên dịch. Gộp RUN có thể giảm layer chứa file tạm nhưng không nhất thiết giảm thời gian build.

Không gộp nhiều thay đổi lớn trong một candidate nếu mục tiêu là biết thay đổi nào tạo ra cải thiện. Có thể tạo các candidate tuần tự, mỗi candidate thay đổi một nhóm liên quan và ghi nhận tác động riêng.

## 12. Mẫu báo cáo benchmark

Một báo cáo có thể dùng cấu trúc sau:

~~~text
Mục tiêu:
  Ví dụ: giảm thời gian incremental build khi source thay đổi

Đầu vào:
  Git commit:
  Build context:
  Dockerfile:
  Image nền và digest:
  Lockfile/dependency:
  Build arguments:
  Platform:

Môi trường:
  Docker Engine:
  Buildx/BuildKit:
  Builder driver:
  CPU/RAM:
  Storage:
  Network/registry:

Chế độ đo:
  Cold / Warm / Incremental:
  Cache layer:
  Cache mount:
  Số lần lặp:
  Kiểu output:

Kết quả:
  Median thời gian baseline:
  Median thời gian candidate:
  Phần trăm thay đổi:
  Dung lượng context:
  Cache hit/miss:
  Kích thước image:
  Shared/unique size:

Xác minh:
  Build exit code:
  Smoke/integration test:
  Platform:
  Digest:
  Security checks:

Kết luận:
  Cải thiện đo được:
  Đánh đổi:
  Giới hạn phép đo:
~~~

Mẫu này giúp người khác lặp lại phép đo và hiểu điều kiện mà kết luận dựa trên đó. Lưu log build, metadata, commit hash và bảng kết quả cùng nhau trong hệ thống lưu artifact của dự án.

## 13. Những lỗi benchmark thường gặp

**So sánh một build lạnh với một build nóng.** Cache làm thay đổi thời gian rất lớn. Tách riêng các chế độ và dùng cùng chính sách cache.

**Dùng tag image nền có thể thay đổi.** Hai lần đo có thể dùng nội dung nền khác nhau. Pin digest hoặc ghi rõ việc cập nhật nền là biến đang được thử nghiệm.

**Thay đổi source và Dockerfile cùng lúc.** Không thể biết cải thiện đến từ thay đổi nào. Giữ source snapshot giống nhau và thay đổi có chủ đích từng nhóm.

**Chạy baseline và candidate trên hai máy khác cấu hình.** CPU, RAM, đĩa, mạng và builder ảnh hưởng kết quả. Dùng cùng môi trường hoặc thiết kế thí nghiệm riêng để so sánh máy.

**Chỉ đo một lần hoặc chỉ lấy lần nhanh nhất.** Một lần đo dễ bị nhiễu. Lặp lại và báo median cùng phạm vi biến động.

**Dùng --no-cache nhưng vẫn tuyên bố cache hoàn toàn lạnh.** Cache mount, image nền và cache hệ thống có thể vẫn tồn tại. Ghi rõ trạng thái cache thực tế.

**Chỉ nhìn tổng thời gian.** Không biết thời gian nằm ở context, pull, RUN, compile hay export. Dùng log chi tiết và chỉ số phụ.

**Tối ưu nhưng không kiểm thử image cuối.** Image nhỏ hoặc build nhanh có thể thiếu runtime dependency. Chạy smoke test và kiểm tra cấu hình đầu ra.

**So sánh output khác nhau.** --load, --push, nén và multi-platform có chi phí khác nhau. Giữ cùng kiểu output hoặc đo riêng từng giai đoạn.

## 14. Quy trình kiểm chứng tối ưu trong CI

Một pipeline có thể thực hiện các bước sau:

1. Chọn source commit và ghi nhận digest image nền.
2. Chuẩn bị runner, builder và platform nhất quán.
3. Lấy hoặc tạo cache theo chính sách đã định.
4. Build baseline và candidate với cùng bộ đầu vào.
5. Ghi log plain, thời gian tổng, metadata và trạng thái cache.
6. Chạy smoke test hoặc bộ kiểm thử trên image candidate.
7. Thu thập dung lượng context, image, shared/unique size và cache.
8. Tính median và tỷ lệ thay đổi qua nhiều lần lặp.
9. So sánh với ngưỡng chấp nhận đã đặt trước.
10. Lưu kết quả cùng commit, digest và cấu hình builder để truy vết.

Với pipeline thường ngày, có thể đo thời gian mỗi lần build và theo dõi xu hướng thay vì chạy nhiều lần benchmark tốn kém trên mọi commit. Khi thay đổi Dockerfile, builder hoặc chính sách cache, chạy benchmark có kiểm soát để xác nhận tác động. Đặt ngưỡng cảnh báo dựa trên dữ liệu lịch sử của chính dự án; không áp dụng một ngưỡng thời gian chung cho mọi ứng dụng.

## 15. Nguyên tắc kết luận

Một tối ưu được xác nhận khi phép đo có thể lặp lại, bộ đầu vào và điều kiện được ghi rõ, các chỉ số liên quan cải thiện theo mục tiêu và image đầu ra vẫn đúng. Nếu mục tiêu là giảm thời gian incremental build, cần chứng minh các bước tốn thời gian được cache khi chỉ source thay đổi. Nếu mục tiêu là giảm cold build, phải đo trong trạng thái cache tương đương. Nếu mục tiêu là giảm dung lượng image, cần xem unique size và nội dung runtime image thay vì chỉ nhìn tổng các dòng kích thước logic.

Luôn báo cả lợi ích và đánh đổi. Một candidate có thể build nhanh hơn nhưng image lớn hơn, hoặc image nhỏ hơn nhưng cold build lâu hơn. Quyết định cuối cùng cần dựa trên ưu tiên của pipeline, tần suất build, chi phí registry, thời gian rollout và yêu cầu vận hành.

Khi giữ cùng bộ đầu vào, tách cold/warm/incremental build, lặp lại phép đo và xác minh artifact, nhóm có thể đánh giá chính xác tác động của thay đổi Dockerfile. Đây là nền tảng để tối ưu build có kiểm chứng và duy trì quy trình phát hành container ổn định.
