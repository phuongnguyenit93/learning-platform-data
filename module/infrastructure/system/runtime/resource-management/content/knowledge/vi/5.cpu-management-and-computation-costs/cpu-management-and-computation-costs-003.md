# Chi phí tính toán của parse, serialize, nén và mã hóa

## Mục tiêu

Trong một request, ứng dụng thường phải chuyển dữ liệu giữa nhiều dạng: đọc JSON hoặc XML, kiểm tra cấu trúc, chuyển object thành byte, nén payload rồi mã hóa trước khi gửi qua mạng. Ở chiều ngược lại, ứng dụng giải mã, giải nén, parse và chuyển dữ liệu thành mô hình nghiệp vụ. Mỗi bước tiêu thụ CPU và có thể cấp phát thêm bộ nhớ. Khi lưu lượng tăng, một thao tác tưởng như nhỏ trên từng request có thể trở thành phần chi phí lớn nhất của dịch vụ.

Quản lý CPU và chi phí tính toán trong module này giúp người học hiểu tác động của các bước xử lý dữ liệu lên năng lực runtime, cùng heap/off-heap, thread và độ trễ. Sau bài học, người học có thể:

- Giải thích các yếu tố ảnh hưởng đến chi phí parse, serialize, nén và mã hóa.
- Phân biệt chi phí CPU với chi phí cấp phát bộ nhớ, sao chép dữ liệu và I/O.
- Ước lượng tác động của chi phí trên mỗi byte hoặc mỗi request khi tải tăng.
- Đo riêng từng công đoạn và đo toàn bộ pipeline bằng dữ liệu đại diện.
- Chọn tối ưu phù hợp mà vẫn giữ đúng định dạng, tính toàn vẹn, bảo mật và giới hạn tài nguyên.

## 1. Nhìn pipeline xử lý dữ liệu như một chuỗi chi phí

Một pipeline trao đổi dữ liệu phổ biến có thể được mô tả như sau:

~~~text
Đầu vào
  -> Decode ký tự / chuyển byte
  -> Parse
  -> Kiểm tra và ánh xạ dữ liệu
  -> Xử lý nghiệp vụ
  -> Serialize
  -> Nén (nếu có lợi)
  -> Mã hóa / xác thực
  -> Gửi qua mạng hoặc lưu trữ
~~~

Chiều nhận dữ liệu thường thực hiện các bước ngược lại: nhận byte, giải mã, giải nén, parse và kiểm tra. Thứ tự cụ thể phụ thuộc giao thức. Ví dụ, TLS bảo vệ dữ liệu ở tầng truyền tải; ứng dụng thường nhận dữ liệu đã được TLS giải mã trước khi thực hiện giải nén và parse ở tầng ứng dụng.

Mỗi bước có thể tạo ra một hoặc nhiều dạng dữ liệu trung gian:

- Byte đầu vào được chuyển thành chuỗi ký tự.
- Parser tạo object, collection, map, chuỗi và các giá trị số.
- Bộ serialize tạo byte array hoặc ghi vào buffer.
- Bộ nén tạo một luồng byte mới và có thể cần cửa sổ bộ nhớ làm việc.
- Bộ mã hóa tạo ciphertext và authentication tag.

Vì vậy, chi phí của pipeline không chỉ là số phép tính. Cần xét ít nhất bốn nhóm:

| Nhóm chi phí | Câu hỏi cần trả lời | Chỉ số tham khảo |
| --- | --- | --- |
| CPU | Bao nhiêu thời gian CPU để xử lý một payload? | CPU time/request, throughput, CPU utilization |
| Bộ nhớ | Bao nhiêu object hoặc buffer được cấp phát? | Allocation rate, bytes/op, heap/off-heap |
| Sao chép dữ liệu | Có chuyển đổi hoặc copy cùng dữ liệu nhiều lần không? | Số lần copy, kích thước buffer trung gian |
| Độ trễ | Bước nào làm request chậm hoặc tạo hàng đợi? | p50, p95, p99, thời gian từng stage |

Một bước có thể giảm kích thước dữ liệu truyền đi nhưng tăng CPU. Một bước khác có thể giảm CPU bằng cách giữ object hoặc buffer lâu hơn, làm tăng bộ nhớ. Tối ưu phải xét mục tiêu của dịch vụ và giới hạn của môi trường chạy.

## 2. Mô hình hóa chi phí theo request và lưu lượng

Giả sử một request xử lý payload có kích thước đầu vào là B byte. Mỗi công đoạn có chi phí CPU riêng:

- T_parse(B): CPU time cho parse và kiểm tra dữ liệu.
- T_serialize(B): CPU time cho serialize.
- T_compress(B): CPU time cho nén.
- T_encrypt(B): CPU time cho mã hóa và xác thực.

Nếu các bước chạy tuần tự trên cùng luồng, thời gian CPU trực tiếp của pipeline có thể ước lượng bằng tổng chi phí các bước cộng với phần điều phối:

~~~text
CPU_time_per_request
  ≈ T_parse
  + T_serialize
  + T_compress
  + T_encrypt
  + T_other
~~~

Đây là mô hình gần đúng. Cache, JIT, GC, contention, hệ thống I/O, phần chạy song song và kích thước dữ liệu đầu ra có thể làm kết quả thực tế khác đi. Thời gian đồng hồ (wall-clock time) cũng không đồng nhất với CPU time: một thread có thể chờ mạng hoặc chờ lock trong khi CPU không bận.

Nếu dịch vụ nhận λ request mỗi giây và mỗi request tiêu thụ trung bình C giây CPU, nhu cầu CPU trung bình do phần công việc đó tạo ra là:

~~~text
CPU seconds per second ≈ λ × C
~~~

Ví dụ giả định: một dịch vụ xử lý 500 request/giây, mỗi request tiêu thụ tổng cộng 0,004 giây CPU cho parse, serialize, nén và mã hóa. Phần công việc này cần khoảng 2 CPU-seconds trong mỗi giây, tương đương khoảng hai lõi CPU luôn bận nếu chỉ xét phép tính lý tưởng. Khi tính capacity thực tế còn phải dành dư địa cho GC, framework, hệ điều hành, burst traffic và mục tiêu utilization.

Nếu chi phí tăng thêm 1 ms CPU trên mỗi request, ở 500 request/giây lượng CPU tăng thêm xấp xỉ nửa CPU-second mỗi giây. Đây là lý do cần quan tâm cả chi phí nhỏ lặp lại nhiều lần, không chỉ những request riêng lẻ có payload lớn.

Chi phí thường phụ thuộc vào kích thước và cấu trúc dữ liệu:

- Parse và serialize thường tăng theo số byte và số phần tử phải xử lý; số object được tạo cũng quan trọng.
- Nén phụ thuộc nội dung có lặp lại hay không, thuật toán, mức nén và kích thước khối.
- Mã hóa đối xứng thường có chi phí gần tuyến tính theo số byte sau khi khởi tạo context; các thao tác khóa hoặc handshake có chi phí khác.
- Validation, chuyển kiểu, chuẩn hóa chuỗi và copy dữ liệu có thể tạo thêm một lượt duyệt payload.

Với parser và serializer tuần tự được triển khai hợp lý, chi phí thường gần O(n) theo số byte hoặc số phần tử phải đọc/ghi. Đây không phải bảo đảm cho mọi thư viện hoặc mọi quy tắc validation: regex có backtracking, tra cứu dữ liệu ngoài, chuyển đổi lồng nhau hoặc thuật toán nghiệp vụ có thể làm chi phí tăng nhanh hơn. Các thuật toán nén cũng có độ phức tạp và hằng số khác nhau tùy mức nén, cửa sổ và nội dung. Vì vậy, ký hiệu độ phức tạp giúp nhận diện xu hướng khi dữ liệu tăng, còn benchmark vẫn cần thiết để so sánh implementation cụ thể.

Không dùng một hệ số cố định để suy ra chi phí cho mọi payload. Cần đo với phân bố kích thước và nội dung gần với lưu lượng thật.

## 3. Chi phí của parse

**Parse** chuyển dữ liệu từ biểu diễn bên ngoài thành cấu trúc mà chương trình có thể sử dụng. Ví dụ, parser JSON đọc byte hoặc ký tự, nhận diện token, chuỗi, số, object và array rồi tạo ra cây object hoặc chuyển dữ liệu vào model.

### Các yếu tố ảnh hưởng

**Kích thước đầu vào.** Payload lớn thường cần đọc và kiểm tra nhiều byte hơn. Với định dạng văn bản, parser còn phải xử lý ký tự, escape sequence và quy tắc mã hóa.

**Cấu trúc dữ liệu.** Một payload có nhiều object nhỏ, nhiều trường và collection lồng nhau có thể tạo nhiều object hơn payload có kích thước byte tương đương nhưng cấu trúc đơn giản.

**Độ sâu và độ phức tạp.** Cấu trúc lồng sâu, nhiều nhánh tùy chọn hoặc nhiều kiểu dữ liệu làm tăng công việc quản lý trạng thái parser và validation. Cần giới hạn độ sâu để tránh đầu vào độc hại tiêu tốn stack, heap hoặc CPU.

**Cách tạo mô hình.** Parser dạng tree thường tạo toàn bộ object graph trước khi nghiệp vụ xử lý. Parser streaming như JSON token stream hoặc XML StAX có thể xử lý từng phần và giảm lượng dữ liệu phải giữ đồng thời.

**Validation và ánh xạ.** Kiểm tra schema, chuyển kiểu, chuẩn hóa chuỗi, tra cứu enum và gọi setter đều có chi phí. Nếu parser vừa tạo object vừa thực hiện validation, cần đo tổng chi phí của cả hai.

Với XML không đáng tin cậy, cần cấu hình parser theo hướng an toàn: tắt external entities và truy cập DTD bên ngoài nếu ứng dụng không cần, đồng thời giới hạn kích thước, độ sâu và cơ chế mở rộng entity. Một tài liệu nhỏ có thể khiến parser tải tài nguyên bên ngoài hoặc mở rộng thành lượng dữ liệu rất lớn nếu cấu hình không phù hợp.

### Tree parsing và streaming parsing

| Cách parse | Đặc điểm | Phù hợp khi |
| --- | --- | --- |
| Tree/object mapping | Tạo cây hoặc object graph đầy đủ; truy cập thuận tiện | Payload vừa phải, cần truy cập nhiều lần hoặc ánh xạ trực tiếp vào model |
| Streaming/token | Đọc từng token hoặc phần dữ liệu; ứng dụng xử lý tuần tự | Payload lớn, chỉ cần một phần dữ liệu hoặc muốn giới hạn bộ nhớ |
| Parse theo schema hoặc generated binding | Có thể giảm reflection và chuyển đổi động | Schema ổn định, cần hiệu năng và kiểm tra kiểu rõ ràng |

Streaming không tự động nhanh hơn trong mọi trường hợp. Nó có thể giảm allocation và peak memory nhưng khiến code xử lý phức tạp hơn, hoặc phải quản lý trạng thái khi cần quay lại dữ liệu đã đọc. Hãy chọn theo cách ứng dụng sử dụng dữ liệu sau khi parse.

### Ví dụ parse JSON

Ví dụ dùng Jackson để ánh xạ JSON thành một lớp Java:

~~~java
ObjectMapper mapper = new ObjectMapper();
Order order = mapper.readValue(jsonBytes, Order.class);
~~~

Tạo và cấu hình ObjectMapper một lần rồi tái sử dụng theo cách thư viện hỗ trợ thường tránh được chi phí cấu hình lặp lại. Không tạo mapper mới trong mọi request nếu không cần cấu hình riêng. Cấu hình mapper dùng chung cần hoàn tất trước khi phục vụ request và không được thay đổi đồng thời theo cách không an toàn.

Nếu chỉ cần đọc một vài trường trong payload lớn, có thể cân nhắc parser streaming thay vì tạo toàn bộ object graph. Nếu cần xác thực đầu vào, vẫn phải giữ các giới hạn về kích thước, độ sâu và số phần tử.

### Các nguồn chi phí thường bị bỏ qua

- Chuyển byte sang String rồi parser lại chuyển String thành token.
- Tạo một map trung gian rồi copy sang DTO.
- Parse số thành BigDecimal khi nghiệp vụ chỉ cần kiểu số nguyên hoặc số thập phân giới hạn.
- Tạo thông báo lỗi hoặc log chứa toàn bộ payload trong đường chạy nóng.
- Regex validation có thời gian chạy tăng mạnh với chuỗi đầu vào bất lợi.

Không giảm validation chỉ để tăng tốc. Hãy phân biệt validation bắt buộc cho tính đúng đắn và bảo mật với những lần kiểm tra trùng lặp có thể loại bỏ an toàn.

## 4. Chi phí của serialize

**Serialize** chuyển object hoặc cấu trúc nội bộ thành dạng byte hay văn bản để gửi, lưu hoặc truyền giữa các thành phần.

Chi phí serialize phụ thuộc vào:

- Số trường và số phần tử cần ghi.
- Cách xử lý kiểu dữ liệu, null, ngày giờ, enum và số thập phân.
- Quy tắc escape chuỗi và encoding.
- Cơ chế reflection, annotation hoặc generated code.
- Việc tạo String, byte array hoặc buffer trung gian.
- Chính sách format như pretty print, field naming và thứ tự trường.

Serialize có thể tốn CPU và allocation đáng kể nếu ứng dụng tạo nhiều object tạm, chuyển qua nhiều dạng biểu diễn hoặc copy payload qua nhiều buffer.

### Ví dụ serialize JSON

~~~java
byte[] payload = mapper.writeValueAsBytes(order);
~~~

Nếu API đích nhận OutputStream, việc serialize trực tiếp vào stream có thể tránh giữ thêm một byte array lớn, nhưng stream có thể chậm và khiến thread phải chờ. Nếu cần retry, tính toán độ dài hoặc gửi cùng payload nhiều lần, giữ byte array có thể hợp lý hơn. Hãy đo cả CPU, bộ nhớ và thời gian chờ của phương án được chọn.

### Tối ưu serialize

- Tái sử dụng serializer hoặc mapper đã cấu hình nếu thư viện cho phép.
- Tránh chuyển object sang JSON String rồi lại chuyển String sang byte array nếu có thể ghi trực tiếp vào byte output.
- Không bật pretty print trong luồng production nếu định dạng dễ đọc không phải yêu cầu giao thức.
- Chỉ serialize các trường cần thiết, nhưng giữ hợp đồng API và khả năng tương thích.
- Cân nhắc generated serializer hoặc schema ổn định khi profiling chứng minh reflection hoặc mapping động là điểm nóng.
- Tránh serialize cùng một object nhiều lần trong cùng request nếu payload không thay đổi; chỉ cache kết quả trong phạm vi phù hợp và lưu ý quyền sở hữu byte array.

Không giả định binary format luôn nhanh hơn JSON hoặc nhỏ hơn trong mọi trường hợp. Kết quả phụ thuộc schema, dữ liệu, thư viện, cấu hình và chi phí tương thích giữa các hệ thống.

## 5. Chi phí của nén

**Nén (compression)** biểu diễn dữ liệu bằng ít byte hơn dựa trên mẫu lặp, từ điển hoặc cấu trúc thống kê. Mục tiêu thường là giảm băng thông và dung lượng lưu trữ, đổi lại phải tiêu thụ CPU và bộ nhớ làm việc để nén hoặc giải nén.

### Compression ratio và chi phí CPU

Có thể mô tả tỷ lệ nén bằng:

~~~text
compression_ratio = compressed_size / original_size
~~~

Tỷ lệ nhỏ hơn 1 nghĩa là dữ liệu sau nén nhỏ hơn dữ liệu ban đầu. Tỷ lệ thực tế phụ thuộc nội dung; văn bản lặp lại thường nén tốt hơn dữ liệu đã nén, dữ liệu ngẫu nhiên hoặc nội dung mã hóa.

Mức nén cao hơn thường yêu cầu tìm kiếm mẫu và xử lý nhiều hơn, làm tăng CPU và đôi khi tăng bộ nhớ làm việc. Với một số thuật toán, thay đổi mức nén làm thay đổi đáng kể trade-off giữa kích thước và tốc độ. Không có một mức nén tối ưu cho mọi workload.

| Lựa chọn | Tác động thường gặp | Cân nhắc |
| --- | --- | --- |
| Không nén | Không tốn CPU nén/giải nén; truyền nhiều byte hơn | Mạng nhanh, payload nhỏ hoặc CPU đang là nút thắt |
| Nén nhanh | Ưu tiên tốc độ, tỷ lệ nén có thể thấp hơn | Request latency quan trọng và có dư địa băng thông |
| Nén cân bằng | Thỏa hiệp CPU và kích thước | API hoặc lưu trữ thông thường |
| Nén mạnh | Có thể giảm byte nhiều hơn nhưng tốn CPU hơn | Lưu trữ dài hạn hoặc băng thông rất hạn chế, sau khi benchmark |

### Khi nào nén có lợi?

Nén thường có lợi khi:

- Payload đủ lớn để chi phí nén được bù bởi lượng byte giảm.
- Dữ liệu có tính lặp hoặc cấu trúc dễ nén.
- Băng thông hoặc chi phí truyền tải là giới hạn chính.
- Có đủ CPU và bộ nhớ để xử lý nén, giải nén.

Nén có thể không có lợi khi payload nhỏ, dữ liệu đã nén, dữ liệu ngẫu nhiên hoặc CPU đã bão hòa. Khi đó phần CPU thêm vào có thể lớn hơn lợi ích tiết kiệm mạng.

Không nén lặp một payload nếu lớp giao thức bên dưới đã nén và ứng dụng không có lý do rõ ràng. Nén một file JPEG, video đã encode hoặc ciphertext thường ít giảm kích thước.

### Giải nén và giới hạn đầu vào

Giải nén cũng tiêu thụ CPU và bộ nhớ. Kích thước đầu vào nhỏ không bảo đảm kích thước sau giải nén nhỏ. Một payload nén có thể mở rộng thành dữ liệu rất lớn, gây cạn heap, off-heap hoặc CPU.

Với dữ liệu không đáng tin cậy, cần giới hạn:

- Kích thước byte nén tối đa.
- Số byte tối đa sau giải nén.
- Tỷ lệ mở rộng hoặc tổng lượng dữ liệu giải nén.
- Thời gian xử lý và số request giải nén đồng thời.
- Số lượng entry, record hoặc phần tử sau khi parse.

Không chỉ kiểm tra Content-Length của request vì kích thước đó có thể là kích thước nén. Cần đếm byte thực tế trong quá trình giải nén và dừng khi vượt giới hạn.

### Ví dụ nén GZIP

~~~java
try (GZIPOutputStream gzip =
         new GZIPOutputStream(outputStream)) {
    gzip.write(payload);
}
~~~

Đóng GZIPOutputStream là một phần của quy trình hoàn tất luồng nén: bộ nén cần ghi phần dữ liệu kết thúc và metadata cần thiết. Nếu chỉ flush mà không đóng, output có thể chưa phải một GZIP stream hoàn chỉnh. Trong ứng dụng, outputStream nền cần được quản lý theo ownership và thứ tự đóng phù hợp.

## 6. Chi phí của mã hóa

**Mã hóa (encryption)** chuyển dữ liệu rõ thành ciphertext để bảo vệ tính bí mật. Nhiều chế độ mã hóa hiện đại đồng thời cung cấp xác thực dữ liệu, giúp phát hiện ciphertext bị sửa đổi.

Chi phí mã hóa phụ thuộc:

- Thuật toán và chế độ mã hóa.
- Kích thước payload và số lần gọi API.
- Chi phí khởi tạo cipher context, quản lý key và nonce/IV.
- Việc tạo bản sao đầu vào, đầu ra và authentication tag.
- Khả năng tăng tốc phần cứng của CPU và provider mật mã.
- Cách dữ liệu được chia thành record hoặc chunk.

### Mã hóa đối xứng và bất đối xứng

| Loại | Đặc điểm | Cách sử dụng phổ biến |
| --- | --- | --- |
| Đối xứng | Cùng một bí mật được dùng để mã hóa và giải mã; phù hợp dữ liệu lớn | AES-GCM hoặc ChaCha20-Poly1305 |
| Bất đối xứng | Dựa trên cặp khóa; thường có chi phí cao hơn cho mỗi thao tác | Trao đổi khóa, chữ ký số hoặc xác minh chữ ký |

Trong giao thức hiện đại, mã hóa bất đối xứng thường được dùng cho trao đổi khóa hoặc chữ ký, còn dữ liệu lớn được bảo vệ bằng mã hóa đối xứng. Không nên mã hóa từng payload lớn trực tiếp bằng thuật toán khóa công khai khi một giao thức hybrid đã giải quyết bài toán đó.

### Chọn API an toàn

Trong Java, sử dụng Java Cryptography Architecture (JCA) và provider được nền tảng hoặc tổ chức chấp thuận. Ví dụ dùng AES-GCM:

~~~java
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
GCMParameterSpec parameters =
    new GCMParameterSpec(128, nonce);
cipher.init(Cipher.ENCRYPT_MODE, secretKey, parameters);
byte[] ciphertextAndTag = cipher.doFinal(plaintext);
~~~

Đây là ví dụ minh họa API; trong hệ thống thực tế cần quản lý nonce/IV đúng theo yêu cầu của thuật toán và key. Với GCM, không được tái sử dụng nonce cùng một key. Độ dài tag, cách lưu nonce và xử lý lỗi xác thực phải tuân theo giao thức. Không tự xây dựng thuật toán mã hóa, padding hoặc quy trình quản lý key.

Mã hóa có xác thực cần kiểm tra tag khi giải mã. Không đưa plaintext ra xử lý như dữ liệu hợp lệ trước khi xác thực thành công. Lỗi xác thực phải được xử lý như lỗi dữ liệu không đáng tin cậy, không tiết lộ chi tiết nội bộ cho phía gửi.

### Tối ưu mã hóa

- Dùng provider và thuật toán đã được phê duyệt; kiểm tra CPU có hỗ trợ tăng tốc phần cứng khi môi trường cho phép.
- Tái sử dụng cấu hình và key material theo vòng đời an toàn; khởi tạo Cipher mới cho mỗi thao tác nếu hợp đồng API yêu cầu, vì Cipher có trạng thái và không mặc nhiên thread-safe.
- Tránh chuyển đổi byte sang String rồi lại về byte khi không cần thiết.
- Xử lý theo chunk khi giao thức và API cho phép, với quy tắc nonce, tag và framing rõ ràng.
- Không hạ mức bảo mật hoặc bỏ xác thực chỉ để giảm CPU.
- Đo riêng chi phí khởi tạo context và chi phí xử lý dữ liệu để biết phần nào chiếm ưu thế.

## 7. Thứ tự nén và mã hóa

Với dữ liệu cần nén và mã hóa ở tầng ứng dụng, thứ tự thông thường là **serialize → compress → encrypt**. Ciphertext có đặc tính gần ngẫu nhiên nên thường không nén hiệu quả. Nếu mã hóa trước rồi nén, ứng dụng có thể tiêu thụ CPU nén mà không giảm được bao nhiêu byte.

Ở chiều nhận, thực hiện theo thứ tự ngược: xác thực và giải mã thành công, sau đó giải nén, rồi parse dữ liệu. Với AEAD như AES-GCM, chỉ sử dụng plaintext sau khi thao tác xác thực hoàn tất.

~~~text
Chiều gửi:
Object -> Serialize -> Compress -> Encrypt -> Network

Chiều nhận:
Network -> Authenticate/Decrypt -> Decompress -> Parse -> Object
~~~

Đây là sơ đồ khái quát cho pipeline ứng dụng. TLS có thể đã cung cấp mã hóa ở tầng truyền tải; không tự thêm một lớp mã hóa ứng dụng nếu kiến trúc không yêu cầu, nhưng cũng không loại bỏ mã hóa đầu-cuối khi mô hình đe dọa cần nó.

### Lưu ý về rò rỉ qua độ dài

Nén dữ liệu có chứa bí mật cùng với dữ liệu do kẻ tấn công kiểm soát có thể làm lộ thông tin qua độ dài ciphertext hoặc response. Một số kiểu tấn công vào giao thức web khai thác việc quan sát sự thay đổi kích thước sau nén. Nếu secret và input không đáng tin cậy cùng xuất hiện trong một compression context, cần đánh giá nguy cơ side-channel và thiết kế giao thức để tránh rò rỉ.

Không coi thứ tự nén trước mã hóa là quy tắc áp dụng máy móc cho mọi giao thức. Với dữ liệu nhạy cảm, phải cân nhắc cả bảo mật độ dài, cách phân tách secret, framing và chính sách nén.

## 8. So sánh và tối ưu toàn pipeline

Từng công đoạn có thể nhanh khi đo riêng nhưng trở thành điểm nghẽn khi ghép lại do cấp phát, copy và chờ giữa các bước. Ví dụ, parser nhanh tạo object graph rất lớn; serializer nhanh tạo byte array mới; compressor lại copy vào buffer khác; cipher tạo ciphertext mới. Tổng allocation có thể lớn hơn nhiều lần kích thước payload.

Hãy kiểm tra các điểm sau:

### Giảm lượt chuyển đổi và copy

- Nếu parser hỗ trợ đọc trực tiếp từ InputStream, cân nhắc bỏ bước tạo String trung gian.
- Nếu serializer có thể ghi vào OutputStream hoặc ByteBuffer phù hợp, đo xem có tránh được byte array trung gian không.
- Tránh serialize rồi parse lại cùng dữ liệu chỉ để chuyển giữa các tầng nội bộ.
- Dùng buffer có kích thước phù hợp; tránh cấp phát buffer rất lớn cho mọi request nhỏ.
- Chỉ dùng pooling khi chi phí cấp phát hoặc áp lực GC đã được đo thấy. Pool có thể giữ bộ nhớ lâu, tăng contention và làm phức tạp ownership.

### Giới hạn kích thước và độ đồng thời

Một request có payload lớn có thể chiếm CPU và bộ nhớ lâu hơn request thông thường. Nếu cho phép nhiều request lớn xử lý đồng thời, tổng chi phí có thể vượt capacity dù CPU trung bình theo request không đổi.

Có thể dùng semaphore, bounded queue hoặc giới hạn số tác vụ xử lý nặng để kiểm soát concurrency. Đặt timeout và deadline để request không giữ slot vô hạn. Giới hạn byte đầu vào và byte sau giải nén giúp bảo vệ heap/off-heap trước dữ liệu bất thường.

### Đặt nén ở đúng ranh giới

Nén có thể phù hợp ở tầng HTTP, message broker hoặc lưu trữ. Tránh để nhiều tầng độc lập cùng nén một payload. Xác định tầng chịu trách nhiệm nén, thuật toán, mức nén và cách thương lượng với phía nhận để tránh xử lý trùng lặp.

### Tránh xử lý lặp

Nếu cùng một payload bất biến được gửi đến nhiều đích, có thể tạo biểu diễn đã serialize hoặc nén một lần rồi tái sử dụng trong phạm vi an toàn. Tuy nhiên, dữ liệu có thể chứa thông tin theo request, nonce mã hóa, timestamp hoặc chữ ký; không tái sử dụng ciphertext hoặc kết quả có trạng thái nếu điều đó vi phạm yêu cầu bảo mật và tính đúng đắn.

## 9. Đo chi phí bằng benchmark và profiling

Không tối ưu dựa trên cảm giác hoặc chỉ đo thời gian một lần bằng System.currentTimeMillis(). JVM có JIT compilation, warm-up, garbage collection và nhiều yếu tố làm phép đo ngắn thiếu ổn định.

### Thiết kế benchmark đại diện

Với mỗi công đoạn, chuẩn bị dữ liệu theo phân bố thực tế:

- Payload nhỏ, trung bình và lớn.
- Dữ liệu dễ nén và khó nén.
- Chuỗi ASCII, Unicode, escape sequence và cấu trúc lồng nhau.
- Object ít trường và object có collection lớn.
- Dữ liệu đã có encoding hoặc format phức tạp.
- Trường hợp đầu vào không hợp lệ nếu cần đo đường lỗi.

Giữ nguyên dữ liệu đầu vào giữa các phiên bản so sánh. Tách riêng benchmark parse, serialize, compress, encrypt và benchmark toàn pipeline. Tránh đo thời gian tạo dữ liệu test bên trong benchmark nếu mục tiêu là đo chính công đoạn xử lý.

### Dùng JMH cho microbenchmark

JMH là framework benchmark dành cho JVM. Ví dụ skeleton:

~~~java
@State(Scope.Thread)
public class SerializationBenchmark {
    private Order order;
    private ObjectMapper mapper;

    @Setup
    public void setup() {
        mapper = new ObjectMapper();
        order = createRepresentativeOrder();
    }

    @Benchmark
    public byte[] serialize() throws Exception {
        return mapper.writeValueAsBytes(order);
    }
}
~~~

Đây là khung minh họa; cần thêm dependency JMH và cấu hình chạy benchmark theo dự án. JMH quản lý warm-up, measurement iteration và fork theo cấu hình. Chọn dữ liệu và trạng thái benchmark để tránh đo nhầm chi phí setup hoặc tạo ra một workload không giống ứng dụng.

Khi so sánh hai cách serialize, cần bảo đảm kết quả không bị loại bỏ bởi JIT và dữ liệu không bị tái sử dụng sai cách. Với benchmark trả về byte array, JMH có thể tiêu thụ kết quả trả về; với các thao tác khác, dùng Blackhole khi phù hợp.

### Profiling ứng dụng thật

Microbenchmark cho biết chi phí tương đối của một thao tác trong môi trường kiểm soát. Profiling giúp xác định công đoạn thực sự tiêu thụ CPU khi ứng dụng chạy.

Có thể dùng Java Flight Recorder (JFR), Java Mission Control, async-profiler hoặc profiler phù hợp với môi trường. Kiểm tra:

- Hot methods và call stack tiêu thụ CPU.
- Allocation rate và các lớp object được tạo nhiều.
- GC pause, thời gian GC và xu hướng live set.
- Thread state, contention và hàng đợi.
- Kích thước payload, số request và thời gian từng stage.

Không suy ra một phương thức tốn CPU chỉ từ số lần xuất hiện trong log. Dùng CPU profile hoặc sampling phù hợp để biết nơi tiêu thụ thời gian thực.

### Bộ chỉ số cần ghi nhận

| Chỉ số | Ý nghĩa |
| --- | --- |
| CPU time/request | Chi phí tính toán trực tiếp cho mỗi request |
| Throughput | Số request hoặc byte xử lý mỗi giây |
| p50/p95/p99 latency | Phân bố độ trễ, đặc biệt là tail latency |
| Allocation bytes/op | Lượng bộ nhớ cấp phát trên mỗi thao tác |
| GC frequency/pause | Áp lực thu gom do allocation và object lifetime |
| Input/output bytes | Kích thước trước và sau serialize/nén/mã hóa |
| Compression ratio | Hiệu quả giảm kích thước của nén |
| Error rate | Tỷ lệ parse, giải nén hoặc xác thực thất bại |
| CPU utilization | Mức sử dụng CPU ở tiến trình/container |

Khi đo trong container, ghi lại giới hạn CPU và memory. JVM có thể nhìn thấy quota CPU khác với số core vật lý của host; kết quả benchmark trên máy cá nhân không tự động dự báo đúng hiệu năng trong container.

## 10. Ví dụ phân tích một request

Giả sử một API nhận JSON, kiểm tra dữ liệu, chuyển thành JSON response, nén GZIP và gửi qua HTTPS. Trước khi tối ưu, hãy chia thời gian và allocation thành từng giai đoạn:

| Giai đoạn | Câu hỏi đo lường |
| --- | --- |
| Nhận và decode | Có copy byte hoặc decode String không cần thiết không? |
| Parse | Parser tạo bao nhiêu object? Có validation trùng lặp không? |
| Nghiệp vụ | Phần CPU chính có nằm ngoài bốn bước chuyển đổi dữ liệu không? |
| Serialize | Có tạo nhiều biểu diễn trung gian không? |
| Nén | Bao nhiêu byte được tiết kiệm và CPU tăng bao nhiêu? |
| TLS/encrypt | Chi phí handshake hay chi phí record data chiếm ưu thế? |
| Gửi response | Thread có chờ socket hoặc backpressure không? |

Nếu profiling cho thấy parse chiếm phần lớn CPU, tối ưu nén có thể không thay đổi tổng CPU đáng kể. Nếu nén làm giảm thời gian truyền nhưng CPU bão hòa, có thể cần điều chỉnh mức nén, giới hạn concurrency hoặc chọn cách truyền khác. Nếu p99 cao nhưng CPU thấp, cần kiểm tra chờ I/O, lock, hàng đợi và GC thay vì mặc định parser chậm.

Một báo cáo benchmark nên ghi:

~~~text
Workload:
  Payload size distribution:
  Data characteristics:
  Requests per second:
  Concurrency:

Runtime:
  JDK vendor/version:
  CPU quota / architecture:
  Heap and container memory:
  Library versions:

Results:
  CPU time per operation:
  Throughput:
  p50 / p95 / p99:
  Allocation bytes per operation:
  GC pause / allocation rate:
  Input bytes / output bytes:
  Compression ratio:
  Error rate:

Configuration:
  Parser and serializer settings:
  Compression algorithm and level:
  Cipher/provider and mode:
  Notes:
~~~

## 11. Các sai lầm và rủi ro cần tránh

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Nén mọi payload bất kể kích thước | Tốn CPU cho dữ liệu vốn nhỏ | Đặt ngưỡng hoặc chính sách theo loại payload sau khi benchmark |
| Nén dữ liệu đã nén hoặc ciphertext | Hầu như không giảm kích thước nhưng vẫn tiêu thụ CPU | Nén trước mã hóa và chỉ nén dữ liệu có lợi |
| Dùng mức nén cao nhất cho API latency-sensitive | CPU tăng, tail latency có thể xấu đi | Chọn mức nén theo mục tiêu latency và băng thông |
| Parse payload không giới hạn | Cạn heap, stack hoặc CPU | Giới hạn byte, depth, token, record và thời gian xử lý |
| Giải nén mà không giới hạn output | Dữ liệu nhỏ có thể tạo output rất lớn | Đếm byte sau giải nén và dừng khi vượt ngưỡng |
| Tạo parser/mapper trong mỗi request | Tăng chi phí cấu hình và allocation | Tái sử dụng instance theo hợp đồng thread-safety |
| Chuyển byte sang String rồi lại về byte | Copy và allocation không cần thiết | Dùng API byte/stream phù hợp |
| Tái sử dụng Cipher không an toàn giữa các thread | Trạng thái mã hóa có thể bị trộn lẫn | Tạo hoặc quản lý Cipher theo đúng vòng đời và thread-safety của API |
| Bỏ xác thực để giảm CPU | Mất khả năng phát hiện dữ liệu bị sửa đổi | Dùng chế độ AEAD và xác minh tag |
| Tự viết thuật toán mã hóa | Nguy cơ lỗi bảo mật và triển khai | Dùng JCA/provider được phê duyệt |
| Tối ưu theo microbenchmark duy nhất | Kết quả không đại diện cho production | Đo workload thực và profiling ứng dụng |

Nén và mã hóa là các điểm có thể bị khai thác để gây tiêu hao CPU. Hãy giới hạn kích thước, concurrency, thời gian xử lý và số lần thử. Với dữ liệu không đáng tin cậy, giới hạn parser và decompressor là một phần của kiểm soát tài nguyên, không chỉ là tối ưu hiệu năng.

## 12. Checklist trước khi thay đổi pipeline

- [ ] Đã đo CPU time của parse, serialize, nén và mã hóa riêng biệt.
- [ ] Đã đo toàn bộ pipeline với payload và concurrency đại diện.
- [ ] Đã ghi nhận allocation rate, GC và bộ nhớ trung gian.
- [ ] Đã so sánh throughput cùng p95/p99 latency.
- [ ] Đã xác định nén có giảm đủ byte để bù CPU hay không.
- [ ] Đã kiểm tra dữ liệu đã nén hoặc mã hóa có bị nén lặp không.
- [ ] Đã giới hạn input, nesting, số phần tử và output sau giải nén.
- [ ] Đã dùng thuật toán mã hóa và provider được phê duyệt.
- [ ] Đã xác minh nonce/IV, authentication tag và quản lý key theo giao thức.
- [ ] Đã kiểm tra kết quả trong giới hạn CPU/memory thực tế của container.
- [ ] Đã xác nhận tối ưu không làm thay đổi hợp đồng dữ liệu hoặc tính đúng đắn.

Chi phí parse, serialize, nén và mã hóa cần được đánh giá như một phần của toàn bộ pipeline. Đo từng bước giúp tìm công đoạn tốn CPU; đo allocation và độ trễ giúp thấy tác động lên heap, GC và request; benchmark trong điều kiện đại diện giúp chọn cấu hình cân bằng giữa CPU, bộ nhớ, băng thông, latency và bảo mật.
