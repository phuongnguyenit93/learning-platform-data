# Phiên bản, mã băm và cách nhận diện chính xác gói được triển khai

Khi một ứng dụng gặp lỗi sau phát hành, câu hỏi đầu tiên thường là: hệ thống đang chạy chính xác gói nào? Tên phiên bản như **2.4.1** giúp con người nhận biết một bản phát hành, nhưng chưa chắc xác định duy nhất nội dung đang chạy. Một tag trong registry có thể được cập nhật để trỏ sang image khác; hai file cùng tên cũng có thể chứa các byte khác nhau. Muốn truy vết và xác minh chính xác, quy trình triển khai cần kết hợp phiên bản, mã băm và metadata của artifact.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, artifact là đầu ra được đóng gói từ quá trình build và được đưa vào môi trường đích. Artifact có thể là file JAR, gói frontend, archive, package hoặc container image. Người vận hành cần biết artifact được tạo từ thay đổi mã nguồn nào, nội dung cụ thể của nó là gì, đã qua những bước kiểm tra nào và phiên bản nào đang được thực thi.

## 1. Vì sao tên phiên bản chưa đủ?

Phiên bản là nhãn có ý nghĩa với con người. Nó giúp nhóm phát triển phân biệt các lần phát hành, trao đổi về thay đổi và xác định thứ tự nâng cấp. Tuy nhiên, tên phiên bản thường do quy ước của nhóm hoặc công cụ quản lý phát hành đặt ra. Nếu kho artifact cho phép ghi đè, cùng một tên có thể trỏ đến nội dung khác nhau ở hai thời điểm.

Ví dụ, pipeline tạo image **checkout:2.4.1** và đẩy lên container registry. Một tuần sau, ai đó build lại rồi đẩy image mới với cùng tag **2.4.1**. Máy chủ đã tải image trước đó và máy chủ mới tải image sau đó có thể chạy nội dung khác nhau dù cấu hình đều ghi cùng tag.

Vì vậy, cần phân biệt ba câu hỏi:

| Câu hỏi | Thông tin thường dùng | Ý nghĩa |
|---|---|---|
| Đây là bản phát hành nào? | Version, release name | Nhãn dễ đọc để trao đổi và quản lý thay đổi |
| Đây chính xác là nội dung nào? | Hash hoặc digest | Dấu nhận diện được tính từ nội dung cụ thể |
| Nội dung này đến từ đâu? | Commit, build ID, provenance, chữ ký | Bằng chứng về nguồn gốc và quá trình tạo artifact |

Không nên dùng một trường để trả lời thay cho cả ba câu hỏi. Mã commit chỉ ra trạng thái mã nguồn; nó không tự chứng minh artifact được tạo ra từ commit đó. Phiên bản giúp phân loại bản phát hành; nó không tự chứng minh nội dung của gói. Mã băm giúp nhận diện nội dung; nó không tự chứng minh ai đã tạo hoặc nội dung đó có an toàn hay không.

## 2. Đặt phiên bản cho artifact

Một quy ước phiên bản phổ biến là Semantic Versioning (SemVer), có dạng **MAJOR.MINOR.PATCH**, ví dụ **2.4.1**:

- **MAJOR** tăng khi có thay đổi không tương thích với hợp đồng hoặc API cũ.
- **MINOR** tăng khi bổ sung chức năng theo cách tương thích ngược.
- **PATCH** tăng khi sửa lỗi tương thích với phiên bản trước.

SemVer là quy ước hữu ích khi sản phẩm có hợp đồng tương thích rõ ràng. Không phải mọi artifact đều bắt buộc dùng SemVer; một số hệ thống dùng số build, ngày phát hành hoặc quy tắc nội bộ. Điều quan trọng là quy ước phải nhất quán, được tài liệu hóa và không gán cùng một định danh phiên bản cho hai nội dung khác nhau.

Phiên bản có thể có phần tiền phát hành hoặc metadata build, chẳng hạn **2.4.1-rc.2** hoặc **2.4.1+build.583**. Phần tiền phát hành thường biểu thị bản chưa phải bản ổn định cuối cùng. Metadata build có thể giúp truy vết lần build, nhưng trong SemVer nó không làm thay đổi mức ưu tiên so sánh phiên bản. Nếu hệ thống cần phân biệt từng artifact được build, cần lưu thêm build ID hoặc digest.

Một số quy tắc thực tế khi đặt phiên bản:

1. Gán phiên bản theo chính sách phát hành đã thống nhất.
2. Không tái sử dụng phiên bản đã phát hành cho nội dung khác.
3. Gắn thông tin commit và build ID vào metadata để truy vết.
4. Tách phiên bản ứng dụng khỏi phiên bản schema dữ liệu hoặc phiên bản API nếu chúng có vòng đời độc lập.
5. Ghi rõ quy tắc với bản thử nghiệm, bản vá khẩn cấp và bản build nội bộ.

Phiên bản là nhãn do quy trình phát hành quản lý. Nó chỉ có giá trị khi các bước build, publish và deploy cùng tuân thủ quy ước đó.

## 3. Mã băm và digest là gì?

Hàm băm mật mã nhận dữ liệu đầu vào có độ dài bất kỳ và tạo ra một chuỗi đầu ra có độ dài cố định. Với SHA-256, kết quả có 256 bit, thường được hiển thị thành 64 ký tự hexadecimal. Cùng một nội dung đầu vào sẽ tạo cùng kết quả; thay đổi một byte thường làm kết quả thay đổi rất lớn.

Ví dụ về hình thức một mã SHA-256:

~~~text
9f86d081884c7d659a2feaa0c55ad015
a3bf4f1b2b0b822cd15d6c15b0f00a08
~~~

Chuỗi trên chỉ minh họa định dạng hiển thị, không đại diện cho artifact của một sản phẩm cụ thể.

Mã băm thường được dùng để:

- Kiểm tra file tải xuống có đúng nội dung được công bố hay không.
- Nhận diện chính xác một artifact trong kho lưu trữ.
- Phát hiện nội dung bị thay đổi trong quá trình lưu trữ hoặc truyền tải.
- Liên kết bản ghi phát hành với đúng gói đã triển khai.

Với file archive hoặc package, checksum được tính trên byte của file. Nếu đóng gói lại cùng các file bên trong nhưng thay đổi timestamp, thứ tự entry hoặc metadata, checksum của archive có thể khác. Điều này không nhất thiết có nghĩa nội dung logic của ứng dụng đã thay đổi; nó cho thấy hai file archive không giống nhau ở mức byte.

Trong hệ sinh thái container, digest thường là mã băm của manifest hoặc image index theo định dạng OCI. Ví dụ, một tham chiếu có dạng:

~~~text
registry.example.com/checkout@sha256:<digest>
~~~

Phần **<digest>** được thay bằng giá trị thật do registry cung cấp. Khi deploy bằng tham chiếu digest, hệ thống yêu cầu đúng nội dung được nhận diện bởi digest đó, thay vì yêu cầu registry phân giải một tag có thể thay đổi.

## 4. Tính và kiểm tra checksum của file

Trên Linux, có thể dùng **sha256sum** để tính SHA-256:

~~~bash
sha256sum checkout-2.4.1.jar
~~~

Trên PowerShell của Windows, có thể dùng:

~~~powershell
Get-FileHash .\checkout-2.4.1.jar -Algorithm SHA256
~~~

Giả sử nhà cung cấp artifact công bố checksum qua một kênh đáng tin cậy. Người triển khai tính checksum của file vừa tải và so sánh hai giá trị. Nếu khác nhau, không đưa file đó vào môi trường đích; cần tải lại hoặc điều tra nguyên nhân.

Có hai điều kiện để phép kiểm tra có ý nghĩa:

1. Thuật toán phải giống nhau ở cả nơi tạo và nơi kiểm tra, ví dụ đều là SHA-256.
2. Giá trị kỳ vọng phải lấy từ nguồn đáng tin cậy và được bảo vệ. Nếu kẻ tấn công có thể thay cả artifact lẫn file checksum trên cùng một vị trí không được bảo vệ, việc so sánh vẫn có thể cho kết quả khớp với nội dung giả mạo.

MD5 và SHA-1 từng được sử dụng rộng rãi để kiểm tra lỗi truyền tải, nhưng không còn phù hợp cho mục đích cần chống giả mạo do có điểm yếu về va chạm. Với quy trình phát hành hiện đại, nên chọn thuật toán băm mật mã còn được khuyến nghị, chẳng hạn SHA-256 hoặc thuật toán mạnh hơn theo chính sách tổ chức.

## 5. Tag và digest của container image

Container registry thường cho phép tham chiếu image bằng tên repository và tag:

~~~text
registry.example.com/checkout:2.4.1
~~~

Tag dễ đọc, thuận tiện cho người dùng và pipeline. Tuy nhiên, tag thường là một tham chiếu có thể được cập nhật. Nếu registry cho phép ghi đè tag, hai lần pull cùng tên có thể nhận hai nội dung khác nhau.

Tham chiếu theo digest có dạng:

~~~text
registry.example.com/checkout@sha256:<digest>
~~~

Digest giúp xác định nội dung manifest cụ thể. Một quy trình có thể dùng tag để tìm bản phát hành, sau đó lấy digest mà registry trả về và ghi digest đó vào deployment manifest. Ví dụ:

~~~yaml
containers:
  - name: checkout
    image: registry.example.com/checkout@sha256:REPLACE_WITH_VERIFIED_DIGEST
~~~

Giá trị **REPLACE_WITH_VERIFIED_DIGEST** là chỗ giữ cho digest thực tế đã được pipeline xác minh. Đây là ví dụ cấu hình minh họa; cấu trúc khai báo cụ thể tùy nền tảng triển khai.

Một image đa kiến trúc có thể được đại diện bởi image index trỏ đến các manifest dành cho từng nền tảng như **linux/amd64** hoặc **linux/arm64**. Digest của index nhận diện tập tham chiếu đa kiến trúc; runtime có thể chọn manifest phù hợp với nền tảng máy chạy. Khi cần điều tra ở mức chi tiết, cần lưu cả digest tham chiếu đã triển khai và thông tin nền tảng hoặc manifest thực tế mà runtime sử dụng.

Không nên giả định tag và digest là hai cách viết tương đương. Tag là tên tham chiếu thuận tiện; digest là định danh nội dung. Một quy trình production cần biết chính xác digest đã được triển khai, ngay cả khi giao diện vận hành vẫn hiển thị tag thân thiện.

## 6. Mã băm không thay thế chữ ký số và xác minh nguồn gốc

Hash trả lời câu hỏi: “Nội dung có giống với nội dung được dùng để tính mã băm này không?”. Nó không tự trả lời: “Ai đã tạo nội dung?” hoặc “Nội dung có được tạo bởi pipeline được tin cậy không?”.

Nếu một người không có thẩm quyền thay artifact và đồng thời thay giá trị hash được lưu cạnh nó, hai giá trị vẫn có thể khớp. Vì vậy, hệ thống phát hành cần bảo vệ nguồn công bố checksum và bổ sung cơ chế xác thực nguồn gốc khi mức độ rủi ro yêu cầu.

**Chữ ký số** gắn một khóa ký với nội dung hoặc digest. Bên nhận kiểm tra chữ ký bằng khóa công khai đã được tin cậy. Nếu nội dung bị thay đổi sau khi ký, việc xác minh sẽ thất bại. Quy trình quản lý khóa cần giới hạn quyền ký, bảo vệ khóa riêng, theo dõi việc luân chuyển hoặc thu hồi khóa và kiểm soát quyền xác minh.

**Provenance** ghi lại artifact được tạo từ đâu và bằng cách nào, chẳng hạn:

- Repository và commit nguồn.
- Workflow hoặc pipeline đã thực hiện build.
- Build ID, thời điểm và danh tính workload thực hiện build.
- Phiên bản compiler, dependency và công cụ đóng gói.
- Artifact đầu ra cùng digest tương ứng.

Provenance có thể được ký để bên triển khai xác minh nguồn gốc bằng chính sách tin cậy. Điều này giúp phát hiện artifact không đến từ pipeline được phép hoặc không được tạo từ nguồn mã đã duyệt.

**SBOM (Software Bill of Materials)** liệt kê thành phần phần mềm có trong artifact, như thư viện, phiên bản và thông tin định danh gói. SBOM hỗ trợ đánh giá tác động khi một dependency có lỗ hổng bảo mật. SBOM nên được liên kết với đúng digest của artifact; nếu artifact thay đổi, SBOM cũ có thể không còn mô tả đúng thành phần bên trong.

Các cơ chế này giải quyết những vấn đề khác nhau:

| Cơ chế | Điều được xác minh hoặc mô tả |
|---|---|
| Version | Nhãn phát hành theo quy ước |
| Hash/digest | Danh tính nội dung ở mức byte hoặc đối tượng được băm |
| Chữ ký số | Tính toàn vẹn và danh tính khóa ký theo mô hình tin cậy |
| Provenance | Nguồn và quy trình tạo artifact |
| SBOM | Danh sách thành phần phần mềm trong artifact |

Kết hợp các cơ chế này giúp quy trình phát hành có thể truy vết và kiểm tra được. Không cơ chế nào tự động bảo đảm phần mềm không có lỗi hoặc lỗ hổng; chúng cung cấp bằng chứng để áp dụng chính sách kiểm soát phù hợp.

## 7. Liên kết artifact với mã nguồn và lần build

Một artifact cần có mối liên hệ rõ ràng với mã nguồn đã tạo ra nó. Pipeline có thể lưu commit SHA, repository, build ID và digest trong metadata hoặc release manifest. Khi có sự cố, nhóm có thể đi từ phiên bản đang chạy đến digest, từ digest đến build, rồi từ build đến commit và kết quả kiểm thử.

Ví dụ một bản ghi phát hành minh họa:

~~~yaml
application: checkout
version: 2.4.1
source:
  repository: company/checkout
  commit: 8a31f4c
build:
  id: build-583
  workflow: release-production
artifact:
  reference: registry.example.com/checkout
  digest: sha256:REPLACE_WITH_VERIFIED_DIGEST
  platform: linux/amd64
~~~

Các giá trị trong ví dụ là dữ liệu minh họa. Trong hệ thống thực tế, commit nên được lưu đầy đủ theo định dạng mà hệ thống quản lý mã nguồn sử dụng; digest phải lấy trực tiếp từ kết quả publish đã xác minh. Không nên tự tạo digest hoặc suy ra digest từ tên tag.

Một số hệ thống lưu release manifest như một artifact riêng. Manifest này có thể ghi nhiều thành phần cùng tham gia một release, ví dụ image của API, image của worker, gói frontend và migration. Mỗi thành phần cần định danh riêng để tránh nhầm lẫn giữa phiên bản tổng thể của sản phẩm và phiên bản của từng artifact.

Nếu một lần phát hành gồm nhiều service, chỉ ghi một version chung có thể chưa đủ. Service A có thể chạy image mới trong khi Service B vẫn chạy image cũ. Bản ghi release cần thể hiện đúng tổ hợp artifact được triển khai tại môi trường và thời điểm cụ thể.

## 8. Quy trình từ build đến triển khai theo digest

Một quy trình kiểm soát danh tính artifact có thể được tổ chức theo các bước:

1. **Chọn nguồn:** pipeline checkout commit đã được chấp nhận và lưu commit SHA.
2. **Build:** tạo artifact từ môi trường build được quản lý; lưu build ID và phiên bản công cụ.
3. **Kiểm tra:** chạy test, kiểm tra dependency và quét bảo mật theo chính sách.
4. **Publish:** đẩy artifact vào registry và lấy digest do registry trả về.
5. **Xác minh:** tính hoặc kiểm tra checksum, xác minh chữ ký và provenance nếu quy trình yêu cầu.
6. **Ghi nhận:** tạo release manifest liên kết version, commit, build ID, digest và kết quả kiểm tra.
7. **Triển khai:** cấu hình môi trường đích tham chiếu artifact bằng digest đã xác minh.
8. **Readback:** truy vấn trạng thái runtime hoặc nền tảng điều phối để xác nhận digest thực tế đang chạy khớp với digest dự kiến.
9. **Theo dõi:** lưu kết quả health check, smoke test và chỉ số sau phát hành gắn với release đó.

Điểm quan trọng là bước readback sau triển khai. Pipeline có thể gửi yêu cầu deploy thành công nhưng workload vẫn đang chạy phiên bản cũ do rollout chưa hoàn tất, cache, lỗi pull image hoặc cấu hình chưa được áp dụng. Cần đọc trạng thái từ môi trường đích để xác nhận kết quả thực tế.

Quy trình cũng nên kiểm soát quyền ghi vào registry. Chỉ pipeline phát hành được phép đẩy artifact vào repository production; các tag release nên được bảo vệ khỏi ghi đè nếu nền tảng hỗ trợ. Những thay đổi quyền hoặc chính sách registry cần được ghi nhận và rà soát.

## 9. Build có thể tái lập và sự khác biệt giữa các lần build

Hai lần build từ cùng commit không nhất thiết tạo ra cùng checksum. Kết quả có thể khác vì:

- Dependency được lấy theo phiên bản linh động hoặc repository thay đổi.
- Phiên bản compiler, runtime hoặc công cụ đóng gói khác nhau.
- Timestamp, thứ tự file hoặc metadata môi trường được ghi vào artifact.
- Script build phụ thuộc vào biến môi trường hoặc tài nguyên bên ngoài.
- Một bước build tải nội dung không được khóa phiên bản.

**Reproducible build** là khả năng tái tạo cùng đầu ra khi sử dụng cùng đầu vào và môi trường build được xác định. Để tiến gần mục tiêu này, nhóm có thể khóa dependency, cố định phiên bản toolchain, kiểm soát nguồn tải, chuẩn hóa timestamp và giảm phụ thuộc vào trạng thái máy build.

Reproducible build hữu ích cho kiểm toán và điều tra. Tuy nhiên, nếu quy trình đã build, kiểm thử và ký một artifact cụ thể rồi, triển khai lại chính artifact đó thường đơn giản hơn việc build mới ở từng môi trường. Điều này giữ nguyên mối liên hệ giữa artifact đã kiểm thử và artifact đang chạy.

Nếu cần build lại để điều tra, hãy lưu artifact gốc, môi trường build, log và digest của cả hai lần. Không thay thế artifact đã phát hành chỉ vì lần build mới tạo ra một file cùng tên.

## 10. Lưu trữ, thời hạn và khả năng khôi phục artifact

Nhận diện chính xác artifact chỉ hữu ích nếu có thể truy xuất nó khi cần. Registry và kho package cần chính sách lưu trữ phù hợp với thời gian hỗ trợ phiên bản, yêu cầu kiểm toán và kế hoạch phục hồi.

Nhóm nên cân nhắc:

- Giữ các artifact đang chạy và các bản ổn định trước đó đủ lâu để phục hồi.
- Bảo vệ artifact production khỏi ghi đè hoặc xóa nhầm.
- Phân quyền đọc, publish, xóa và quản trị theo vai trò.
- Lưu metadata, checksum, chữ ký và provenance cùng vòng đời của artifact.
- Có bản sao hoặc cơ chế khôi phục cho registry quan trọng.
- Kiểm tra định kỳ khả năng tải lại artifact đã lưu.

Không nên xóa artifact chỉ dựa trên tuổi của file. Một phiên bản cũ có thể vẫn đang chạy ở một môi trường, được dùng trong quy trình khôi phục hoặc cần cho điều tra sự cố. Trước khi dọn dẹp, hệ thống cần xác định artifact có còn được tham chiếu bởi deployment, release manifest hoặc chính sách lưu giữ hay không.

## 11. Ví dụ: điều tra hai máy chủ chạy cùng tag nhưng khác nội dung

Giả sử hai máy chủ production đều hiển thị image **registry.example.com/checkout:2.4.1**. Sau phát hành, máy chủ A xử lý đơn hàng bình thường nhưng máy chủ B phát sinh lỗi. Nhìn vào tag, người vận hành có thể nghĩ hai máy chủ đang chạy cùng một phiên bản.

Khi kiểm tra digest, nhóm phát hiện:

| Máy chủ | Tag hiển thị | Digest thực tế |
|---|---|---|
| A | **checkout:2.4.1** | **sha256:aaa...** |
| B | **checkout:2.4.1** | **sha256:bbb...** |

Hai digest khác nhau cho thấy hai máy chủ đang tham chiếu đến nội dung image khác nhau. Nhóm truy vết digest **sha256:aaa...** và **sha256:bbb...** về các build ID, commit và thời điểm publish. Kết quả cho thấy tag đã bị cập nhật sau lần triển khai đầu tiên, nên máy chủ A và B tải hai image khác nhau.

Để xử lý, nhóm xác định digest được phê duyệt trong release manifest, triển khai thống nhất digest đó lên các instance, rồi đọc lại trạng thái runtime. Sau khi xác nhận mọi instance chạy cùng digest, nhóm thực hiện smoke test và theo dõi chỉ số nghiệp vụ.

Tình huống này minh họa vì sao cần ghi nhận digest trong hồ sơ phát hành. Tag giúp người vận hành đọc tên phiên bản nhanh; digest giúp xác định nội dung cụ thể mà hệ thống đã nhận.

## 12. Checklist nhận diện và xác minh artifact

Trước khi cho phép một artifact vào môi trường đích, nhóm có thể kiểm tra:

- [ ] Artifact có version theo quy ước và không tái sử dụng version cho nội dung khác.
- [ ] Commit nguồn, build ID và workflow tạo artifact được ghi lại.
- [ ] Checksum hoặc digest được lấy từ kết quả publish đáng tin cậy.
- [ ] Thuật toán băm được thống nhất và còn phù hợp với yêu cầu bảo mật.
- [ ] Giá trị checksum kỳ vọng được bảo vệ khỏi việc bị thay cùng artifact.
- [ ] Chữ ký và provenance được xác minh nếu chính sách phát hành yêu cầu.
- [ ] SBOM gắn với đúng digest khi cần kiểm soát thành phần phụ thuộc.
- [ ] Deployment tham chiếu digest đã được phê duyệt.
- [ ] Readback từ môi trường đích xác nhận digest thực tế đang chạy.
- [ ] Artifact và metadata cần thiết vẫn có thể truy xuất trong thời gian lưu giữ.

Một bản phát hành có thể truy vết cần trả lời được ba điều: nhóm dự định triển khai phiên bản nào, nội dung chính xác của artifact là gì, và bằng chứng nào cho thấy artifact đó được tạo từ nguồn đã được chấp nhận. Phiên bản cung cấp nhãn dễ hiểu, digest nhận diện nội dung, còn chữ ký và provenance bổ sung bằng chứng về nguồn gốc. Khi các thông tin này được gắn xuyên suốt từ build đến readback sau triển khai, việc điều tra lỗi, kiểm toán và phục hồi trở nên đáng tin cậy hơn.
