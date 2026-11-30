# Upload, download, multipart upload và tiếp tục truyền tệp trên Alibaba Cloud OSS

## 1. Bối cảnh và mục tiêu học tập

**Object Storage Service (OSS)** là dịch vụ lưu trữ đối tượng trên Alibaba Cloud. Một ứng dụng Spring Boot chạy trên ECS, nhóm container ACK hoặc function serverless có thể gửi ảnh, tài liệu, video, bản sao lưu và tệp dữ liệu đến OSS thay vì lưu mọi thứ trên ổ đĩa cục bộ. Trong module **CLOUD_PROVIDERS_ALIBABA**, việc truyền tệp đúng cách còn gắn với thiết kế VPC, phân quyền RAM, tích hợp sự kiện, khả năng mở rộng, giám sát và kiểm soát chi phí.

Bài học thuộc chương **Object Storage Service**, trực tiếp giải quyết chủ đề **Upload, download, multipart upload và tiếp tục truyền tệp**. Điểm khó của hệ thống thật không phải chỉ là gọi API thành công một lần: mạng di động có thể mất kết nối khi đang truyền file 8 GiB; client có thể khởi động lại; quyền STS có thể hết hạn; hai phiên upload có thể tranh cùng object key; hoặc backend nhận kết quả thành công nhưng chưa kịp cập nhật cơ sở dữ liệu.

Sau bài học, người học có thể:

1. Phân biệt bucket, object key, region endpoint, object metadata và quyền truy cập.
2. Giải thích các thao tác **PutObject**, **GetObject**, **HeadObject**, **Range GET**.
3. Triển khai đúng tư duy **multipart upload**: Initiate → UploadPart → Complete hoặc Abort.
4. Thiết kế **checkpoint**, **resume**, retry và idempotency cho truyền tệp lớn.
5. Chọn phương án upload/download qua backend hay trực tiếp bằng STS/presigned URL.
6. Xác minh integrity với content length, ETag, checksum, versioning và hash ứng dụng.
7. Tối ưu part size, concurrency, network, chi phí request và dọn part bỏ dở.
8. Thiết kế bài thực hành có các trường hợp upload/download bị gián đoạn nhưng không làm hỏng dữ liệu.

**Lưu ý:** Các tên API mô tả thao tác chính của OSS; tên class, method, tham số SDK, giới hạn part và công thức tính giá có thể khác theo phiên bản SDK, region và thời điểm. Khi viết code production, đối chiếu tài liệu OSS và SDK chính thức thay vì xem pseudocode trong bài là mã nhập trực tiếp.

## 2. Object khác file trên ECS/NAS thế nào?

OSS lưu dữ liệu theo **bucket + object key**. Key có thể chứa dấu gạch chéo giống đường dẫn, chẳng hạn tenants/t-42/reports/2026/report.pdf, nhưng nó là tên object chứ không phải đầy đủ ngữ nghĩa một thư mục POSIX.

Ví dụ:

~~~text
Bucket:         shop-uploads-prod
Region:         region-tuong-ung
Object key:     tenants/t-42/uploads/2026/obj-7f2a/report.pdf
Content-Type:   application/pdf
Content-Length: 8,388,608 bytes
Access:         private
~~~

| Loại lưu trữ | Mô hình truy cập | Thường dùng cho |
| --- | --- | --- |
| **OSS** | API đối tượng theo bucket/key | Ảnh, tài liệu, backup, log archive, artifact |
| **Cloud disk ECS** | Thiết bị khối, tạo filesystem trên OS | OS disk, database volume, dữ liệu ứng dụng cần block semantics |
| **NAS** | Hệ thống tệp chia sẻ qua mạng | File dùng chung nhiều máy, ứng dụng cần NFS/SMB theo cấu hình |
| **Database** | Truy vấn và transaction | Metadata file, trạng thái upload, quyền người dùng |

OSS không mặc nhiên cung cấp read/write tại arbitrary offset của một file POSIX đang mở. **Multipart upload** tạo ra một object hoàn chỉnh từ các part; **Range GET** lấy một đoạn byte từ object đã có. Chúng không biến OSS thành ổ đĩa có thể sửa từng block tùy ý.

Một ứng dụng thường lưu **file payload** trên OSS, đồng thời lưu **metadata nghiệp vụ** trong database: file ID, tenant ID, object key, hash, kích thước, trạng thái quét virus và quyền download. Cách tách này tránh biến một record DB thành nơi chứa nhiều GiB binary data.

## 3. Thành phần và điều kiện trước khi truyền tệp

### 3.1. Bucket, endpoint và tên object

- **Bucket** là không gian chứa object, gắn với một region.
- **Endpoint** quyết định URL OSS mà client/SDK gửi request; cần dùng endpoint đúng region và loại mạng.
- **Object key** là danh tính logic bên trong bucket, cần được sinh và giới hạn theo tenant.
- **Metadata** như Content-Type và Content-Disposition giúp client xử lý file, không phải bằng chứng bảo mật độc lập.
- **Object version** nếu bật versioning giúp quản lý thay đổi, nhưng phải tính đến chi phí các phiên bản cũ.

Ví dụ naming convention:

~~~text
tenants/{tenantId}/uploads/{yyyy}/{mm}/{serverGeneratedFileId}/{safeFilename}

Không nên:
  tenant A được tự đặt key = tenants/tenantB/private.pdf

Nên:
  backend xác thực tenant, sinh random/UUID file ID,
  lưu mapping file ID -> bucket/key trong DB.
~~~

Không tin đường dẫn hoặc filename do client gửi. Dấu chấm, slash, ký tự điều khiển, Unicode lạ, filename quá dài và tên file trùng có thể gây lỗi khi ứng dụng ghép key thành local filesystem path hoặc hiển thị lên UI.

### 3.2. Quyền truy cập

Mặc định nên dùng **private bucket** và phân quyền tối thiểu bằng RAM/policy:

- Backend ECS nên dùng **instance RAM role** hoặc credential ngắn hạn phù hợp.
- Client web/mobile không nhận AccessKey Secret cố định của tổ chức.
- Với direct upload, backend có thể cấp **STS temporary credential** có policy giới hạn hoặc **presigned URL** cho một key/method và thời gian hiệu lực.
- Chỉ cấp quyền cần dùng: upload key được duyệt, download object thuộc người dùng, quản lý multipart trong phạm vi hợp lệ.
- Không đưa credential, Authorization header hoặc presigned URL đầy đủ vào access log/analytics, vì chúng có thể bị dùng lại khi còn hiệu lực.

Cần đối chiếu tên action RAM cụ thể mà OSS yêu cầu cho Initiate/UploadPart/ListParts/Complete/Abort theo phiên bản tài liệu. Không lấy tên API giả định làm quyền RAM chính thức mà chưa kiểm tra bảng mapping quyền.

### 3.3. Kết nối và chi phí

ECS trong cùng region với bucket có thể dùng endpoint nội bộ nếu topology, quyền và dịch vụ cho phép; thiết kế phải kiểm tra cách định tuyến và phí. Truyền qua Internet hoặc giữa nhiều region có độ trễ và chi phí khác. Tải lên từ browser còn chịu ảnh hưởng ISP, mạng di động, NAT, TLS và giới hạn trình duyệt.

Cần bật TLS, timeout phù hợp, retry có giới hạn và quan sát request ID. Không cho rằng endpoint tồn tại nghĩa là mọi VPC hoặc mạng doanh nghiệp tự có đường đến endpoint đó.

## 4. Chọn đường dữ liệu: qua backend hay direct-to-OSS?

### 4.1. Upload qua backend

~~~mermaid
flowchart LR
    User["Browser / Mobile"] --> API["Backend Spring Boot"]
    API --> OSS["OSS private bucket"]
    API --> DB["DB metadata"]
~~~

Backend nhận file rồi stream lên OSS. Phương án này tiện cho nghiệp vụ cần kiểm tra payload tại backend và giữ logic tập trung, nhưng làm backend chịu **hai chặng truyền dữ liệu**: client→backend và backend→OSS. Với file lớn, backend có thể là điểm nghẽn network, CPU, RAM và thời gian request.

**Không tải toàn bộ file nhiều GiB vào heap JVM** chỉ để gọi PutObject. Stream và buffer hữu hạn; kiểm tra giới hạn upload tại reverse proxy, application server, container memory và thời gian timeout.

### 4.2. Direct upload bằng quyền tạm

~~~mermaid
sequenceDiagram
    participant C as Browser/Mobile
    participant A as API xác thực
    participant O as OSS
    participant D as Metadata DB
    C->>A: Xin quyền upload, cung cấp size/type
    A->>A: Kiểm tra user, tenant, quota và policy
    A-->>C: STS tạm thời hoặc signed PUT URL
    C->>O: Upload đúng key, header và quyền
    O-->>C: Kết quả / ETag
    C->>A: Báo phiên upload hoàn thành
    A->>O: HeadObject / verify theo chính sách
    A->>D: Chuyển trạng thái file thành READY
    A-->>C: File ID cho người dùng
~~~

Ở phương án này, API không phải proxy toàn bộ byte. Tuy vậy:

- Backend phải **xác minh OSS** trước khi công nhận file, không tin status success do client gửi.
- Backend cần cấp **key duy nhất** và scope rõ theo tenant; không cấp quyền ghi toàn bucket.
- Cần ràng buộc kích thước, loại nội dung, thời hạn, số lần tạo upload và quota.
- Với multipart browser, cần thiết kế quyền hoặc signed URL **cho các bước multipart**, không chỉ một signed URL PutObject đơn.
- Bucket CORS chỉ điều khiển truy cập từ trình duyệt theo origin; **CORS không phải cơ chế xác thực**.

### 4.3. Download qua backend hoặc bằng signed URL

Backend có thể trả file stream sau khi kiểm tra quyền, hoặc cấp **presigned GET URL** để client tải trực tiếp từ OSS. Signed URL có thời hạn và gắn với phương thức/điều kiện ký phù hợp; ai cầm URL hợp lệ có thể dùng nó như một bearer capability. Đừng lưu URL vào log chia sẻ, đừng trả signed URL của tenant khác, và cân nhắc header Content-Disposition cho tài liệu download.

## 5. Upload một request: PutObject

**PutObject** ghi nội dung một object trong một lần truyền. Đây là cơ chế đơn giản khi kích thước file nằm trong giới hạn của API/SDK và kết nối đủ ổn định.

### 5.1. Các bước thực hiện

1. Xác thực người dùng và kiểm tra quyền upload.
2. Xác định bucket/region và sinh object key do server quản lý.
3. Kiểm tra file size, content policy, dung lượng theo quota và ghi trạng thái **PENDING** vào DB.
4. Mở stream dữ liệu và dùng SDK gọi **PutObject**.
5. SDK ký request bằng credential hợp lệ, xử lý timeout/retry theo cấu hình.
6. Nếu thành công, ghi request ID, object ETag và metadata cần thiết.
7. Xác minh kích thước/checksum theo yêu cầu, sau đó chuyển trạng thái nghiệp vụ sang **READY**.

~~~text
function uploadSmallFile(user, stream, metadata):
    authorize(user, "upload")
    enforceSizeAndContentPolicy(metadata)
    objectKey = generateUniqueKey(user.tenantId)

    saveUploadRecord(status="PENDING", key=objectKey)

    response = oss.putObject(
        bucket=privateBucket,
        key=objectKey,
        body=stream,
        contentType=metadata.contentType
    )

    objectInfo = oss.headObject(privateBucket, objectKey)
    assert objectInfo.size == metadata.expectedSize
    verifyIntegrityIfRequired(objectInfo)

    markReady(objectKey, response.requestId)
    return opaqueFileId()
~~~

Đoạn trên là **pseudocode**, không phải chữ ký method thực của một SDK cụ thể. Hệ thống production còn cần xử lý lỗi ghi DB sau khi OSS đã ghi thành công, xung đột phiên, sự khác nhau giữa ETag và checksum, điều kiện overwrite và cách phục hồi khi response bị mất.

### 5.2. Gián đoạn PutObject

Nếu kết nối bị ngắt giữa một PutObject lớn, cách thường gặp là retry **cả request**. Không tự giả định một TCP connection mới tiếp tục từ byte cuối của request cũ.

Ví dụ file 2 GiB mất mạng sau khi gần xong: retry PutObject có thể phải truyền lại 2 GiB. Đó là lý do nên chọn multipart cho file lớn, đường truyền có tỷ lệ lỗi cao hoặc tác vụ cần pause/resume.

### 5.3. Khác biệt với AppendObject

OSS có API **AppendObject** cho các trường hợp append được hỗ trợ. Nó không đồng nghĩa multipart upload và có những điều kiện riêng về kiểu object, vị trí append, khả năng cập nhật và tính tương thích với các tính năng khác. Không dùng AppendObject để thay thế resume multipart chỉ vì muốn nối dữ liệu ở cuối một object.

## 6. Download một lần: GetObject

**GetObject** đọc object được phép truy cập. Một ứng dụng có thể stream response, ghi file ra ổ đĩa, hoặc trả signed URL để client download trực tiếp.

### 6.1. Download vào file tạm

Để tránh biến một file bị ngắt thành “file hoàn tất”:

1. Đọc HeadObject nếu cần để biết Content-Length, ETag, version/metadata.
2. Tạo **file tạm** trong nơi có đủ dung lượng.
3. Download/stream từng chunk, kiểm tra lỗi và timeout.
4. Xác minh tổng số byte và checksum đáng tin cậy nếu có.
5. Đồng bộ ghi và đổi tên file tạm sang tên đích trong cùng filesystem, khi nền tảng hỗ trợ atomic rename.
6. Chỉ sau khi hoàn tất mới ghi trạng thái file ở ứng dụng thành **VERIFIED**.

~~~text
report.pdf.part     <- file tạm, không được phục vụ như file hoàn tất
report.pdf          <- chỉ xuất hiện sau khi xác minh thành công
~~~

Với file lớn, nên stream/chunk thay vì đọc toàn bộ vào memory. Nếu download trùng tên, áp dụng quy tắc overwrite và versioning có chủ đích; không ghi đè file quan trọng khi chưa xác định đúng đối tượng.

### 6.2. Download bằng signed URL

Một client HTTP có thể dùng URL GET do backend đã cấp:

~~~bash
# Thí dụ trong sandbox; biến môi trường chứa signed URL đã được cấp phép.
# Không bật chế độ debug ghi lộ token hoặc đặt URL vào source control.
curl --fail --location \
     --output report.pdf.part \
     "$SIGNED_GET_URL"
~~~

Lệnh trên chỉ tạo file tạm theo tên chỉ định; không tự xác minh hash hoặc rename. Không dùng URL còn hiệu lực trong ví dụ đăng công khai.

### 6.3. HeadObject và metadata

HeadObject cho phép kiểm tra thuộc tính mà không cần tải body, theo quyền:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| **Content-Length** | Kích thước object, dùng xác định phạm vi download |
| **ETag** | Validator/token có thể dùng khi kiểm tra thay đổi |
| **Last-Modified** | Thời điểm thay đổi metadata theo dịch vụ |
| **Version ID** | Khóa phiên bản khi bucket/versioning và API hỗ trợ |
| **Content-Type** | Kiểu nội dung được khai báo, không thay kiểm tra payload |
| **Content-Disposition** | Cách trình duyệt xử lý download |
| **Checksum/CRC64 hoặc custom metadata** | Tham chiếu kiểm tra toàn vẹn theo cơ chế đã thiết kế |

Một HEAD thành công **không khóa** object mãi mãi. Nếu key có thể bị overwrite giữa HEAD và GET, cần conditional request, version ID hoặc object key bất biến để bảo vệ download.

## 7. Download từng đoạn byte: Range GET

**Range GET** là cơ sở để tiếp tục download sau ngắt mạng hoặc tải nhiều đoạn song song. HTTP Range yêu cầu một khoảng byte có vị trí xác định.

Ví dụ request lý thuyết lấy **1 MiB đầu**:

~~~http
GET /object-key HTTP/1.1
Host: bucket-endpoint.example.invalid
Range: bytes=0-1048575
Authorization: [OSS signature generated by SDK]
~~~

Server hỗ trợ trả **206 Partial Content** cùng phạm vi:

~~~http
HTTP/1.1 206 Partial Content
Content-Range: bytes 0-1048575/8388608
Content-Length: 1048576
ETag: "[opaque-etag]"
~~~

Hai khối HTTP chỉ mô tả hình dạng giao tiếp, **không phải request OSS thật có chữ ký hợp lệ**. Dùng SDK với credential/URL đã ký đúng endpoint thay vì ghép header thủ công trong production.

### 7.1. Công thức chia range

Với object size **S**, chunk size **C**, segment i bắt đầu từ 0:

\[
start_i=iC,\qquad end_i=\min((i+1)C-1,S-1)
\]

Tổng segment:

\[
N=\left\lceil\frac{S}{C}\right\rceil
\]

Ví dụ object **8 MiB**, chunk **1 MiB**:

| Segment | Byte bắt đầu | Byte kết thúc, bao gồm | Độ dài |
| --- | ---: | ---: | ---: |
| 0 | 0 | 1.048.575 | 1 MiB |
| 1 | 1.048.576 | 2.097.151 | 1 MiB |
| 2 | 2.097.152 | 3.145.727 | 1 MiB |
| 7 | 7.340.032 | 8.388.607 | 1 MiB |

Nếu start ≥ S thì đoạn đó không tồn tại. Với tệp lớn, dùng integer 64-bit hoặc kiểu đủ rộng để tránh tràn số khi tính offset.

### 7.2. Không append mù quáng response

Client phải kiểm tra:

- Response có đúng **206** cho partial range mong đợi không.
- **Content-Range** có đúng byte start/end/total không.
- Số byte nhận có bằng độ dài range không.
- **ETag/version** có nhất quán với object ban đầu không.
- Chunk đã ghi đúng offset chưa.
- Tổng file cuối có size/checksum phù hợp không.

**Nếu server trả 200 OK** thay cho range đã yêu cầu, có thể body chứa **toàn bộ object**. Không append body đó vào những byte đã tải trước vì sẽ làm hỏng file. Cần dừng để xác minh và quyết định tải lại.

## 8. Multipart upload giải quyết vấn đề gì?

**Multipart upload** chia file thành nhiều part, cho phép gửi độc lập, có thể song song, sau đó yêu cầu OSS ghép chúng thành **một object cuối**.

~~~mermaid
flowchart LR
    F["Local file lớn"] --> SPLIT["Chia part và lập kế hoạch"]
    SPLIT --> P1["Part 1"]
    SPLIT --> P2["Part 2"]
    SPLIT --> P3["Part 3"]
    P1 --> OSS["OSS multipart session"]
    P2 --> OSS
    P3 --> OSS
    OSS --> COMPLETE["CompleteMultipartUpload"]
    COMPLETE --> OBJ["Một object hoàn chỉnh"]
~~~

**Lợi ích:**

- Nếu part 7 lỗi, chỉ thử lại part 7 thay vì truyền lại toàn file.
- Upload song song có thể cải thiện throughput khi đường truyền cho phép.
- Có thể lưu **upload ID + part ETag/checkpoint** để tiếp tục sau restart.
- Có khả năng truyền object vượt giới hạn của single PUT theo quy định OSS.

**Đánh đổi:**

- Phải quản lý uploadId, part number, ETag, retry và completion.
- Nhiều request hơn, checkpoint và trạng thái phức tạp.
- Các part bỏ dở chiếm tài nguyên và có thể phát sinh chi phí.
- Nếu file nguồn đổi khi đang upload, các part cũ và mới có thể bị trộn.
- Concurrency cao không bảo đảm nhanh hơn khi client/OSS/network bị nghẽn.

### 8.1. Multipart khác tự lưu nhiều object

~~~text
Multipart do OSS quản lý:
  một bucket + key + uploadId
  part 1 + part 2 + part 3
  CompleteMultipartUpload
  => một object tên reports/big.zip

Tự chia file thành nhiều object:
  reports/big.zip.part1
  reports/big.zip.part2
  reports/big.zip.part3
  => ba object riêng; ứng dụng phải lưu manifest và tự ghép
~~~

Hai thiết kế không thay thế nhau. Trong multipart, OSS tạo một object có key đã chọn khi completion thành công.

## 9. API và vòng đời của multipart upload

Các thao tác cốt lõi:

1. **InitiateMultipartUpload:** bắt đầu upload với bucket/key; nhận **uploadId**.
2. **UploadPart:** gửi phần dữ liệu có **partNumber** và uploadId; nhận **ETag** của part.
3. **ListParts:** hỏi những part đã lưu trên server, hữu ích khi resume.
4. **CompleteMultipartUpload:** gửi danh sách partNumber/ETag đã xác nhận, theo đúng thứ tự và yêu cầu của OSS.
5. **AbortMultipartUpload:** hủy phiên dở, yêu cầu xóa các part của phiên đó.
6. **ListMultipartUploads:** xem các phiên dở theo quyền và khả năng API.

~~~mermaid
sequenceDiagram
    participant C as Client/OSS SDK
    participant O as OSS
    C->>O: InitiateMultipartUpload(bucket,key)
    O-->>C: uploadId
    par Upload song song
      C->>O: UploadPart(1,uploadId,bytes1)
      O-->>C: ETag1
    and
      C->>O: UploadPart(2,uploadId,bytes2)
      O-->>C: ETag2
    and
      C->>O: UploadPart(3,uploadId,bytes3)
      O-->>C: ETag3
    end
    C->>O: CompleteMultipartUpload([1,e1],[2,e2],[3,e3])
    O-->>C: Object hoàn tất
~~~

| Định danh | Dùng để làm gì? |
| --- | --- |
| Bucket | Kho chứa object |
| Object key | Tên object cuối sẽ được tạo |
| uploadId | Định danh phiên multipart, khác object key |
| partNumber | Số thứ tự logic của part |
| Part ETag | Token trả về khi upload part thành công |
| Local checksum/fingerprint | Bảo đảm part thuộc đúng phiên bản file nguồn |
| Object version/ETag | Thông tin của object sau hoàn tất |

### 9.1. Part có thể gửi không theo thứ tự

Các worker có thể hoàn tất part 3 trước part 1. Nhưng danh sách cung cấp lúc **CompleteMultipartUpload** cần theo **partNumber tăng dần**, kèm đúng ETag:

~~~text
Thứ tự part trả lời:   3, 1, 2
Complete request:      (1,etag1), (2,etag2), (3,etag3)
~~~

Khi upload lại một part cùng partNumber trong cùng phiên, part được lưu sau có thể thay thế part trước đó theo semantics OSS. Cần lưu ETag cuối cùng đúng với bytes sẽ ghép.

### 9.2. Phân biệt Complete và Abort

- **Complete** tạo object cuối từ các part hợp lệ.
- **Abort** hủy một phiên multipart chưa hoàn tất và giải phóng part theo cơ chế OSS.
- **DeleteObject** xóa/đánh dấu xóa object đã tạo, không thay thế Abort.
- Khi một phiên Complete bị timeout, object cuối **có thể đã được tạo** dù client chưa nhận response. Phải kiểm tra object cuối và trạng thái phiên thay vì tự động Abort một cách mù quáng.

Các part đang gửi đồng thời khi Abort có thể tạo race; ứng dụng nên ngừng worker, xử lý những request đang bay và xác minh trạng thái theo API.

## 10. Chọn part size và concurrency

Multipart có giới hạn về **số part**, **kích thước part nhỏ nhất/lớn nhất**, và **kích thước object cuối** theo OSS. Cần xem tài liệu hiện hành/SDK vì cấu hình không hợp lệ có thể làm Complete thất bại.

### 10.1. Tính số part

File **8 GiB**, mỗi part **16 MiB**:

\[
S=8\times1024=8192\ \text{MiB},\quad N=\left\lceil\frac{8192}{16}\right\rceil=512
\]

Nếu chọn part **64 MiB**:

\[
N=\left\lceil\frac{8192}{64}\right\rceil=128
\]

Part lớn hơn làm giảm request count và checkpoint overhead nhưng khi part gần xong thất bại, lượng dữ liệu retry lớn hơn. Part cuối có thể nhỏ hơn các part khác theo quy tắc API được hỗ trợ; xác minh mức tối thiểu áp dụng cho part không cuối.

### 10.2. Concurrency không phải càng cao càng tốt

| Concurrency | Tác động có thể có | Đánh đổi |
| --- | --- | --- |
| 1 | Đơn giản, dễ debug | Không tận dụng được nhiều TCP connection ở đường RTT cao |
| 2–4 | Điểm khởi đầu thử nghiệm thường hợp lý | Tăng connection và buffer |
| 8–16 | Có thể tăng throughput với file lớn | Dễ chạm network/CPU, rate limit hoặc memory |
| Rất lớn | Không mặc nhiên hiệu quả | Tăng timeout, contention, request và chi phí |

Một client upload 10 GiB, throughput đo được 40 MiB/s, có thời gian payload lý tưởng:

\[
T_{\text{ideal}}=\frac{10\times1024}{40}=256\ \text{giây}
\]

Đây là số lý thuyết, chưa tính initiate, completion, TLS, RTT, retry, checksum, giới hạn OSS và phía client.

### 10.3. Buffer và memory

Nếu mỗi worker buffer một part 64 MiB và có 8 worker, chỉ riêng buffer payload đã có thể chiếm khoảng **512 MiB**, chưa tính SDK, TLS, hệ điều hành và ứng dụng. Một SDK hỗ trợ streaming per-part có thể giảm nhu cầu buffer; phải đo memory thật.

Đặc biệt trong Spring Boot hoặc container có memory limit thấp, không nên thiết kế multipart theo kiểu đọc toàn bộ file + toàn bộ các part vào heap.

## 11. Toàn vẹn dữ liệu: ETag không phải checksum vạn năng

### 11.1. ETag cho part và ETag cho object

**ETag của part** là token OSS trả khi UploadPart thành công; token đó được gửi lại trong Complete. **ETag object cuối** không nên mặc định là **MD5 của toàn bộ file**, nhất là multipart hoặc khi có cơ chế mã hóa/khác biệt SDK.

Phân biệt:

- **Content-Length:** kích thước object/part.
- **Content-MD5:** giá trị kiểm tra nội dung tại API hỗ trợ.
- **CRC64/SDK checksum:** một cơ chế toàn vẹn theo API OSS và SDK hỗ trợ.
- **ETag:** định danh/validator phù hợp với ngữ nghĩa dịch vụ, không thay cho SHA-256 end-to-end trong mọi trường hợp.
- **SHA-256 ứng dụng:** có thể do producer và hệ thống tin cậy tính riêng để so nội dung nguyên vẹn.
- **Version ID:** giúp chọn đúng phiên bản object nếu versioning bật và được dùng nhất quán.

### 11.2. Quy trình xác minh chặt chẽ

1. Xác định độ dài và **fingerprint** của file nguồn trước upload; nếu cần bảo mật/toàn vẹn cao, tính SHA-256.
2. Đảm bảo mọi part được đọc từ đúng phiên bản nguồn đó.
3. Kiểm tra kết quả UploadPart và lưu ETag part.
4. Sau Complete, HEAD object để xác minh size, metadata/version.
5. Nếu cần đảm bảo **bit-for-bit**, dùng checksum tin cậy: tính lại khi download hoặc xác minh bằng cơ chế checksum mà OSS/SDK thực sự cung cấp.
6. Chỉ công bố file cho người dùng hoặc downstream khi trạng thái nghiệp vụ chuyển thành **VERIFIED**.

Custom metadata do client tự gửi (ví dụ x-oss-meta-sha256) **không tự chứng minh payload đúng** nếu bên tin cậy chưa xác minh. Một đối tượng độc hại có thể ghi metadata sai cùng nội dung sai.

### 11.3. Overwrite và versioning

Nếu user A và B cùng upload vào một key, object vừa hoàn tất có thể bị thay thế bởi lần ghi sau. Phương án bền vững:

- Mỗi phiên/file có **key bất biến** hoặc ID do server sinh.
- Bật **versioning** nếu cần lưu nhiều bản và đủ điều kiện sản phẩm.
- Dùng conditional operations nếu SDK/API hỗ trợ và quy tắc nghiệp vụ yêu cầu.
- Metadata DB có state machine và ràng buộc uniqueness cho file ID.
- Chỉ cho phép backend/tenant được ủy quyền truy cập đúng prefix.

Không coi tên file gốc mà người dùng nhập là danh tính duy nhất của nội dung.

## 12. Resumable upload: lưu checkpoint và tiếp tục

**Resumable upload** dựa trên cơ chế multipart và **trạng thái bền vững**: nếu một số part đã thành công trước khi mạng mất, client có thể tải tiếp những part còn thiếu thay vì làm lại toàn file.

### 12.1. Cần lưu checkpoint gì?

| Trường | Mục đích |
| --- | --- |
| Bucket, region, endpoint | Tránh resume sang nhầm nơi |
| Object key | Xác định đúng đích |
| uploadId | Chỉ đúng phiên multipart chưa hoàn tất |
| Total file size | Phát hiện nguồn đổi độ dài |
| Part size và mapping offset | Tính part number, range và kế hoạch |
| Completed partNumber → ETag | Biết part nào OSS đã nhận |
| Local fingerprint | Xác định file nguồn có còn cùng nội dung không |
| State, timestamps, owner | Kiểm soát resume, TTL và phân quyền |
| Business file ID | Liên kết tiến trình OSS với trạng thái nghiệp vụ |

**Không lưu AccessKey Secret hoặc URL ký trước còn hiệu lực dài hạn trong checkpoint.** Bản ghi uploadId/checkpoint cũng cần được bảo vệ vì có thể bị lạm dụng nếu kết hợp với credential có quyền.

### 12.2. State machine gợi ý

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> INITIATED: Initiate
    INITIATED --> UPLOADING: Gửi part
    UPLOADING --> PAUSED: Mạng hoặc process lỗi
    PAUSED --> RECONCILING: Load checkpoint + ListParts
    RECONCILING --> UPLOADING: Gửi part còn thiếu
    UPLOADING --> COMPLETING: Tất cả part hợp lệ
    COMPLETING --> COMPLETE: Complete + verify
    INITIATED --> ABORTED: Hủy
    UPLOADING --> ABORTED: Stop workers và Abort
    PAUSED --> ABORTED: Abort
    COMPLETE --> [*]
    ABORTED --> [*]
~~~

Đây là trạng thái do **ứng dụng thiết kế**, không phải enum chính thức của OSS. Trạng thái COMPLETING đặc biệt quan trọng: request Complete có thể thành công ở server nhưng response bị mất ở client.

### 12.3. Thuật toán khôi phục ở mức logic

~~~text
function resumeUpload(localFile, checkpoint, authorizedUser):
    authorizeUserOwnsCheckpoint(authorizedUser, checkpoint)
    assert fingerprint(localFile) matches checkpoint.sourceFingerprint
    assert checkpoint.bucket and checkpoint.key are approved

    remoteParts = oss.listParts(bucket, key, checkpoint.uploadId)
    plan = splitIntoParts(localFile.size, checkpoint.partSize)

    for part in plan:
        if remoteParts contains validPart(part)
           and localCheckpointConfirmsSourceVersion(part):
            use remote ETag
        else:
            data = readExactRange(localFile, part.start, part.end)
            result = uploadPartWithBoundedRetry(
                key, uploadId, part.number, data
            )
            saveCheckpointAtomically(part.number, result.ETag)

    orderedParts = sortByPartNumber(allVerifiedParts)
    result = oss.completeMultipartUpload(key, uploadId, orderedParts)
    verifyFinalObjectAndContent(result, localFile, checkpoint)
    setBusinessStatus("READY")
~~~

Đây là pseudocode; cách gọi thật phụ thuộc SDK. Không coi partNumber tồn tại trong ListParts là đủ chứng minh part đó thuộc **file nguồn hiện tại**. Cần so độ dài, fingerprint và dữ liệu/validator liên quan; nếu file nguồn đổi, phải hủy hoặc tạo phiên mới theo chính sách.

### 12.4. Nếu checkpoint và OSS không khớp?

Có thể:

- OSS nhận thành công part, nhưng client crash **trước khi ghi ETag**.
- Checkpoint ghi part hoàn tất, nhưng bị sửa, hỏng hoặc chưa đồng bộ bền vững.
- UploadId đã được Abort hoặc quá hạn.
- Một worker khác đã upload lại cùng partNumber.
- Complete thành công nhưng client nhận timeout và vẫn tưởng đang ở trạng thái UPLOADING.

Cách xử lý an toàn là **reconcile**: kiểm tra ListParts, metadata file nguồn, uploadId và object hoàn tất trước khi quyết định làm gì tiếp. Nếu thiếu thông tin để chứng minh tính nhất quán, ưu tiên khởi tạo phiên mới và dọn phiên cũ theo quyền, không ghép dữ liệu mơ hồ.

### 12.5. Khôi phục trong môi trường container/serverless

Checkpoint lưu trên local disk của ECS có thể sống qua restart ứng dụng nhưng không mặc nhiên qua việc ECS bị thay. Với ACK pod hoặc serverless function, local filesystem thường không được bảo đảm bền vững qua phiên.

Cần thiết kế:

- Upload session record trong DB/Redis có durability thích hợp hoặc storage bền vững.
- Client giữ một opaque upload session ID do backend cấp, không tự cấp quyền từ uploadId.
- ListParts để kiểm tra server-side truth khi cần.
- Lease/lock/idempotency để hai worker không cùng Complete hoặc ghi nhầm part.
- Cleanup TTL và Abort cho upload không hoạt động lâu.
- Khả năng cấp lại STS/signed URL khi credential hết hạn mà **không làm mất uploadId** còn hợp lệ.

## 13. Resumable download: tiếp tục tải về mà không trộn phiên bản

Khác với multipart upload (ghép các part được ghi lên OSS), **resumable download** có thể dùng **Range GET** để chỉ tải những byte còn thiếu từ một object đã hoàn chỉnh.

### 13.1. Ví dụ client đã tải 600 MiB của file 1 GiB

Giả sử:

~~~text
Remote object size: 1,073,741,824 bytes (1 GiB)
Local temp size:      629,145,600 bytes (600 MiB)

Đoạn cần tiếp tục:
Range: bytes=629145600-1073741823
Expected remaining: 444,596,224 bytes (424 MiB)
~~~

Không append tự động nếu local file chưa được xác minh, chẳng hạn file tạm bị hỏng giữa chừng hoặc là dữ liệu của lần tải trước.

### 13.2. Kiểm tra tính ổn định object trước khi resume

Một kế hoạch an toàn:

1. Lúc bắt đầu, đọc metadata từ HeadObject: size, ETag, Last-Modified, version ID nếu dùng.
2. Ghi checkpoint chứa bucket, key, object identity/version, size, đường dẫn tệp tạm và danh sách chunk đã hoàn thành.
3. Khi resume, HEAD lại hoặc sử dụng version ID/conditional read để xác nhận đang tải **cùng nội dung logic**.
4. Nếu object đã thay đổi, dừng resume hoặc tạo file tạm mới; không nối byte của hai phiên bản.
5. Gửi GET với Range từ byte còn thiếu, có điều kiện ETag/If-Match hoặc versioning khi SDK/API hỗ trợ.
6. Xác nhận HTTP **206**, Content-Range, total size, byte count.
7. Ghi đúng offset; cập nhật checkpoint sau khi dữ liệu đã được ghi bền vững theo yêu cầu.
8. Khi đủ byte, kiểm tra checksum và đổi tên file tạm sang tên cuối.

**Điểm khó TOCTOU (time-of-check/time-of-use):** object có thể thay đổi giữa HEAD và GET. Dùng object key bất biến hoặc tải theo version ID cụ thể là cách hạn chế rủi ro. Nếu API/SDK hỗ trợ conditional GET, dùng đúng cơ chế đó để server từ chối khi validator không phù hợp.

### 13.3. Download song song theo Range

Các chunk khác nhau có thể được tải đồng thời, nhưng **không để hai worker ghi đè chồng lên một offset**. Một triển khai có thể:

- Phân hoạch các đoạn [start, end] không chồng lấp.
- Mỗi worker tải một đoạn và xác minh Content-Range.
- Dùng file tạm preallocated và cơ chế ghi theo offset (chẳng hạn random-access file hoặc pwrite tương đương).
- Ghi checkpoint/bitmap những chunk đã hoàn tất.
- Chỉ công bố file cuối khi toàn bộ chunk hợp lệ và checksum đạt.

~~~text
Object 8 MiB, chunk 1 MiB:

Worker 1: bytes 0-1048575        -> file.tmp offset 0
Worker 2: bytes 1048576-2097151  -> file.tmp offset 1048576
Worker 3: bytes 2097152-3145727  -> file.tmp offset 2097152
...
Worker 8: bytes 7340032-8388607  -> file.tmp offset 7340032

Một chunk lỗi -> retry riêng chunk đó.
Không ghi report.pdf cho tới khi mọi chunk đã VERIFIED.
~~~

### 13.4. Pseudocode download có resume

~~~text
function resumeDownload(bucket, key, localTemp, checkpoint):
    remote = oss.headObject(bucket, key)
    assert remote.size == checkpoint.expectedSize

    if versionOrValidatorChanged(remote, checkpoint):
        failSafely("Remote object changed; start new download")

    for range in missingRanges(checkpoint.chunkBitmap):
        response = oss.getObject(
            bucket, key,
            range = (range.start, range.end),
            versionOrConditionalValidator = checkpoint.objectIdentity
        )
        assert response.status == 206
        assert response.contentRange == range.expectedContentRange
        data = readExactBytes(response.stream, range.length)
        writeAtOffset(localTemp, range.start, data)
        persistCheckpointAfterDurableWrite(range)

    verifyTotalSizeAndContentChecksum(localTemp)
    atomicRename(localTemp, finalPath)
    markDownloadVerified()
~~~

Pseudocode không thể chạy trực tiếp. Một SDK có chức năng resumable download thường đã triển khai các bước range/checkpoint cơ bản; nên ưu tiên API của SDK ổn định thay vì tự xây download manager khi không có yêu cầu đặc biệt.

### 13.5. Trường hợp Range không thể được đáp ứng

Một HTTP server có thể trả lỗi phạm vi không hợp lệ (thường là **416 Range Not Satisfiable**), hoặc trả 200 thay cho partial content theo trường hợp cụ thể. Với object storage khác storage class hoặc trạng thái chưa restore, việc đọc cũng có điều kiện riêng.

Ứng dụng phải xử lý có chủ đích:
- Kiểm tra lại size và version.
- Nếu local size bằng remote size, **vẫn phải verify**, không tự kết luận file hoàn chỉnh.
- Nếu local size lớn hơn remote size, bỏ checkpoint cũ hoặc xử lý phục hồi.
- Nếu object ở archive tier cần restore, thực hiện luồng restore trước khi download theo chính sách dịch vụ.
- Không tiếp tục blindly append khi server từ chối Range hoặc trả body toàn object.

## 14. Dùng OSS SDK hay tự thực hiện multipart?

SDK chính thức cho những ngôn ngữ được hỗ trợ thường cung cấp các thao tác upload/download, multipart và một số cơ chế **resumable transfer**. Tên helper và cấu hình như multipart threshold, part size, checkpoint store hoặc số worker thay đổi theo phiên bản SDK.

### 14.1. Khi nên dùng SDK resumable transfer

Ưu tiên SDK khi:
- Muốn tránh tự triển khai logic signature, retry, chia part, ETag và checkpoint.
- Backend hoặc client được SDK hỗ trợ.
- Checkpoint cục bộ đủ cho yêu cầu, hoặc SDK cho phép tích hợp checkpoint store thích hợp.
- Tính năng đã được test với loại file, endpoint, credential và platform đang dùng.

Tuy nhiên, **SDK resumable không thay quản trị nghiệp vụ**: vẫn cần tenant authorization, file ID, quota, xác minh object, trạng thái DB, chống upload trùng và dọn bản ghi bỏ dở.

### 14.2. Khi cần tự xây orchestrator multipart?

Có thể cần orchestrator riêng nếu:
- Browser/mobile upload trực tiếp bằng các URL ký riêng từng part.
- Cần pause/resume trên nhiều thiết bị hoặc nhiều phiên đăng nhập.
- Backend kiểm soát quota và permission cho từng phiên.
- Muốn dàn part qua nhiều worker và lưu trạng thái trong DB.
- Cần kết hợp quét malware, nội dung do người dùng gửi và workflow phê duyệt.
- Cần upload file rất lớn trong mạng chập chờn nhưng vẫn duy trì một business session.

Trong trường hợp đó, hãy sử dụng **OSS SDK cho từng API** và tự quản lý state machine, không tự viết thuật toán ký request nếu SDK đã hỗ trợ.

### 14.3. Ví dụ bản mô tả cấu hình

~~~yaml
# BẢN THIẾT KẾ - KHÔNG PHẢI YAML NHẬP TRỰC TIẾP VÀO OSS.
transfer:
  bucket: shop-uploads-prod
  region: region-phu-hop
  key_prefix: tenants/{tenantId}/uploads/{fileId}/
  access: private
  use_temporary_credentials: true
  use_tls: true

upload:
  single_put_threshold_mib: 32
  multipart_part_size_mib: 16
  max_parallel_parts: 4
  retry_limit_per_part: 5
  checkpoint_location: durable-session-store
  verify_source_fingerprint: true
  verify_final_object: true

download:
  range_chunk_size_mib: 8
  max_parallel_chunks: 4
  temp_file_suffix: .part
  pin_version_or_validator: true
  verify_checksum_before_publish: true

cleanup:
  abandoned_session_ttl_hours: 24
  abort_incomplete_multipart: true
  retention_policy: reviewed
~~~

Mọi giá trị threshold/part size/concurrency ở đây đều là **giả định để thảo luận**; kiểm tra giới hạn OSS và yêu cầu ứng dụng trước khi dùng. Mục retention và cleanup cần đối chiếu lifecycle rule đang cấu hình tại bucket.

### 14.4. Tích hợp với Spring Boot ở mức trách nhiệm

Một thiết kế Spring Boot có thể chia các thành phần:

~~~text
UploadController
  - Xác thực user, nhận metadata, tạo upload session
  - Không trao toàn quyền bucket cho client

TransferService
  - Chọn single PUT hay multipart
  - Tạo short-lived credentials hoặc signed URL
  - Điều phối uploadId, part status, Complete/Abort
  - Xác minh final object và cập nhật business state

UploadSessionRepository
  - Lưu owner, key, uploadId, partSize, state, version, timestamps
  - Đảm bảo idempotency và transaction/lease hợp lệ

ObjectValidationWorker
  - Kiểm tra checksum, MIME/magic bytes, malware scan nếu cần
  - Chỉ đánh dấu object dùng được khi đã xác minh

CleanupWorker
  - Hết hạn session bỏ dở, dọn multipart, kiểm tra orphan data
~~~

Một hệ thống thực tế cũng cần API để tra cứu trạng thái upload/download và trả thông tin lỗi có thể xử lý cho client.

## 15. Lỗi mạng, retry và tính idempotent

Một request bị timeout **không chứng minh server chưa thực hiện thao tác**. Với multipart, một UploadPart có thể thành công ở OSS nhưng client không nhận được response. Với Complete, object cuối có thể đã được tạo trước khi request timeout ở phía client.

### 15.1. Phân loại lỗi

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Kết nối ngắt giữa UploadPart | Mạng mất, client bị dừng | Retry part đó với cùng bytes sau khi xác minh trạng thái |
| HTTP 429 hoặc thông báo throttling | Vượt tốc độ request hoặc giới hạn dịch vụ/tài khoản | Exponential backoff + jitter, giảm concurrency, xem quota |
| HTTP 5xx | Lỗi tạm thời của dịch vụ/đường truyền | Retry có giới hạn, tôn trọng thông tin retry nếu có |
| HTTP 403 | Thiếu quyền, token hết hạn, policy không phù hợp | Kiểm tra RAM/STS/URL, không retry vô hạn |
| SignatureDoesNotMatch | Sai ký, header, method, endpoint hoặc signed URL bị sửa | Tái tạo request/signature đúng, kiểm tra time skew |
| RequestTimeTooSkewed | Đồng hồ client lệch quá mức | Đồng bộ thời gian hệ thống và kiểm tra thời hạn credential |
| NoSuchUpload / uploadId invalid | Phiên đã Abort/Complete hoặc ID sai | Reconcile, xác minh object cuối, bắt đầu phiên mới nếu cần |
| InvalidPart / InvalidPartOrder | Part thiếu/ETag sai/thứ tự sai | ListParts, sắp xếp đúng, upload lại part cần thiết |
| HeadObject 404 | Sai bucket/key/version hoặc object chưa tồn tại | Kiểm tra endpoint, phân quyền và trạng thái completion |
| Range 416 hoặc 200 bất thường | Range không hợp lệ hoặc object thay đổi | Kiểm tra size/version, không append mù quáng |
| Client OOM | Buffer quá nhiều part/chunk | Giảm concurrency/part size, dùng streaming |
| Quá dung lượng local disk | File tạm download lớn | Kiểm tra free space/quota trước khi bắt đầu |
| Complete timeout | Response mất, object có thể đã hoàn tất | HEAD theo key/version/manifest, không Complete/Abort mù quáng |

Bảng mang tính định hướng. HTTP status có thể bị ảnh hưởng bởi proxy, SDK, policy hoặc dịch vụ đích; phải đối chiếu **OSS error code, request ID và log** khi điều tra.

### 15.2. Retry an toàn

Một retry policy nên có:
- **Max attempts** hoặc thời gian tối đa cho mỗi part/chunk.
- **Exponential backoff** và **jitter** để tránh nhiều client đồng thời đập lại OSS.
- Phân loại lỗi retryable với lỗi vĩnh viễn như thiếu quyền hoặc sai tham số.
- Timeout connect, read, write và tổng thời gian thực hiện phù hợp file size.
- Cơ chế hủy theo tín hiệu user và giải phóng connection/buffer.
- Logging có request ID, partNumber, upload session ID, attempts và latency, nhưng không lộ token.

Ví dụ logic backoff minh họa:

\[
delay_k=\min(D_{\max},D_0\times2^k)+jitter_k
\]

Nếu \(D_0=0.5s\), \(D_{\max}=8s\) và jitter được chọn có giới hạn, các lần retry dần giãn ra để giảm áp lực lên dịch vụ. Các tham số là ví dụ, không phải khuyến nghị SLA OSS. Nếu response cung cấp Retry-After hoặc tín hiệu tương đương, xem quy tắc SDK/dịch vụ trước khi tự quyết định.

### 15.3. Idempotency ở nhiều lớp

**UploadPart lại cùng partNumber và cùng bytes** trong một phiên có thể an toàn theo semantics cập nhật part, nhưng phải giữ ETag/nguồn nhất quán. **CompleteMultipartUpload** cần thận trọng vì một lần Complete thành công có thể làm uploadId không còn dùng được nữa; retry blindly sau timeout có thể báo NoSuchUpload dù object đã được tạo.

Ở tầng nghiệp vụ:

- Client cung cấp **idempotency key** hoặc backend phát session ID.
- Database ràng buộc một session chỉ được chuyển sang READY một lần.
- Trước khi tạo uploadId mới do retry API tạo phiên, kiểm tra session hiện có.
- Với object cùng key, dùng unique key và version/condition để tránh hai session ghi đè.
- Nếu OSS thành công nhưng DB thất bại, có **reconciliation job** tìm object hợp lệ hoặc dọn orphan có kiểm soát.

Không giả định transaction DB và thao tác OSS nằm trong cùng một ACID transaction.

## 16. Bảo mật: STS, presigned URL, CORS và dữ liệu không tin cậy

### 16.1. STS temporary credentials

**Security Token Service (STS)** có thể cấp credential ngắn hạn trong phạm vi quyền được phép. Ứng dụng direct upload nên giới hạn:

- Bucket và prefix/key mà client có thể thao tác.
- Thời gian sống đủ cho nhu cầu, có cơ chế refresh.
- Những quyền multipart cần thiết, không cho client xóa mọi object.
- Chủ sở hữu/tenant, file size/quota, số phiên đồng thời ở tầng backend.
- Ghi nhận session và ngắt quyền theo cơ chế được hỗ trợ khi phát hiện lạm dụng.

Một credential STS có thể hết hạn khi đang upload file lớn. **Hết hạn token không nhất thiết làm uploadId biến mất**; client cần lấy credential mới để tiếp tục các part, khi vẫn có quyền đối với phiên và chưa Abort/Complete.

### 16.2. Presigned URL là quyền truy cập tạm

Backend có thể ký URL cho GET hoặc PUT theo key, method và header được ràng buộc phù hợp. Browser gửi request trực tiếp tới OSS.

Hạn chế:
- Nếu URL bị lộ, người khác có thể dùng nó trong thời hạn và scope chữ ký.
- Một URL PUT cho cả file **không đồng nghĩa** client đã được cấp các URL cho InitiateMultipartUpload, UploadPart và Complete.
- Thay đổi signed header, method, query parameter hoặc content-type bắt buộc có thể khiến signature lỗi.
- URL thời gian ngắn cần được cấp lại khi hết hạn, không nên lưu cố định trong browser nhiều ngày.
- Backend vẫn kiểm tra object trước khi gán cho người dùng hoặc kích hoạt sự kiện xử lý.

Với multipart trực tiếp từ browser, backend phải hỗ trợ luồng ký/ủy quyền các thao tác multipart đúng theo SDK, policy và thiết kế của hệ thống; không chỉ trả một URL đơn cho toàn bộ phiên.

### 16.3. CORS không mở quyền OSS

**Cross-Origin Resource Sharing (CORS)** xác định trình duyệt có được phép gọi hoặc đọc response từ origin khác theo quy tắc web hay không. CORS **không thay RAM policy, bucket ACL hoặc chữ ký**. Không cấu hình CORS cho phép mọi origin/method/header chỉ để chữa lỗi 403 mà chưa hiểu request bị từ chối do đâu.

Nên giới hạn origins của frontend thật, các method cần thiết, các request headers cần ký và response headers cần đọc như ETag khi được hỗ trợ. Trường hợp browser upload multipart có thể cần CORS để client đọc part ETag trong response.

### 16.4. Kiểm soát file độc hại

Content-Type và phần mở rộng là dữ liệu client có thể giả. Với hệ thống nhận file từ người dùng không tin cậy:

1. Không phục vụ trực tiếp object vừa upload như một file đã được duyệt.
2. Dùng prefix hoặc bucket **quarantine/private** cho object chưa xác minh.
3. Kiểm tra kích thước thực, file magic, định dạng, phần mềm độc hại theo chính sách.
4. Hạn chế giải nén zip bomb, parser vulnerability và xử lý tài liệu nguy hiểm.
5. Chỉ chuyển trạng thái sang VERIFIED/PUBLISHED sau khi scan đạt yêu cầu.
6. Dùng Content-Disposition, MIME, domain download và chính sách bảo mật trình duyệt phù hợp.

### 16.5. Bảo vệ chống lạm dụng chi phí

Một user có quyền tạo rất nhiều multipart nhưng không Complete có thể làm tăng storage tạm và request. Cần giới hạn:
- Tổng bytes/ngày hoặc số object cho mỗi tenant.
- Số upload session đang mở.
- Kích thước file tối đa.
- Thời gian không hoạt động trước khi Abort.
- Concurrency và request rate.
- Alert khi incomplete multipart storage tăng bất thường.

## 17. State machine nghiệp vụ và xử lý sự kiện

Một hệ thống upload thường có hai trạng thái khác nhau:

- **Trạng thái OSS**: một phiên multipart đang có part, đã Complete hoặc Abort.
- **Trạng thái ứng dụng**: file được yêu cầu, đã upload, đang scan, được phép hiển thị hay bị từ chối.

Có thể thiết kế bảng nghiệp vụ như sau:

| State | Ý nghĩa | Điều kiện chuyển tiếp |
| --- | --- | --- |
| **REQUESTED** | User xin upload, đã qua kiểm tra sơ bộ | Tạo key và session |
| **UPLOADING** | Đang truyền hoặc đang retry part | Client tiếp tục hoặc hết hạn |
| **UPLOADED** | Đã Complete/Put thành công, cần verify | HEAD/checksum/scan |
| **VERIFYING** | Đang xác minh/scan bất đồng bộ | Đạt/không đạt policy |
| **READY** | Có thể cho phép download theo quyền | Đã xác minh và cập nhật DB |
| **FAILED** | Vi phạm policy, checksum hoặc lỗi không phục hồi | Cần xử lý/dọn dữ liệu |
| **ABORTED** | User/hệ thống hủy phiên | Abort multipart và dọn |
| **EXPIRED** | Quá thời hạn giữ phiên | Cleanup/reconcile |

~~~mermaid
flowchart TD
    R["REQUESTED"] --> U["UPLOADING"]
    U --> UP["UPLOADED"]
    U --> F["FAILED hoặc ABORTED"]
    UP --> V["VERIFYING"]
    V -->|Đạt| RD["READY"]
    V -->|Không đạt| F
    U --> E["EXPIRED"]
    E --> C["Cleanup / Abort"]
    F --> C
~~~

### 17.1. Xử lý lỗi giữa OSS và DB

Ví dụ OSS Complete thành công nhưng API timeout trước khi ghi DB:

- Không tạo một file nghiệp vụ thứ hai chỉ vì client retry.
- Lookup upload session theo idempotency key.
- HEAD object đúng key/version và đối chiếu manifest/size/checksum.
- Cập nhật trạng thái nếu dữ liệu đáng tin cậy; nếu không, quarantine hoặc cleanup.
- Dùng retry worker/outbox để phát sự kiện xử lý file sau commit DB.

**Không yêu cầu OSS và DB commit đồng thời theo ACID**; hãy thiết kế eventual consistency có reconciliation rõ ràng.

### 17.2. Tích hợp sự kiện OSS

OSS có khả năng tạo thông báo sự kiện theo điều kiện/cấu hình hỗ trợ. Một workflow có thể phát hiện object mới rồi đưa công việc vào hàng đợi hoặc function để tạo thumbnail/scan.

~~~mermaid
flowchart LR
    C["Client hoàn tất upload"] --> O["OSS private bucket"]
    O --> EVENT["OSS event/notification theo cấu hình"]
    EVENT --> WORKER["Worker / Function Compute"]
    WORKER --> SCAN["Validate + scan + transform"]
    SCAN --> DB["Update metadata/status"]
~~~

Cần xử lý sự kiện **có thể lặp/đến trễ**, thiết kế idempotent, xác định đúng object key/version, không tin file đã hợp lệ chỉ vì có sự kiện tạo object. Đọc chi tiết nguồn sự kiện, delivery semantics và quyền liên quan theo dịch vụ đang dùng.

### 17.3. Chặn xem file trước khi verify

Khi frontend hiển thị danh sách file, chỉ những record **READY** theo quyền người dùng mới được backend cấp signed download URL. Đừng public một bucket chỉ để frontend đọc object vừa upload trong lúc chờ scan.

## 18. Hiệu năng, chi phí và giám sát truyền tệp

### 18.1. Các chỉ số nên đo

| Metric | Ý nghĩa |
| --- | --- |
| Upload/download throughput | MiB/s thực nhận ở client/backend |
| Part average và p95/p99 latency | Chất lượng từng request part |
| Time to first byte | Độ trễ bắt đầu download/response |
| Retry rate theo error code | Mạng kém, quyền sai hoặc throttle |
| Concurrent uploads | Số phiên đang chạy |
| Upload success/complete rate | Tỷ lệ phiên kết thúc với object hợp lệ |
| Bytes retransmitted | Lưu lượng mất thêm do retry |
| Incomplete multipart bytes/count | Dữ liệu dở dang cần dọn |
| Download 206/416/200 anomalies | Lỗi Range/resume |
| Hash validation failures | Nguy cơ corruption hoặc lỗi phối hợp |
| Backend memory/CPU/network | Chi phí và bottleneck của proxy |
| OSS request/traffic/billing | Phí theo request, storage, truyền dữ liệu |

Dữ liệu có thể thu qua SDK telemetry, application logs, CloudMonitor hoặc dịch vụ quan sát theo khả năng hiện hành. Không mặc định metric nào cũng xuất hiện ở cùng tên hay granularity cho tất cả OSS region.

### 18.2. Chi phí khi dùng multipart

Cần xét:

- Storage của **object hoàn tất**.
- Storage và request cho **multipart chưa hoàn tất**.
- Số lần Initiate, UploadPart, Complete, ListParts, Abort và các API khác theo loại tính phí áp dụng.
- Lưu lượng truyền qua Internet hoặc liên region.
- Tải lại part bị lỗi, egress download và CDN nếu có.
- Phiên bản object cũ, lifecycle, logging, scan và database session metadata.
- Chi phí sử dụng ECS/backend khi proxy file.
- Storage class và phí truy xuất/restore nếu object nằm ở lớp lưu trữ lạnh.

Một file 8 GiB chia 512 part thường đòi hỏi nhiều request hơn single PUT. **Không có nghĩa multipart luôn đắt hơn tổng thể**: nó có thể giảm lượng bytes phải truyền lại khi lỗi và cải thiện thời gian hoàn tất. Cần tính từ workload và bảng giá OSS hiện hành.

### 18.3. Tính thêm bytes retry

Giả sử file 8 GiB, part 16 MiB; trong quá trình upload, có **20 part** phải gửi lại một lần:

\[
RetryBytes=20\times16=320\ \text{MiB}
\]

So với file 8 GiB:

\[
RetryRatio=\frac{320}{8192}\times100\%\approx3,91\%
\]

Nếu một single PUT 8 GiB bị ngắt gần cuối và phải gửi lại từ đầu, bytes lặp lại có thể lớn hơn nhiều. Tuy nhiên, so sánh phải dựa trên xác suất lỗi, thời gian và mức tính phí upload thực tế; không thể kết luận trước phương án nào tối ưu cho mọi trường hợp.

### 18.4. Thông số tùy chọn cần benchmark

| Tham số | Thử nghiệm đề xuất |
| --- | --- |
| Part size | 8 MiB, 16 MiB, 64 MiB nếu phù hợp giới hạn/SDK |
| Number of workers | 1, 2, 4, 8 với client test |
| Network type | ECS cùng region qua endpoint phù hợp so với đường khác |
| Retry policy | Bound retries, exponential backoff, jitter |
| File size | Nhỏ, trung bình, rất lớn và file bằng 0 nếu được hỗ trợ |
| Source disk read speed | Đủ nhanh để không chặn upload? |
| Client memory | Buffering và số worker ảnh hưởng RSS thế nào? |
| Checkpoint store | Local, DB hoặc durable store, tốc độ và độ tin cậy |
| Download ranges | Chunk nhỏ/lớn và cache |
| TLS/client CPU | Số kết nối và mã hóa tạo bottleneck? |

Không chạy thử tải làm gián đoạn production; dùng bucket/prefix sandbox, quota và ngân sách đã được phê duyệt.

### 18.5. Lifecycle cho multipart bỏ dở

Với ứng dụng cho phép resume trong thời gian hữu hạn, cần quy tắc dọn:

- Upload còn hoạt động được giữ trong TTL nghiệp vụ.
- Upload bị hủy → Stop workers, **AbortMultipartUpload**.
- Upload không hoạt động quá TTL → job kiểm tra session và Abort nếu an toàn.
- Có thể cấu hình **bucket lifecycle** dọn incomplete multipart uploads theo khả năng sản phẩm.
- Theo dõi thời điểm Cleanup, các lỗi Abort và số bytes còn dở.
- Không xóa bản ghi DB trước khi đã giải quyết được trạng thái OSS hoặc còn phương án reconcile.

Lifecycle không thay cho kiểm soát ứng dụng khi user cần hủy ngay, và cần được cấu hình cẩn thận để không xóa một phiên mà client vẫn còn quyền tiếp tục.

## 19. Ba tình huống kiến trúc điển hình

### 19.1. Ảnh hồ sơ 2 MiB

**Yêu cầu:** Người dùng tải avatar PNG/JPEG vài MiB; ứng dụng kiểm tra định dạng và tạo thumbnail.

**Thiết kế tham khảo:**

1. Client xin quyền upload, backend tạo file ID/key riêng.
2. Dùng single PutObject hoặc direct signed PUT/STS trong giới hạn phù hợp.
3. Backend HEAD object và kiểm tra size, content type/magic bytes.
4. Worker/Function Compute tạo thumbnail nếu được phép.
5. Backend chỉ cho GET sau khi file đạt trạng thái READY.

Không cần tự triển khai multipart cho mọi ảnh nhỏ vì complexity/checkpoint/request có thể không mang lại lợi ích.

### 19.2. Video 8 GiB từ mạng di động

**Yêu cầu:** Người dùng có thể mất mạng, đóng ứng dụng, mở lại và tiếp tục upload.

**Thiết kế tham khảo:** Multipart upload với part size thử nghiệm 16–64 MiB, checkpoint bền vững, uploadId theo session, ListParts khi resume, SHA-256 hoặc kiểm tra integrity thích hợp, refresh STS khi hết hạn, Abort sau khi quá TTL.

**Test bắt buộc:** gửi được một phần, ngắt kết nối, khởi động lại app, xác minh không gửi lại toàn bộ file và object cuối có checksum đúng. Sau Complete, chỉ publish khi metadata DB và file scan đạt.

### 19.3. Báo cáo 12 GiB tải xuống cho người đã xác thực

**Yêu cầu:** Người dùng tải file một lần, mạng yếu, có thể download theo từng dải byte và tiếp tục.

**Thiết kế tham khảo:** Backend kiểm tra quyền, cấp signed GET URL còn hạn; client dùng resumable Range GET, pin ETag/version nếu hỗ trợ, ghi file tạm, verify checksum và rename. Khi URL hết hạn, cấp lại sau khi reauthorize, không ghép chunk từ object phiên bản khác.

Nếu bucket đặt trong storage class cần restore trước khi đọc, backend phải xử lý workflow restore theo trạng thái và phí áp dụng; không giả định Range GET luôn đọc được ngay.

## 20. Bài thực hành: upload/download OSS có thể tiếp tục

**Mục tiêu:** Tạo một luồng upload file test lên private bucket, cố ý ngắt giữa chừng, rồi tiếp tục mà không làm mất part đã được xác nhận. Sau đó download theo Range, ngắt, resume và kiểm tra hash.

**Điều kiện:** Sandbox có bucket riêng, RAM role/STS hoặc credential tạm được cấp phép, ngân sách và quyền multipart cần thiết. Không dùng production bucket chứa dữ liệu quan trọng; không tạo policy public cho mục đích thử nghiệm.

### 20.1. Chuẩn bị

- Tạo một file test đủ lớn để SDK chọn multipart; nếu file nhỏ hơn threshold, phải cấu hình test phù hợp.
- Xác định bucket, region endpoint, key được tạo riêng cho bài.
- Đo file size và checksum ban đầu.
- Cấu hình SDK chính thức với credential tạm và retry có giới hạn.
- Bật logging request ID/error code/part number **không ghi lộ token**.
- Chọn checkpoint store và vị trí file temp không chứa dữ liệu quan trọng.

Ví dụ bash chỉ để đo file local:

~~~bash
# Chỉ dùng với tệp thử đã tạo riêng.
ls -lh ./oss-transfer-test.bin
sha256sum ./oss-transfer-test.bin

# Xem free space trước khi tải về
df -h .
~~~

Không có file test thì các lệnh sẽ lỗi; người học tự tạo file trong sandbox theo quy trình được phép. Không tự phát sinh file test nhiều GiB trên ổ production.

### 20.2. Phần A — Single PUT và GET

1. Upload file test nhỏ bằng SDK PutObject.
2. HEAD object, xác minh kích thước và metadata.
3. Download vào file tạm, đối chiếu SHA-256 với nguồn.
4. Ghi thời gian, throughput, request count và memory.
5. Kiểm tra quyền: user không thuộc tenant phải bị từ chối.

**Tiêu chí thành công:** Object lưu trong bucket private, upload và download qua quyền hợp lệ, hash nguồn và file download giống nhau.

### 20.3. Phần B — Multipart có resume

1. InitiateMultipartUpload, lưu uploadId cùng file fingerprint/part size.
2. Upload vài part, lưu ETag cho từng part.
3. Cố ý dừng client khi vẫn còn part chưa gửi, **không Abort**.
4. Khởi động lại ứng dụng, load checkpoint và gọi ListParts.
5. Chỉ upload những part thiếu hoặc không đáng tin cậy.
6. Complete với ETag từng part theo thứ tự.
7. HEAD/verify object, so lại hash nếu có thể.
8. Đo số bytes truyền lại, số request và tổng thời gian.

Bảng log kết quả:

| Trường đo | Giá trị cần điền |
| --- | --- |
| File size | ... MiB |
| Part size | ... MiB |
| Total parts | ... |
| Parts thành công trước khi dừng | ... |
| Parts còn thiếu khi resume | ... |
| Upload ID được tái sử dụng | Có/Không |
| Số part gửi lại | ... |
| Total transferred bytes | ... |
| Complete thành công | Có/Không |
| Hash sau download so với nguồn | Khớp/Không khớp |

Không điền giá trị giả như một kết quả benchmark thật. Nếu không có quyền OSS, làm bài bằng mô phỏng state machine và ghi rõ không thử dịch vụ.

### 20.4. Phần C — Download theo Range và resume

1. HEAD object để lấy size, validator và version nếu có.
2. Phân thành nhiều range không chồng lấp.
3. Tải một số chunk xuống file temp.
4. Ngắt và khởi động lại client, lưu checkpoint.
5. Tải tiếp những chunk còn thiếu, dùng conditional/version check.
6. Kiểm tra HTTP 206 và Content-Range cho từng chunk.
7. Verify full SHA-256 và rename file tạm sau khi đủ byte.

**Negative test:** Thay đổi object key/version trong sandbox giữa hai lần download; client phải phát hiện mismatch và **không ghép** dữ liệu của hai object thành một file hoàn chỉnh.

### 20.5. Phần D — Quyền và lifecycle

- Kiểm tra signed URL hết hạn thì request bị từ chối.
- Kiểm tra prefix/tenant khác không upload hoặc download được.
- Xác minh không log URL đã ký/STS secret.
- Abort một phiên multipart test bỏ dở, kiểm tra trạng thái sau hủy.
- Xác minh lifecycle cleanup không làm mất phiên vẫn được phép resume trong khoảng TTL.
- Xóa object/file test khi kết thúc theo chính sách sandbox và ghi phí thực tế nếu có.

### 20.6. Tiêu chí hoàn thành

Người học cần nộp:

- Sơ đồ dữ liệu client/backend/OSS.
- Mô tả single PUT, GET, multipart lifecycle và Range download.
- Bảng file ID/key, uploadId, part size và ETag/checkpoint **không chứa credential**.
- Kết quả resume upload và download sau ngắt kết nối.
- Chứng minh tính toàn vẹn bằng checksum hợp lệ, không nhầm ETag multipart với MD5 file.
- Checklist quyền RAM/STS/CORS, giới hạn tenant/quota, theo dõi chi phí và dọn phiên bỏ dở.
- Nhật ký test thành công và lỗi, cách khôi phục từ từng lỗi.

## 21. Troubleshooting: tìm đúng lớp lỗi

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| Upload trả 403 | Sai credential, RAM, bucket policy, STS hết hạn | Scope permission và thời hạn token |
| Browser CORS error | Origin/method/header/response header chưa được khai báo | CORS bucket và request thật; không nhầm với auth |
| SignatureDoesNotMatch | URL/header/method/endpoint bị sửa | Signed headers, đồng hồ, endpoint, SDK |
| UploadPart timeout liên tục | Network không ổn định, part lớn, concurrency quá cao | RTT, timeout, retry metrics, part size |
| Complete báo InvalidPart | Part thiếu hoặc ETag/part number sai | ListParts và checkpoint |
| Complete báo InvalidPartOrder | Danh sách part sai thứ tự | Sort theo partNumber |
| NoSuchUpload khi resume | UploadId bị hủy/đã hoàn tất hoặc sai scope | Kiểm tra uploadId và object cuối |
| Upload xong nhưng không thấy object | Chưa Complete, sai key/bucket/region, state DB sai | HEAD đúng bucket/key, lifecycle |
| Object sai checksum | Nguồn đổi, sai offset, trộn part/chunk | Source fingerprint, offset và server validators |
| Download resume bị file hỏng | Trả HTTP 200 thay cho 206, object version đổi | Content-Range, size, ETag/version |
| Range GET trả 416 | Offset vượt size, object thay đổi | HEAD size, checkpoint |
| Nhiều file tạm/orphan | Thiếu cleanup và DB reconciliation | Session TTL, Abort, lifecycle |
| Java backend OOM | Buffer toàn file hoặc quá nhiều part song song | Heap/RSS, streaming, concurrency |
| Upload chậm dù OSS hoạt động | Network, disk source, RTT, TLS, part size | Client bandwidth, logs, benchmarks |
| Chi phí tăng | Incomplete parts, retries, versions, cross-region, requests | Billing + storage/request metrics |
| Lỗi khi chuyển storage class | Object cần restore hoặc hạn chế đọc theo tier | Class/restore status và chính sách truy cập |

### 21.1. Sơ đồ xử lý lỗi

~~~mermaid
flowchart TD
    A["Truyền tệp thất bại"] --> B{"Request có quyền hợp lệ?"}
    B -->|Không| C["RAM/STS, signed headers, bucket policy, CORS"]
    B -->|Có| D{"Single PUT hay Multipart/Range?"}
    D -->|Single| E["Kiểm tra timeout, size, retry toàn request"]
    D -->|Multipart| F{"uploadId và part state hợp lệ?"}
    F -->|Không| G["Reconcile ListParts, source, object cuối"]
    F -->|Có| H["Retry part lỗi, Complete có thứ tự, verify"]
    D -->|Range download| I["HEAD/version, HTTP206/Content-Range, offset"]
    E --> J["Đối chiếu checksum và business state"]
    G --> J
    H --> J
    I --> J
~~~

Không thay policy thành public hay tắt TLS chỉ vì gặp lỗi upload. Cần đọc **mã lỗi OSS, request ID, signed request conditions, log SDK và trạng thái nghiệp vụ** để sửa đúng lớp.

## 22. Những lỗi thiết kế cần tránh

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Upload mọi file lớn bằng PutObject đơn | Ngắt mạng gần cuối phải gửi lại file | Multipart/resumable khi phù hợp |
| UploadPart xong không lưu ETag/checkpoint | Khó resume và Complete | Persist checkpoint có version |
| Complete với part sai thứ tự | Object không hoàn tất hoặc API báo lỗi | Sort và đối chiếu ListParts |
| Tin một ETag multipart là MD5 file | Xác minh integrity sai | SHA-256/CRC64 theo cơ chế đáng tin cậy |
| Download Range nhưng không kiểm tra HTTP 206 | Ghi sai offset hoặc append toàn object | Validate Content-Range |
| Resume khi file nguồn/object đã thay đổi | Trộn dữ liệu của hai phiên bản | Fingerprint, version/If-Match |
| Cấp client quyền đầy đủ trên bucket | Lộ dữ liệu hoặc ghi đè tenant khác | RAM/STS least privilege, server-generated key |
| Public bucket để chữa CORS | Mở dữ liệu ngoài ý định | Sửa CORS và chữ ký/quyền đúng cách |
| Lưu secret trong checkpoint | Rò rỉ credential lâu dài | Lưu trạng thái, dùng token tạm |
| Không Abort multipart bỏ dở | Tăng storage/cost | Cleanup + lifecycle |
| Concurrency càng lớn càng tốt | OOM, throttling, timeout | Benchmark và giới hạn song song |
| Tin client nói upload thành công | Metadata DB có file không tồn tại/sai | Server-side HEAD/checksum verify |
| Một key cho tất cả bản upload | Race overwrite, khó khôi phục | Unique key, version/idempotency |
| Download trực tiếp vào tên file cuối | Người dùng đọc file chưa đủ byte | Temp + verify + atomic rename |
| Retry lỗi 403 vô hạn | Tốn request và không giải quyết quyền | Phân loại lỗi, refresh token đúng cách |
| Dùng OSS như POSIX database disk | Sai semantics và hiệu năng | Cloud disk/NAS khi cần filesystem |

## 23. Checklist trước khi triển khai production

- [ ] Bucket, region, endpoint và storage class phù hợp yêu cầu dữ liệu.
- [ ] Bucket private; user/tenant chỉ được thao tác với đúng prefix/key.
- [ ] Credential dùng RAM role, STS hoặc signed URL; không hard-code AccessKey.
- [ ] Có quota file size, số phiên, tổng dung lượng và TTL upload.
- [ ] Với file lớn/đường mạng yếu, dùng multipart/resumable SDK hoặc state machine phù hợp.
- [ ] Part size, part count, concurrency nằm trong giới hạn OSS và memory budget.
- [ ] Ghi uploadId, partNumber, ETag, file fingerprint, tiến trình và thời gian tồn tại.
- [ ] Có retry theo lỗi với exponential backoff/jitter và số lần hữu hạn.
- [ ] Upload xong phải Complete/verify; không đánh dấu READY khi chưa có object đúng.
- [ ] Download Range kiểm tra HTTP 206, Content-Range và object version/ETag.
- [ ] Download vào file tạm, kiểm tra checksum và chỉ công bố sau khi xác minh.
- [ ] Không dùng ETag multipart như MD5 toàn file nếu không có bằng chứng.
- [ ] Backend xử lý DB-OSS consistency bằng idempotency và reconciliation.
- [ ] Có policy CORS đúng origin/method/header, không coi CORS là quyền truy cập.
- [ ] Có scan/validation với file từ người dùng không tin cậy.
- [ ] Abort multipart bị hủy và lifecycle cleanup incomplete parts.
- [ ] Có test STS hết hạn, timeout, process restart, object đổi version, part lỗi.
- [ ] Có dashboard success rate, p95 latency, retry, retransmitted bytes, cost.
- [ ] Có runbook rollback, người chịu trách nhiệm và quy trình xóa dữ liệu test.

## 24. Tài liệu Alibaba Cloud cần đối chiếu

Tài liệu chính thức được tra cứu trong hệ thống **Alibaba Cloud Help Center: https://www.alibabacloud.com/help/en/oss/**. Trước khi áp dụng, tìm đúng sản phẩm OSS, SDK và phiên bản đang sử dụng, ưu tiên các nhóm hướng dẫn sau:

1. **OSS overview / Basic concepts:** bucket, object, key, endpoint và region.
2. **Upload objects / PutObject:** giới hạn single request, header, metadata và tính phí.
3. **Download objects / GetObject / HeadObject:** truy cập object, response header và conditional request.
4. **Range download:** HTTP 206, Content-Range và các điều kiện hỗ trợ.
5. **Multipart upload:** InitiateMultipartUpload, UploadPart, ListParts, CompleteMultipartUpload, AbortMultipartUpload, ListMultipartUploads; part size/count và giới hạn object.
6. **Resumable upload and download:** helper API theo SDK Java, Python, JavaScript hoặc SDK khác đang dùng; checkpoint directory/store và các trường hợp không thể resume.
7. **Data integrity verification:** CRC64, Content-MD5, ETag semantics và các checksum SDK hỗ trợ.
8. **RAM/STS/security:** temporary credentials, policy scope, presigned URLs, bucket policy, encryption và CORS.
9. **Lifecycle management:** dọn incomplete multipart uploads, object versioning và retention.
10. **OSS error codes / troubleshooting:** retryable errors, RequestTimeTooSkewed, InvalidPart, NoSuchUpload.
11. **Monitoring and billing:** request count, storage class, data transfer, multipart incomplete storage, cross-region transfer và chi phí phụ trợ.
12. **OSS events and Function Compute:** thông báo object creation, xác minh nghiệp vụ và event-driven processing.

Những điều kiện như **maximum object size, phần nhỏ nhất/lớn nhất, số part tối đa, token TTL, CRC support, region, phí PUT/GET/LIST và phí data transfer** cần được xác minh theo tài liệu tại thời điểm triển khai. Các con số part size, concurrency và thời gian trong bài là giá trị **minh họa thiết kế**.

**Kết luận:** PutObject và GetObject phù hợp với truyền tệp đơn giản; multipart upload chia một object thành nhiều part để retry và resume hiệu quả; Range GET giúp tải đoạn dữ liệu còn thiếu. Để quy trình an toàn trong hệ thống thật, cần kết hợp **quyền truy cập tối thiểu, checkpoint/identity ổn định, xác minh toàn vẹn, idempotency, dọn các phiên bỏ dở, monitoring và kiểm soát chi phí**. Đây là nền tảng để ứng dụng ECS, container, serverless và các dịch vụ Alibaba Cloud sử dụng OSS đáng tin cậy khi file lớn và mạng không ổn định.
