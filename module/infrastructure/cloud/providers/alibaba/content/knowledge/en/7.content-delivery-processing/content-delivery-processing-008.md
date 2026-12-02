# Tổng quan dịch vụ xử lý video, phát trực tiếp và video theo yêu cầu

## 1. Vì sao cần một hệ thống xử lý và phân phối video?

Một nền tảng học trực tuyến có thể cần phát bài giảng được ghi sẵn, phát sự kiện trực tiếp cho hàng nghìn học viên, lưu bản ghi để xem lại và cắt những đoạn nổi bật. Một website thương mại điện tử có thể cần video sản phẩm, livestream bán hàng và clip ngắn sau buổi phát. Nếu chỉ tải một tệp MP4 lên máy chủ ứng dụng, hệ thống sẽ phải tự giải quyết nhiều việc: upload tệp lớn, chuyển mã cho từng thiết bị, tạo thumbnail, phân quyền xem, phân phối qua mạng rộng, chống sao chép trái phép, theo dõi chất lượng và quản lý hóa đơn.

**Alibaba Cloud** cung cấp các dịch vụ chuyên dụng để chia những việc đó thành các công đoạn. Trong module **CLOUD_PROVIDERS_ALIBABA**, người học đang xây dựng và vận hành ứng dụng từ tài khoản, RAM, VPC, ECS, OSS, cơ sở dữ liệu đến container, serverless, tích hợp sự kiện, giám sát và kiểm soát chi phí. Bài này thuộc chương **Phân phối và xử lý nội dung** và giới thiệu cách kết nối các thành phần video đó thành một kiến trúc vận hành được.

Sau bài học, bạn có thể:

- Phân biệt **video theo yêu cầu (VOD)** với **phát trực tiếp (Live)** và **xử lý media theo job/workflow**.
- Nêu vai trò của **ApsaraVideo VOD**, **ApsaraVideo Live**, **ApsaraVideo Media Processing (MPS)**, **Intelligent Media Services (IMS)**, **OSS** và **CDN**.
- Mô tả các pipeline *upload → transcode/package → review → publish → playback*, *ingest → real-time processing → distribution*, và **Live-to-VOD**.
- Giải thích container/codec, bitrate, ABR, HLS, RTMP, SRT, RTS, latency và CDN cache ở mức thiết kế.
- Thiết kế upload/playback credential, signed URL, RAM, content moderation, bảo vệ dữ liệu và nhận callback an toàn.
- Đọc các chỉ số phát video, chẩn đoán lỗi ingest/playback/transcoding và lập mô hình chi phí.
- Chọn dịch vụ phù hợp cho một tình huống học trực tuyến hoặc livestream thương mại điện tử.

**Phạm vi:** đây là bài tổng quan kiến trúc. Những lệnh, URL, ID và con số trong ví dụ là dữ liệu minh họa; không có video thật hoặc dịch vụ cloud nào được triển khai khi đọc bài.

## 2. Bản đồ các dịch vụ video trên Alibaba Cloud

| Dịch vụ | Vai trò chính | Khi nào nên cân nhắc |
| --- | --- | --- |
| **ApsaraVideo VOD** | Quản lý vòng đời media theo yêu cầu: upload, lưu trữ, transcoding, thumbnail/review, CDN, playback | Khóa học ghi hình, video sản phẩm, thư viện clip, bản phát lại |
| **ApsaraVideo Live** | Nhận luồng đang phát (*ingest*), xử lý trực tiếp, phân phối cho người xem | Hội thảo trực tuyến, sự kiện, livestream bán hàng, phát chương trình |
| **ApsaraVideo Media Processing (MPS)** | Chạy job hoặc workflow xử lý tệp video/audio, thường lấy đầu vào/đưa đầu ra qua OSS | Có pipeline media riêng, cần nhiều định dạng, watermark, snapshot, đóng gói hoặc tích hợp OSS |
| **Intelligent Media Services (IMS)** | Sản xuất và biên tập nội dung chuyên sâu, timeline, hiệu ứng, template, tác vụ AI | Cắt highlight, video quảng cáo, phụ đề, biên tập hàng loạt, tái sử dụng livestream |
| **Object Storage Service (OSS)** | Lưu object nguồn, đầu ra và bản ghi khi kiến trúc dùng bucket | Kho file bền vững, dữ liệu đầu vào/đầu ra của MPS hoặc bản ghi Live |
| **CDN / mạng phân phối của dịch vụ video** | Đưa nội dung gần người xem, giảm tải origin và băng thông đường xa | Nhiều người xem phân tán địa lý |
| **ApsaraVideo Player SDK** | Phát video và tích hợp xác thực/định dạng, thống kê theo tính năng | Web/mobile cần trải nghiệm playback và cơ chế bảo vệ được hỗ trợ |
| **RAM, KMS, SLS, CloudMonitor, MNS** | Quyền, khóa, nhật ký, metric, callback/sự kiện | Phần vận hành và bảo mật của pipeline |

**Phân biệt sản phẩm:** MPS thường lấy tệp từ OSS rồi chạy tác vụ xử lý, trong khi VOD đóng gói thêm thư viện media, upload credential, quản lý VideoId và playback. IMS chuyên về *sản xuất/biên tập*; không mặc nhiên thay VOD hoặc Live làm hệ thống phân phối tới người xem. Các dịch vụ có tính năng giao nhau, vì thế nên chọn dựa trên đầu vào, đầu ra, quyền và mô hình vận hành thay vì cố ghép mọi sản phẩm.

~~~mermaid
flowchart TB
    Creator["Người tạo nội dung / camera / OBS"] --> Choice{"Nội dung đã có tệp hay đang phát?"}
    Choice -->|Tệp có sẵn| VOD["ApsaraVideo VOD"]
    Choice -->|Luồng đang phát| LIVE["ApsaraVideo Live"]
    OSS["OSS: nguồn media"] --> MPS["ApsaraVideo Media Processing"]
    MPS --> OSSOUT["OSS: tệp đầu ra"]
    VOD --> VODCDN["CDN / VOD playback"]
    LIVE --> LIVECENTER["Live center: real-time processing"]
    LIVECENTER --> LIVECDN["Live acceleration / playback"]
    LIVECENTER --> REC["Record → VOD hoặc OSS"]
    REC --> VOD
    VOD --> IMS["Intelligent Media Services: biên tập khi cần"]
    IMS --> VOD
    VODCDN --> USER["Player của người xem"]
    LIVECDN --> USER
    OSSOUT --> DIST["CDN/website riêng nếu được cấu hình"]
    DIST --> USER
~~~

Sơ đồ là mô hình logic, không mô tả rằng mọi tích hợp giữa hai dịch vụ tự bật. Với mỗi đường, cần kiểm tra hỗ trợ **Region**, định dạng, quyền truy cập, cấu hình kết nối và phí thực tế.

## 3. Các khái niệm media nền tảng

| Thuật ngữ | Ý nghĩa | Vì sao quan trọng |
| --- | --- | --- |
| **Container** | Cấu trúc đóng gói âm thanh, hình ảnh và metadata; ví dụ MP4, FLV, MPEG-TS | Container không quyết định codec duy nhất |
| **Video codec** | Thuật toán nén video: H.264/AVC, H.265/HEVC, AV1 tùy hỗ trợ | Quyết định tương thích, chất lượng, chi phí encoding |
| **Audio codec** | Cách nén âm thanh như AAC | Cần đúng thiết bị và đường phát |
| **Bitrate** | Lượng dữ liệu media truyền mỗi giây, ví dụ 2 Mbps | Ảnh hưởng chất lượng, buffer và phí lưu lượng |
| **Resolution** | Kích thước khung hình 720p/1080p/4K | Băng thông, công suất encode và thiết bị |
| **Frame rate (fps)** | Số khung hình mỗi giây | Độ mượt và chi phí xử lý |
| **GOP / keyframe interval** | Khoảng thời gian giữa các keyframe | Ảnh hưởng seek, phân mảnh HLS và độ trễ Live |
| **Transcoding** | Decode và encode thành codec/bitrate/resolution khác | Tạo các rendition để phát trên nhiều mạng |
| **Transmuxing / packaging** | Đổi cách đóng gói mà không nhất thiết đổi codec | Tạo MP4, HLS hoặc DASH theo khả năng sản phẩm |
| **ABR (adaptive bitrate)** | Player chọn rendition theo điều kiện mạng | Tránh giật khi băng thông thay đổi |
| **CDN POP/edge** | Điểm phân phối gần người xem | Giảm khoảng cách lấy tệp/segment từ origin |
| **Origin** | Nguồn thực của media được CDN truy xuất | Cần bảo vệ truy cập, theo dõi cache miss |

Một tệp “1080p MP4” chưa chắc phát được mọi thiết bị: nó có thể dùng codec không được browser hỗ trợ. Việc chuyển sang H.264 + AAC trong MP4 hoặc HLS thường giúp tương thích rộng hơn, nhưng phải kiểm tra thiết bị mục tiêu và danh sách codec/format được Alibaba Cloud hỗ trợ tại thời điểm triển khai.

### 3.1. Rendition và ABR

Một video gốc có thể tạo ba rendition minh họa:

| Rendition | Độ phân giải minh họa | Bitrate tổng minh họa | Mạng thường nhắm đến |
| --- | --- | --- | --- |
| Low | 360p | 0,5 Mbps | Kết nối yếu |
| Medium | 720p | 1,5 Mbps | Di động/Wi-Fi thông thường |
| High | 1080p | 3 Mbps | Wi-Fi hoặc mạng ổn định |

Player đọc **manifest** để chọn rendition và có thể đổi theo băng thông/đệm phát. Các bitrate ở bảng không phải thông số bắt buộc hay cấu hình tối ưu chung; chất lượng phụ thuộc nội dung chuyển động, codec, fps và mục tiêu.

~~~text
Video gốc
  ├── encode 360p / 0,5 Mbps ──┐
  ├── encode 720p / 1,5 Mbps ──┼── packager → HLS manifest + segments
  └── encode 1080p / 3 Mbps ──┘                 ↓
                                            CDN → ABR player
~~~

Chỉ tạo rendition cần dùng. Tạo mọi mức từ 240p đến 4K không có lợi nếu nguồn gốc chất lượng thấp hoặc thiết bị mục tiêu không thể phát.

## 4. Video theo yêu cầu: ApsaraVideo VOD

**ApsaraVideo VOD** được thiết kế cho nội dung **đã có tệp** hoặc **đã được ghi lại**: tải lên, quản lý danh mục, xử lý tự động, quản lý vòng đời video, lấy playback URL/credential và phân phối qua CDN.

### 4.1. Pipeline VOD tiêu biểu

~~~mermaid
sequenceDiagram
    participant U as Người upload
    participant APP as Backend ứng dụng
    participant VOD as ApsaraVideo VOD
    participant CDN as CDN
    participant P as Người xem/Player
    U->>APP: Yêu cầu upload video
    APP->>VOD: API tạo upload authorization
    VOD-->>APP: VideoId + upload address/credential
    APP-->>U: Upload parameters có thời hạn
    U->>VOD: Tải media lên theo credential
    VOD->>VOD: Transcode, snapshot, review khi được cấu hình
    VOD-->>APP: Callback upload/transcode hoàn tất
    APP->>APP: Cập nhật trạng thái video
    P->>APP: Yêu cầu xem video được phép
    APP->>VOD: Lấy playback credential/info
    APP-->>P: PlayAuth hoặc URL phù hợp
    P->>CDN: Tải manifest/segments hoặc file
~~~

Các bước quan trọng:

1. **Chuẩn bị:** kích hoạt VOD, chọn Region được hỗ trợ, cấu hình nơi lưu trữ, domain tăng tốc và quyền RAM.
2. **Khởi tạo upload:** backend gọi API hoặc SDK lấy upload address/credential và **VideoId**. Nên cho client dùng credential tạm thời, tránh để AccessKey dài hạn trong app/mobile.
3. **Upload media:** client dùng upload SDK hoặc phương thức được hỗ trợ; với tệp lớn, xem hỗ trợ multipart/retry.
4. **Xử lý:** VOD thực hiện transcoding theo template group/workflow nếu bật, tạo snapshot, review/AI tùy cấu hình.
5. **Nhận sự kiện:** callback **FileUploadComplete**, **StreamTranscodeComplete**, **TranscodeComplete** hoặc event tương ứng. Đừng coi API tạo upload thành công là video đã có thể phát.
6. **Phát:** người xem đã qua xác thực ứng dụng được cấp PlayAuth hoặc playback URL/SDK theo mức bảo vệ yêu cầu.

**Phân biệt trạng thái:** với video đã transcoding, có thể phát một rendition sau sự kiện **StreamTranscodeComplete** cho rendition đó; để biết mọi mức chất lượng đã sẵn sàng, chờ **TranscodeComplete**. Với video không transcode, chờ **FileUploadComplete** và trạng thái media hợp lệ. VOD không đảm bảo một VideoId mới tạo là có video phát được ngay.

### 4.2. VideoId, upload credential và playback credential

- **VideoId** là định danh media trong VOD, nên lưu cùng bản ghi bài giảng/sản phẩm và owner của nó trong database ứng dụng.
- **Upload credential** dùng upload theo quyền/đích được VOD cấp, có thời hạn; không ghi cứng secret vào front-end.
- **Playback credential (PlayAuth)** cho phép player tương thích lấy URL phát video; có hạn và không đồng nghĩa user được xem mọi video.
- **Playback URL** có thể có ký số, giới hạn thời gian và cách bảo vệ khác; URL này không nên được xem là secret vĩnh viễn.
- **ApsaraVideo Player SDK** hỗ trợ cơ chế phát bằng credential; player bên thứ ba thường dùng URL và không mặc nhiên hỗ trợ mọi chế độ mã hóa riêng của Alibaba Cloud.

Ví dụ metadata **của ứng dụng** (không phải response JSON chuẩn của VOD):

~~~json
{
  "courseId": "course-101",
  "lessonId": "lesson-5",
  "videoId": "example-video-id-from-vod",
  "status": "PROCESSING",
  "ownerId": "teacher-42",
  "visibility": "ENROLLED_ONLY",
  "durationSeconds": null,
  "publishedAt": null
}
~~~

Backend cập nhật `status` sau các event và xét quyền học viên trước khi cấp PlayAuth. **Không dùng việc biết VideoId làm bằng chứng có quyền xem.**

### 4.3. Khi nào dùng VOD “không transcoding”?

VOD có **No Transcoding template**. Cách này phù hợp khi media nguồn đã ở format/codec được player hỗ trợ và không cần các rendition bổ sung. Lợi ích là giảm thời gian xử lý và chi phí transcoding; giới hạn là thiết bị ở mạng yếu không có nhiều lựa chọn chất lượng và một số định dạng nguồn không hỗ trợ phát trực tiếp. Hãy kiểm tra tài liệu format cùng client mục tiêu trước khi quyết định.

## 5. Phát trực tiếp: ApsaraVideo Live

**ApsaraVideo Live** phục vụ media **đang được tạo và truyền liên tục**, ví dụ camera/OBS hoặc SDK mobile. Cấu trúc phổ biến gồm: nguồn camera → encoder → **ingest domain** → **live center** → CDN/edge → **streaming domain** → người xem.

~~~mermaid
flowchart LR
    CAM["Camera / OBS / mobile encoder"] --> PUSH["Ingest URL + auth: RTMP / SRT / ARTC khi hỗ trợ"]
    PUSH --> EDGE["Edge ingest POP"]
    EDGE --> LC["Live center"]
    LC --> TR["Transcode / mix / snapshot / record khi bật"]
    TR --> CDN["Streaming domain / acceleration"]
    CDN --> PLAYER["HLS / FLV / RTS player"]
    TR --> REC["Record → VOD hoặc OSS"]
~~~

**Hai domain phải phân biệt:**

- **Ingest domain (push domain):** dành cho broadcaster/encoder gửi luồng vào Alibaba Cloud.
- **Streaming domain (playback domain):** dành cho người xem lấy luồng qua mạng phân phối.

ApsaraVideo Live yêu cầu tạo và **associate** cặp ingest + streaming domain. Một domain không thể đồng thời làm cả hai loại trong cấu hình đó. Cần chọn **live center** và gắn tên miền/DNS theo tài liệu, kể cả khi broadcaster lẫn viewer ở những nơi khác nhau. Edge POP giúp nhận và phân phối gần điểm sử dụng, nhưng **live center là nơi xử lý media thời gian thực**; đây là yếu tố cần xem xét khi có ràng buộc vị trí xử lý dữ liệu.

### 5.1. Phân biệt ingest, transcode và playback

| Công đoạn | Công việc | Công cụ/cấu hình |
| --- | --- | --- |
| Capture | Thu camera, màn hình, micro | OBS, encoder phần cứng, Push SDK |
| Encode | H.264/H.265/AAC, fps, bitrate, GOP | Settings của encoder |
| Ingest | Đẩy luồng lên Alibaba Cloud | Signed ingest URL, protocol hỗ trợ |
| Live processing | Transcode, record, time shift, snapshot, moderation | Cấu hình Live center/tính năng |
| Distribution | Đưa luồng qua edge tới nhiều người xem | Streaming domain, URL signing, CDN |
| Player | Giải mã, buffer, chuyển bitrate, thống kê | ApsaraVideo Player SDK hoặc player tương thích |

Với ingest bằng **RTSP camera**, Live không nhận RTSP trực tiếp theo hướng dẫn hiện hành. Cần gateway/encoder chuyển RTSP sang **RTMP hoặc SRT** (hoặc protocol ingest được hỗ trợ) rồi mới push. Trước sự kiện thật, thử với thiết bị/codec/đường mạng thực tế.

### 5.2. Vì sao live cần encoder và GOP phù hợp?

Giảm bitrate giúp người xem trên mạng yếu đỡ giật nhưng nếu giảm quá mức video mất chi tiết. **GOP/keyframe interval** quá dài có thể làm chậm join, seek hoặc phân mảnh HLS. Alibaba Cloud gợi ý GOP khoảng **1–2 giây** để cân bằng độ trễ và sự ổn định trong nhiều cấu hình Live; đây không phải giá trị bất biến cho mọi thiết bị/codec.

Khi encoder mất Internet, nguồn không còn push thì người xem có thể không còn khung hình mới. Dự phòng đường truyền, encoder và quy trình reconnect là một phần của kiến trúc livestream; ALB, ECS hoặc CDN không thể tự tạo media khi nguồn đã ngừng phát.

## 6. Standard live streaming, RTS và lựa chọn protocol

Không phải tất cả nhu cầu “phát trực tiếp” đều đòi độ trễ dưới một giây. Livestream bài giảng một chiều thường ưu tiên ổn định và tương thích, trong khi đấu giá, hỏi đáp hoặc đồng xem cần người xem thấy sự kiện gần thời gian thực.

| Cách phát | Điểm mạnh | Đánh đổi và điều kiện |
| --- | --- | --- |
| **HLS (HTTP Live Streaming)** | Hợp với phân phối qua HTTP/CDN, hỗ trợ rộng trên hệ sinh thái player phù hợp | Chia segment gây độ trễ cao hơn; latency phụ thuộc GOP, segment, buffer |
| **HTTP-FLV / FLV** | Có thể có độ trễ thấp hơn HLS tiêu chuẩn | Cần player phù hợp; tương thích mobile browser không đồng đều |
| **RTMP** | Phổ biến cho **ingest** từ encoder như OBS | Không giả định trình duyệt hiện đại phát RTMP trực tiếp |
| **SRT** | Gửi ingest bền vững hơn trên đường mạng mất gói trong một số tình huống | Yêu cầu encoder và dịch vụ hỗ trợ đường ingest tương ứng |
| **RTS / ARTC** | Độ trễ rất thấp, phù hợp tương tác hoặc thương mại trực tiếp | Player/SDK/protocol, giá và hỗ trợ cần xác minh riêng |
| **VOD qua MP4 hoặc HLS** | Phát bản ghi bất kỳ lúc nào, có thể seek và cache | Không phải nội dung đang được tạo theo thời gian thực |

Theo tài liệu Alibaba Cloud năm 2026, **RTS** có thể đạt độ trễ đầu-cuối khoảng vài trăm mili giây trong cấu hình phù hợp; **Live tiêu chuẩn** có thể là vài giây với RTMP/FLV và cao hơn với HLS. Các số liệu sản phẩm là **mức tham khảo**, không phải SLA đo được cho mọi người xem. Chất lượng thực tế phụ thuộc upstream, GOP, encoding, buffer, thiết bị, CDN và tuyến mạng.

### 6.1. Đổi latency có thể làm tăng buffering

Giảm độ trễ thường là giảm lượng buffer. Nếu mạng yếu hoặc jitter cao, player có thể đứng hình nhiều hơn. Trong bài thực hành, cần đo cả **end-to-end latency, startup time, rebuffer ratio và error rate**; không tối ưu duy nhất một con số độ trễ.

**Cách chọn ví dụ:**

- Lớp học một chiều: Live tiêu chuẩn với HLS khi latency vài giây chấp nhận được.
- Livestream bán hàng có hỏi đáp tức thì: đánh giá **RTS** và thử nghiệm thực tế theo mạng thiết bị.
- Video khóa học đã hoàn thiện: **VOD**, không phát lại từ Live như một luồng mới mỗi lần học viên xem.

## 7. Xử lý media với MPS: job, template và workflow

**ApsaraVideo Media Processing (MPS)**, trước đây có tên Media Transcoding Service (MTS), chuyên xử lý file audio/video một cách co giãn, thường với nguồn và kết quả trên **OSS**. Một media job có **input, output và tham số xử lý**; queue/pipeline điều phối xử lý bất đồng bộ.

Các tác vụ thường gặp:

- **Analyze:** lấy thông tin thời lượng, resolution, codec, stream.
- **Transcode/Encode:** tạo MP4, HLS hoặc bitrate/resolution khác.
- **Snapshot:** chụp thumbnail hoặc ảnh sprite.
- **Pack:** đóng gói media cho các định dạng phát hỗ trợ.
- **Watermark, subtitles:** đánh dấu bản quyền, gắn phụ đề.
- **Content moderation/Video AI:** phân tích, kiểm duyệt hoặc fingerprint theo tính năng được hỗ trợ.

### 7.1. Pipeline dùng workflow

~~~mermaid
flowchart LR
    OSSIN["OSS input bucket"] --> WF["MPS media workflow"]
    WF --> ANALYZE["Analyze"]
    ANALYZE --> TRANS["Transcode 360p/720p/1080p"]
    TRANS --> PACK["Pack / Snapshot / Review khi cấu hình"]
    PACK --> OUT["OSS output bucket"]
    OUT --> PUB["Publish / ứng dụng / CDN"]
    WF -. "Job status / event" .-> APP["Backend xử lý trạng thái"]
~~~

Trong MPS, workflow có **Input node** và **Publish node**; ở giữa có thể thêm Analyze, Encode, Snapshot, Pack và các node được hỗ trợ. Workflow có thể kích hoạt khi có file tại đường dẫn OSS đã chọn hoặc chạy thủ công. Việc upload thành công **không đảm bảo job xử lý hoàn tất ngay**.

| Khái niệm MPS | Ví dụ | Giá trị khi vận hành |
| --- | --- | --- |
| **Input** | `oss://media-input/videos/lesson-01.mp4` | Định vị đối tượng gốc |
| **Output** | `oss://media-output/lessons/01/` | Phân tách đầu ra, quản lý vòng đời |
| **Template** | H.264, 720p, 1,5 Mbps | Dùng lại cấu hình xử lý |
| **Job** | Một yêu cầu transcode file cụ thể | Có trạng thái/thời gian/thông báo |
| **Pipeline/queue** | Hàng đợi job trong Region | Quản lý throughput và giới hạn |
| **Workflow** | Analyze → Encode → Snapshot → Publish | Tự động hóa nhiều công đoạn |

Địa chỉ `oss://...` ở bảng chỉ mang tính minh họa; không nên giả định mọi API dùng nguyên chuỗi URI đó. Khi gọi OpenAPI thực tế phải cung cấp đúng cấu trúc **Input/Output** theo tài liệu của từng operation, và bucket/Region/pipeline phải tương thích.

### 7.2. MPS khác VOD ở điểm nào?

Nếu ứng dụng cần **thư viện video, VideoId, upload/playback credential, quản lý trạng thái và CDN playback**, VOD thường giảm lượng code phải tự triển khai. Nếu công ty đã có **kho tệp OSS và pipeline xử lý riêng** hoặc cần điều phối job đặc thù, MPS có thể phù hợp. Có thể dùng MPS đầu ra OSS rồi tích hợp CDN/player riêng, nhưng khi đó ứng dụng phải tự xử lý cấp quyền xem, trạng thái publishing và media catalogue.

Không nên xử lý cùng một media bằng cả template VOD và MPS một cách vô ý: tạo rendition trùng lặp dẫn đến hai bộ output và chi phí transcoding không cần thiết.

## 8. IMS: biên tập và sản xuất nội dung từ video

**Intelligent Media Services (IMS)** bổ sung khả năng sản xuất video, bao gồm timeline editing, cắt/ghép, phụ đề, hiệu ứng, template, biên tập live, chuyển đổi nội dung và một số tác vụ AI. Với tổ chức làm marketing hoặc đào tạo, IMS có thể biến nhiều bản ghi thành clip ngắn hoặc video có phụ đề theo mẫu thống nhất.

Ví dụ chuỗi công việc:

~~~text
Buổi phát Live dài 90 phút
       ↓ Live-to-VOD
VOD asset lưu bản ghi đầy đủ
       ↓ IMS: chọn đoạn 00:10–00:45, ghép bumper + phụ đề
Video highlight 35 giây hoặc 35 phút theo biên tập
       ↓ Render / duyệt nội dung
VOD phát qua CDN cho người xem đăng ký
~~~

Thời lượng, tính năng AI, render format và nơi đầu ra phụ thuộc cấu hình/phiên bản. IMS **không mặc nhiên thay thế** hệ thống đăng nhập, cấp quyền xem, CDN hoặc lưu trữ video nguồn. Chỉ thêm IMS khi thực sự cần chỉnh sửa/sản xuất; pipeline phát lại nguyên bản có thể dùng VOD mà không cần IMS.

## 9. Live-to-VOD: biến buổi phát thành video xem lại

Một kịch bản phổ biến là **sự kiện trực tiếp hôm nay trở thành bài học theo yêu cầu sau khi kết thúc**. Alibaba Cloud hỗ trợ **Live-to-VOD**: nhận/ghi luồng từ ApsaraVideo Live sang ApsaraVideo VOD, sau đó transcode, edit, review và phát qua CDN của VOD.

~~~mermaid
sequenceDiagram
    participant E as Encoder
    participant L as ApsaraVideo Live
    participant V as ApsaraVideo VOD
    participant APP as Ứng dụng
    participant P as Học viên
    E->>L: Push live stream
    L-->>P: Live playback qua streaming domain
    L->>V: Live-to-VOD record theo recording cycle
    V-->>APP: AddLiveRecordVideoComplete + VideoId
    V->>V: Transcode/compose/review nếu được cấu hình
    V-->>APP: Processing complete callback
    APP->>APP: Kiểm tra quyền và chuyển sang PUBLISHED
    P->>APP: Mở trang xem lại
    APP-->>P: PlayAuth hoặc playback URL được cấp quyền
~~~

**Recording cycle** ảnh hưởng khi nào xuất hiện từng file: một livestream kéo dài ba giờ, recording cycle một giờ có thể tạo nhiều đoạn ghi và đoạn đầu có thể sẵn sàng sớm hơn buổi phát kết thúc. Nếu cần một video hoàn chỉnh, chọn **merge/compose + transcode** theo cấu hình được hỗ trợ; phải đợi job và callback hoàn tất trước khi đăng `watch replay`.

### 9.1. Ba chiến lược Live-to-VOD

| Chiến lược | Mô tả | Phù hợp |
| --- | --- | --- |
| **Ghi rồi tự transcode** | Tự tạo rendition/thumbnail sau khi thu | Webinar muốn người xem phát lại nhanh, không biên tập |
| **Ghi và merge nhiều đoạn** | Nối những recording segment theo chu kỳ | Sự kiện dài cần một bản VOD |
| **Ghi → review/edit → publish** | Kiểm duyệt hoặc cắt đoạn trước khi phát hành | Nội dung đào tạo, nội dung phải rà soát bản quyền |

Nếu chỉ lưu bằng **Live recording to OSS**, file nằm tại bucket/đường dẫn đã chọn, còn media catalogue/playback permission phải được tự thiết kế hoặc nhập vào VOD theo quy trình được hỗ trợ. Đừng nhầm “record to OSS” với “record to VOD” là cùng một workflow.

## 10. Sự kiện bất đồng bộ và trạng thái media

Upload và transcode là tác vụ có thể mất hàng phút hoặc lâu hơn tùy dung lượng, template và queue. Ứng dụng nên quản lý trạng thái thay vì gọi API rồi lập tức trả link xem:

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> UPLOADING
    UPLOADING --> PROCESSING: UploadComplete
    UPLOADING --> FAILED: UploadFailed / timeout cần đối soát
    PROCESSING --> REVIEW: TranscodeComplete
    PROCESSING --> FAILED: JobFailed
    REVIEW --> PUBLISHED: Đủ điều kiện và đã duyệt
    REVIEW --> BLOCKED: Không đạt kiểm duyệt
    PUBLISHED --> ARCHIVED: Hết vòng đời
    FAILED --> PROCESSING: Retry hợp lệ
~~~

Trạng thái trên là **state machine minh họa của ứng dụng**, không phải các giá trị `Status` nguyên văn của Alibaba Cloud. Dùng API/SDK của sản phẩm để đọc trạng thái thực tế rồi ánh xạ vào hệ thống của mình.

### 10.1. Callback: HTTP hoặc MNS

ApsaraVideo VOD hỗ trợ **HTTP/HTTPS callback** và **Simple Message Queue (trước đây MNS)**. Với HTTP callback, endpoint của bạn nhận HTTP POST chứa event type, VideoId, status và timestamp; cần **xác minh tính xác thực** trước khi cập nhật database. Với MNS, consumer đọc event từ queue có quyền phù hợp; phù hợp khi cần tách biệt xử lý khỏi HTTP receiver.

Các event hữu ích gồm **FileUploadComplete**, **StreamTranscodeComplete**, **TranscodeComplete**, **AddLiveRecordVideoComplete**, **SnapshotComplete** và **WorkflowTaskComplete**. Không giả định một event luôn đến đúng một lần hoặc các event từ nhiều job luôn tới theo thứ tự mình mong muốn.

Ví dụ event **được chuẩn hóa trong backend**, không phải cấu trúc callback Alibaba Cloud bắt buộc:

~~~json
{
  "source": "alibaba-vod",
  "eventType": "TranscodeComplete",
  "videoId": "example-video-id",
  "status": "success",
  "eventTime": "2026-11-29T03:15:00Z",
  "jobId": "example-job-id"
}
~~~

Quy trình nhận sự kiện an toàn:

1. Kiểm tra phương thức, chữ ký/authentication của callback theo sản phẩm đang dùng. Không tin mỗi nội dung JSON hoặc IP do client tự khai.
2. Kiểm tra `VideoId` thuộc tài khoản/tenant và có job phù hợp trong database.
3. **Idempotency:** dùng event ID nếu có, hoặc khóa nghiệp vụ (`videoId` + loại event + job/task ID) để tránh xử lý lặp.
4. Cập nhật trạng thái bằng transaction và chặn chuyển trạng thái ngược (ví dụ event cũ không đưa PUBLISHED trở lại PROCESSING).
5. Nếu lỗi xử lý, ghi log có correlation ID; với HTTP callback phản hồi đúng quy ước retry, với MNS xử lý retry/dead-letter theo cấu hình queue.
6. Định kỳ đối soát các job kẹt bằng API đọc trạng thái, vì callback HTTP có giới hạn số lượt retry và có thể thất lạc.

**Không đưa AccessKey, signed ingest URL hay PlayAuth vào log callback.** Ghi VideoId, event type, thời điểm và error code là đủ cho nhiều tác vụ điều tra.

## 11. Vị trí triển khai, Region và phạm vi xử lý dữ liệu

Việc dùng CDN/POP toàn cầu không có nghĩa dữ liệu đã được xử lý trong Region người dùng. Khi chọn hạ tầng, cần phân biệt:

- **VOD storage region:** nơi media nguồn và media được quản lý/lưu.
- **MPS workflow region:** nơi job được thực thi và OSS bucket đầu vào/đầu ra được hỗ trợ theo quy tắc sản phẩm.
- **Live center:** nơi tiếp nhận luồng từ edge và chạy xử lý media thời gian thực.
- **Edge/CDN POP:** nơi phân phối bản sao hoặc đoạn media đến người xem.
- **Log, backup, key và AI processing:** có thể phát sinh nơi xử lý/lưu phụ, cần kiểm tra riêng.

Trong tình huống người xem chủ yếu tại Việt Nam, có thể đánh giá Live center Singapore nếu sản phẩm và nghĩa vụ dữ liệu cho phép; đây là **ứng viên để xác minh**, không phải bảo đảm về độ trễ hay tuân thủ. Với dữ liệu lớp học, video có mặt người, giọng nói hoặc hợp đồng khách hàng, cần xác định ràng buộc pháp lý, chính sách lưu trữ, vòng đời và phạm vi xử lý trước khi bật record/CDN/AI.

Hãy kiểm tra danh sách Region/Live center, domain, hỗ trợ DRM, loại công việc và dữ liệu log tại thời điểm triển khai. Một số tính năng chỉ khả dụng ở một số trung tâm/Region; ví dụ tài liệu Live về **DRM** nêu giới hạn theo live center. Không suy diễn rằng mọi sản phẩm có cùng tính năng trên toàn thế giới.

## 12. Bảo mật: ai được tải lên, ai được phát, ai được quản trị?

| Đối tượng | Rủi ro chính | Cách kiểm soát |
| --- | --- | --- |
| Người upload | Upload nội dung trái phép, đánh cắp credential | Xác thực user, quota upload, credential ngắn hạn, kiểm tra media |
| Streamer Live | Người lạ push vào stream key của sự kiện | **Signed ingest URL**, khóa quay vòng, giới hạn người phát |
| Viewer | Lấy/sao chép URL, hotlink, xem video chưa mua | Signed playback URL, PlayAuth, authorization tại backend, DRM nếu cần |
| Chủ nội dung | Lộ nội dung nhạy cảm/bản quyền | Video encryption, content moderation, watermark, policy công bố |
| Operator | Xóa media, xuất dữ liệu, thay quyền | RAM least privilege, MFA, audit, tách role deploy/admin |
| Callback receiver | Giả mạo event “transcode complete” hoặc “publish” | Xác minh callback, idempotency, đối soát API |
| CDN/cache | Rò rỉ file private hoặc public cache ngoài ý muốn | Cache policy, URL signing, token expiry, origin protection |

### 12.1. Phân biệt các lớp quyền

- **RAM policy** cấp quyền gọi API VOD/Live/MPS/OSS cho backend hoặc người vận hành. Không đưa AccessKey Secret dài hạn vào web/mobile.
- **Application authorization** xác định học viên nào mua khóa học hoặc người xem nào có vé. Đây là bước của hệ thống ứng dụng, không tự được RAM policy giải quyết.
- **Playback protection** dùng signed URL, playback credential, video encryption và DRM theo tính năng. Signature có thời hạn giảm rủi ro dùng lại, nhưng không thay logic cấp quyền.
- **CDN referer/IP restriction** hỗ trợ giảm hotlink; Referer có thể bị giả nên không đủ cho nội dung có giá trị cao.
- **HTTPS/TLS** bảo vệ dữ liệu trên đường truyền; chọn protocol/SDK và policy phù hợp.

### 12.2. Giới hạn PlayAuth và signed URL

**PlayAuth** là credential để lấy playback URL qua ApsaraVideo Player SDK; không phải một URL phát vĩnh viễn. TTL credential và TTL playback URL **là hai thời gian khác nhau**. Nếu ứng dụng caching PlayAuth quá lâu, người xem có thể nhận lỗi hết hạn; nếu cấp signed URL quá lâu, liên kết dễ bị chia sẻ.

Nếu ứng dụng cần quyền xem nội dung trả phí: kiểm tra session/đơn hàng → backend cấp PlayAuth có thời hạn → player phát theo format/DRM hỗ trợ. Khi khóa học bị thu hồi quyền, cần tính đến **các URL đã cấp còn hiệu lực tới khi hết hạn**, chính sách cache và phương án thu hồi theo sản phẩm.

**DRM** khác watermark. Watermark giúp đánh dấu nội dung; DRM dùng cơ chế mã hóa và quản lý quyền giải mã qua player/license. Khả năng DRM thay đổi theo live center, VOD edition và thiết bị. Không dùng “có DRM” làm bảo đảm tuyệt đối chống quay màn hình hoặc sao chép ngoài luồng.

## 13. Thiết kế playback và trải nghiệm người dùng

Một video “đã phát được” vẫn có thể đem lại trải nghiệm kém nếu mất quá lâu để bắt đầu hoặc rebuffer nhiều lần. Các chỉ số cơ bản:

| Chỉ số | Ý nghĩa | Dấu hiệu cần điều tra |
| --- | --- | --- |
| **Startup time** | Từ nhấn Play đến khung hình đầu | DNS/TLS/CDN miss, manifest, token, player startup |
| **Rebuffer ratio/time** | Tỷ lệ/thời gian video bị đứng để tải đệm | Bitrate cao, mạng yếu, CDN hoặc origin chậm |
| **Playback failure rate** | Tỷ lệ phiên xem không phát được | 403/404/5xx, codec, DRM, URL hết hạn |
| **Average watch time / completion** | Mức độ hoàn thành nội dung | Phân tích sản phẩm, không luôn là lỗi kỹ thuật |
| **Live end-to-end latency** | Khoảng cách sự kiện thật và khung hình người xem | Encoder, GOP, network, server buffer, player |
| **Live ingest stability** | Tần suất drop/disconnect/reconnect | Upstream mạng streamer, encoder, signed URL |
| **Transcoding queue/job latency** | Thời gian từ upload đến rendition sẵn sàng | Template nặng, hàng đợi, lỗi input |
| **CDN hit ratio/origin fetch** | Mức cache giúp giảm tải origin | Cache-control, signed URL, phân mảnh key |

Khi đo, phân nhóm theo **thiết bị, ISP, khu vực, protocol, rendition và phiên bản player**. Một giá trị trung bình toàn hệ thống có thể che lỗi nghiêm trọng trên mạng di động hoặc iOS cũ.

## 14. Chi phí video: cần dự toán toàn pipeline

Giá thành phụ thuộc số lượng giờ video, số rendition, số người xem, thời gian phát, traffic CDN, recording, lưu trữ và tính năng AI. Không thể ước lượng đầy đủ chỉ bằng chi phí ECS hoặc dung lượng tệp gốc.

| Nhóm chi phí | VOD | Live | MPS/IMS |
| --- | --- | --- | --- |
| **Lưu trữ** | Video gốc + rendition, thumbnail, bản ghi | Recording sang OSS/VOD khi bật | OSS input/output, dự án biên tập |
| **Transcoding** | Theo duration/specification/output | Theo thời lượng/độ phân giải stream live và template | Theo job, output duration, codec/độ phân giải |
| **Phân phối** | CDN traffic hoặc bandwidth theo cấu hình | Live/RTS playback acceleration | CDN riêng nếu xuất media để phát |
| **Xử lý bổ sung** | Review, DRM, AI, editing | Snapshot, record, time shifting, moderation, stream forwarding | Snapshot, packaging, fingerprint, AI/edit/render |
| **Vận hành** | API, callback, logs, người quản trị | Encoder/monitoring, trực sự kiện, cảnh báo | Queue, retry, kiểm tra output, lưu vết |

Một mô hình ước tính **có chủ đích đơn giản hóa**:

~~~text
total_monthly_cost =
    storage_of_source_and_outputs
  + transcode_and_packaging
  + CDN_or_streaming_delivery
  + live_recording_and_processing
  + moderation_DRM_AI_editing_if_enabled
  + logs_monitoring_and_operations
~~~

Ví dụ **ước lượng lưu lượng**: 100 người cùng xem một giờ ở bitrate trung bình 1 Mbps tiêu thụ khoảng **45 GB** media download (100 × 1 Mbps × 3.600 giây ÷ 8), trước phần overhead và khác biệt codec/ABR. Nếu tăng người xem gấp mười hoặc bitrate cao gấp đôi, tổng traffic tăng tương ứng. Đây là ước lượng dữ liệu, **không phải hóa đơn Alibaba Cloud**; còn phải đối chiếu cách đo traffic/bandwidth, vùng, gói và giá thật.

**Khi tối ưu:** dùng ABR phù hợp, codec được thiết bị hỗ trợ, CDN đúng miền người xem, TTL/cache hợp lý, retention cho nguồn/đầu ra không dùng, dừng các tính năng Live không cần và tránh transcode hai lần. Đặt cảnh báo chi phí bất thường, đặc biệt với **signed URL bị tắt** hoặc stream bị hotlink gây traffic ngoài dự kiến.

## 15. Thực hành A: xây dựng thư viện video theo yêu cầu

**Tình huống:** nền tảng đào tạo cho phép giảng viên upload MP4, xử lý thành chất lượng 360p và 720p, sau khi kiểm duyệt mới cho học viên có quyền xem. Backend dùng Spring Boot, database RDS; ứng dụng có thể chạy trên ECS/ACK. Media dùng **VOD** và CDN.

### 15.1. Các bước trên console và backend

1. **Kích hoạt VOD** tại Region phù hợp, cấu hình storage và accelerated domain theo yêu cầu.
2. **Tạo RAM role** cho backend chỉ có API VOD cần dùng: tạo credential upload, đọc trạng thái, playback authorization, quản lý media của ứng dụng theo phạm vi hỗ trợ.
3. **Tạo transcoding template group** gồm 360p/720p và thumbnail; kiểm tra codec, audio, aspect ratio và giới hạn sản phẩm.
4. **Backend nhận yêu cầu upload** từ user đã đăng nhập, tạo bản ghi media `CREATED`, gọi API cấp upload credential; trả lại thông tin upload và lưu **VideoId**.
5. **Client upload** bằng SDK phù hợp. Backend không cần nhận toàn bộ tệp qua chính API Spring Boot nếu có phương thức upload trực tiếp được hỗ trợ.
6. **Cấu hình event notifications** VOD qua MNS hoặc HTTP/HTTPS có xác thực. Khi `FileUploadComplete` tới, cập nhật `PROCESSING`.
7. Khi có `TranscodeComplete`, kiểm tra status thật, thumbnail và review; chỉ chuyển `PUBLISHED` khi người duyệt hoặc policy được phép.
8. **Backend kiểm tra enrollment** khi có request xem, cấp PlayAuth có hạn hoặc signed URL phù hợp; dùng player tương thích.
9. **Đo chất lượng:** startup, rebuffer, 403 do credential hết hạn, số video xử lý thất bại, storage và egress.

### 15.2. Pseudocode backend (minh họa)

~~~java
// Pseudocode mô tả luồng nghiệp vụ, không phải SDK Alibaba Cloud chạy trực tiếp.
UploadSession startUpload(User user, MediaRequest request) {
    requireAuthenticated(user);
    requireUploaderPermission(user, request.courseId());
    validateFileTypeAndSize(request);
    VodUploadGrant grant = vod.issueTemporaryUploadGrant(request.title());
    mediaRepository.save(request.courseId(), user.id(), grant.videoId(), "UPLOADING");
    return new UploadSession(grant.videoId(), grant.uploadAddress(), grant.credential());
}

PlaybackGrant requestPlayback(User user, String videoId) {
    Media media = mediaRepository.findOwnedRecord(videoId);
    requirePublished(media);
    requireEnrollmentOrPurchase(user, media.courseId());
    return vod.issueShortLivedPlaybackGrant(videoId);
}
~~~

**Không dùng class/method ở pseudocode như tên SDK có sẵn.** Khi triển khai thật, dùng SDK/OpenAPI chính thức, xử lý retry/expiry của upload credential và không log nội dung credential.

### 15.3. Test matrix

| Test | Đầu vào | Kết quả mong đợi |
| --- | --- | --- |
| V1 | User hợp lệ upload MP4 ngắn | Nhận VideoId + credential, media chuyển đúng trạng thái |
| V2 | Request upload khi chưa đăng nhập | Bị từ chối tại ứng dụng |
| V3 | File không phù hợp chính sách hoặc quá lớn | Validation từ chối an toàn |
| V4 | Transcode chưa hoàn tất, user yêu cầu xem | Chưa cấp playback cho video chưa PUBLISHED |
| V5 | Có `TranscodeComplete` hợp lệ | Rendition sẵn sàng, trạng thái có thể chuyển REVIEW |
| V6 | Callback bị gửi lặp | Không xuất bản hoặc tính tiền hai lần |
| V7 | Học viên không có enrollment | Không nhận PlayAuth |
| V8 | Học viên có quyền, credential còn hạn | Phát được qua player hỗ trợ |
| V9 | Credential phát hết hạn | Xử lý refresh/cấp lại theo policy |
| V10 | Transcode lỗi hoặc video Blocked | Không phát hành, hiển thị trạng thái và retry có kiểm soát |

## 16. Thực hành B: livestream có bản xem lại

**Tình huống:** một cửa hàng phát sự kiện bán hàng 60 phút, khán giả xem trực tiếp và có thể xem lại sau sự kiện. Cần giới hạn người được phát, hạn chế hotlink và lưu bản ghi sau kiểm duyệt.

### 16.1. Quy trình triển khai tổng quan

1. Kích hoạt **ApsaraVideo Live** và **VOD**; xác định Region VOD, **live center** được hỗ trợ và luồng dữ liệu được phép.
2. Chuẩn bị **hai domain**: push domain và playback domain; cấu hình CNAME/chứng chỉ và **associate** domain đúng theo tài liệu.
3. Bật URL signing để bảo vệ **ingest** và **playback**, lưu key/signing logic an toàn trong backend. Không đưa stream key vĩnh viễn vào code public.
4. Cấu hình encoder OBS/mobile: H.264/AAC với độ phân giải, bitrate và GOP phù hợp. Chọn ingest protocol được hỗ trợ.
5. Bật transcode Live nếu cần nhiều rendition, chọn cách phát **standard HLS/FLV** hoặc **RTS** theo latency và SDK mục tiêu.
6. Cấu hình **Live-to-VOD recording cycle** và template group; quyết định lưu riêng từng đoạn hay merge sau buổi.
7. Chạy thử private rehearsal: push → nhận Live → xem từ ít nhất hai ISP/thiết bị → dừng/reconnect → nhận callback record/transcode.
8. Sau khi buổi phát kết thúc và job hoàn tất, nhận VideoId của recording, thực hiện kiểm duyệt, chuyển thành video VOD cho người mua hàng xem lại.
9. Theo dõi Live bandwidth/traffic, tỷ lệ buffer, thời gian khởi động, lỗi ingest, chi phí recording/transcode, và cảnh báo traffic bất thường.

### 16.2. Những lỗi hay gặp

| Hiện tượng | Khả năng nguyên nhân | Kiểm tra |
| --- | --- | --- |
| OBS báo không connect | Signed ingest URL sai/hết hạn, domain chưa associate, encoder/protocol sai | URL, thời gian, DNS, encoder logs |
| Người phát push được nhưng không xem được | Chưa cấu hình playback domain/CDN, URL hết hạn, chưa có stream | Domain, active stream, playback URL, player |
| Người xem bị 403 | URL signing/expiration, IP/referer policy, DRM/geo restriction | Error code và access-control policy |
| Video giật | Uplink yếu, bitrate cao, GOP/buffer, CDN hoặc player | Ingest metrics, QoE, thử mạng khác |
| Độ trễ cao | HLS nhiều segments, GOP/buffer lớn | Protocol, latency setting, mục tiêu use case |
| Live dừng sau mất mạng | Encoder ngừng push, không reconnect | OBS/Push SDK, backup network |
| Không có bản ghi VOD | Live-to-VOD chưa bật, recording cycle chưa kết thúc, job thất bại | Recording config, VOD media/event, logs |
| Có bản ghi nhưng chưa phát được | Chưa transcode/merge/review xong | VideoId, job status, TranscodeComplete |
| Chi phí tăng sau khi tắt sự kiện | URL còn bị hotlink, record/transcode/traffic vẫn chạy, domain không được kiểm soát | Billing, active streams, URL signing, alert |

## 17. Checklist vận hành và giám sát

Một dịch vụ video production cần theo dõi cả **nguồn**, **xử lý**, **phân phối** và **quyền**:

| Nhóm | Metric / sự kiện nên theo dõi | Hành động khi vượt ngưỡng |
| --- | --- | --- |
| Upload | Tỷ lệ thất bại, upload duration, credential expiry | Retry/upload lại theo điều kiện, cấp credential mới |
| Transcoding | Queue wait, job duration, failed jobs | Rà template/codec/quota, retry có giới hạn |
| Live ingest | Disconnects, drop frames, input bitrate | Kiểm tra encoder/uplink, backup |
| Live playback | End-to-end latency, viewer error, rebuffer | Chọn protocol, GOP, điều chỉnh bitrate/buffer |
| VOD playback | Startup, 403/404, 5xx, player failure | Kiểm tra URL/credential, trạng thái media, CDN |
| Security | URL-signing failure, request bất thường, hotlink | Quay vòng key, policy và cảnh báo |
| Events | Callback delay, retry, dead-letter/queue depth | Xử lý worker, đối soát job |
| Budget | Traffic/bandwidth, recording/transcoding minutes, storage | Tối ưu rendition/retention, cảnh báo phí |

Lưu **correlation ID** giữa bản ghi ứng dụng (`lessonId`/`eventId`), **VideoId/StreamName**, job ID và event time. Không ghi nguyên signed URL, AccessKey hoặc thông tin người học nhạy cảm vào log quan sát.

### 17.1. Runbook khi người xem báo “video không phát”

1. Xác định **đây là Live hay VOD**, thời gian, thiết bị, ISP, URL domain, error code và request ID.
2. Kiểm tra người xem có quyền xem không; API backend có cấp PlayAuth/URL còn hạn không.
3. Với VOD, kiểm tra VideoId, trạng thái upload/transcode/review và format có tương thích player.
4. Với Live, kiểm tra encoder còn push, active stream, ingest/playback domain được associate và live center.
5. Kiểm tra DNS/CNAME, TLS, URL signing, referer/IP/geo/DRM, không vô hiệu hóa bảo vệ chỉ để thử.
6. Kiểm tra request manifest/segment ở Network tab và response code 403/404/5xx.
7. Đối chiếu CloudMonitor/CDN/player QoE, job logs và callback; phân tách lỗi riêng thiết bị với lỗi toàn hệ thống.
8. Khắc phục tại đúng lớp (credential, domain, codec, template, bitrate, network), kiểm thử lại từ người dùng đại diện và lưu bằng chứng.

## 18. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Dùng Live cho toàn bộ bài giảng ghi sẵn | Tốn công ingest và không phù hợp xem lại, seek | Dùng VOD cho media đã lưu |
| Dùng một MP4 bitrate cao cho mọi người xem | Mạng yếu giật/khởi động chậm | Transcoding phù hợp và ABR |
| Xem API tạo upload thành công là đã phát được | 404/Not Ready khi transcoding chưa xong | Chờ event và kiểm tra trạng thái |
| Coi domain ingest là domain playback | Encoder push được nhưng player không xem | Cấu hình cặp domain đúng |
| Không bảo vệ URL ingest hoặc playback | Người lạ push/hotlink, chi phí tăng | URL signing, token ngắn hạn |
| Dùng URL signed thay cho quyền người dùng | Bị chia sẻ link nội dung trả phí | Xác thực/ủy quyền trong backend trước khi cấp URL |
| Không xác thực callback | Có thể bị giả mạo event để publish video | Xác minh chữ ký và đối soát |
| Chỉ tối ưu latency | Giảm buffer quá mức làm giật | Cân bằng latency/rebuffer/startup |
| Không phân biệt Live center và CDN POP | Sai giả định vị trí xử lý dữ liệu | Kiểm kê luồng và Region thật |
| MPS và VOD cùng transcode lặp | Tốn chi phí và khó quản lý rendition | Chọn một pipeline xử lý chính |
| Không dự toán bandwidth khi nhiều người xem | Hóa đơn tăng theo traffic | Mô hình viewer×duration×bitrate và alert |
| Không kiểm soát bản ghi sau sự kiện | Lộ nội dung/bản quyền hoặc lưu quá lâu | Review, access policy và retention |

## 19. Case study: nền tảng học trực tuyến kết hợp Live và VOD

**Bối cảnh giả định:** một nền tảng dạy lập trình có 10.000 học viên, 200 bài giảng ghi sẵn và 10 buổi livestream mỗi tháng. Ứng dụng Spring Boot quản lý khóa học, enrollment và đơn hàng trên RDS; frontend dùng web/mobile. Phần backend chạy trên ECS hoặc ACK. Yêu cầu: video trả phí phải có authorization, buổi Live phát ổn định cho học viên tại Việt Nam, có bản xem lại và giới hạn chi phí.

**Thiết kế đề xuất:**

~~~mermaid
flowchart TB
    TEACHER["Giảng viên: upload MP4"] --> API["Spring Boot API + RAM role"]
    API --> VOD["ApsaraVideo VOD: VideoId, transcode, review"]
    OBS["Giảng viên: OBS / camera"] --> LIVE["ApsaraVideo Live: ingest / live center"]
    LIVE --> LIVEDIST["Streaming domain / CDN"]
    LIVE --> RECORD["Live-to-VOD record"]
    RECORD --> VOD
    VOD --> VODDIST["VOD accelerated domain / CDN"]
    API --> DB["RDS: course, entitlement, media status"]
    VOD -. "Completion events" .-> EVENT["MNS / authenticated HTTP callback"]
    EVENT --> API
    STUDENT["Học viên"] --> API
    API -->|PlayAuth khi đủ quyền| STUDENT
    LIVEDIST --> PLAYER["ApsaraVideo Player"]
    VODDIST --> PLAYER
    PLAYER --> STUDENT
~~~

Các quyết định:

1. **VOD** lưu và phân phối 200 bài giảng; chỉ transcode các rendition cần dùng (ví dụ 360p/720p/1080p khi nguồn cho phép).
2. **Live** xử lý buổi giảng trực tiếp; chọn HLS nếu yêu cầu ổn định/thiết bị nhiều loại là ưu tiên hoặc đánh giá RTS nếu có tương tác cần latency rất thấp.
3. **Live-to-VOD** ghi các buổi Live, đợi callback rồi **review** trước khi phát bản ghi.
4. Backend xác minh enrollment **trước** cấp playback credential; RAM của backend chỉ có API cần thiết.
5. Dùng event notification để cập nhật media status; không để người xem tự đổi trạng thái Published.
6. Đo startup, rebuffer, failure, ingest stability, transcoding job duration và storage/traffic billing.
7. Xác minh Live center/VOD storage/CDN/log và điều kiện dữ liệu; chọn retention cho media và record.

**Đánh đổi:** video ngắn đã có format tương thích có thể dùng No Transcoding để giảm chi phí; bài học cần mobile bitrate thấp và seek mượt nên có thể cần nhiều rendition. Với một lớp live chỉ nghe nhìn, RTS có thể không đem lại lợi ích đủ để bù mức phí và điều kiện tương thích.

## 20. Bài thực hành cuối bài

Bạn được giao thiết kế tính năng video cho một website bán hàng: mỗi sản phẩm có clip 30–90 giây, mỗi tuần có một livestream 2 giờ, người mua được xem lại trong 30 ngày, một số video trả phí và tất cả phải được thống kê QoE.

**Yêu cầu:**

1. Chọn dịch vụ chính cho clip ghi sẵn, livestream, bản xem lại, thumbnail, cắt highlight và lưu source. Giải thích vì sao mỗi sản phẩm cần hoặc không cần MPS/IMS.
2. Vẽ ba sơ đồ: VOD upload-to-playback, Live ingest-to-viewer và Live-to-VOD recording.
3. Lập bảng protocol, codec, GOP/bitrate giả định cho mobile 4G và desktop; nêu cách đo latency, rebuffer, startup.
4. Thiết kế quyền upload và playback cho người dùng đã mua hàng; phân biệt RAM, upload credential, PlayAuth, signed URL và DRM.
5. Xây dựng state machine media và cách nhận **FileUploadComplete**, **TranscodeComplete**, **AddLiveRecordVideoComplete** với xử lý trùng lặp.
6. Lập test matrix gồm Live URL hết hạn, encoder mất mạng, VOD chưa xử lý xong, codec không tương thích, user chưa mua hàng, callback giả mạo và CDN 403.
7. Ước lượng egress cho 1.000 người xem một sự kiện dài 1 giờ ở bitrate trung bình 1,5 Mbps; ghi giả định và hạng mục phí còn thiếu.
8. Viết runbook xử lý khi livestream vẫn push thành công nhưng người xem trên mobile bị giật, và khi recording có VideoId nhưng chưa phát được.

**Tiêu chí đạt:** nêu đúng ranh giới của Live/VOD/MPS/IMS, giải thích dữ liệu đi đâu, không publish trước khi xử lý/review xong, không dùng URL có thời hạn thay cho quyền người dùng, biết đo chất lượng/chi phí và kiểm tra cả luồng thất bại.

## 21. Câu hỏi tự kiểm tra

**1. VOD và Live khác nhau cơ bản ở đâu?** VOD phát media đã được lưu/quản lý; Live xử lý luồng đang được tạo và phân phối theo thời gian thực.

**2. Dùng MPS khi nào?** Khi cần điều phối job/workflow xử lý tệp media, thường đặt trong OSS; VOD là lựa chọn nếu cần thêm thư viện media và playback workflow.

**3. Live center có đồng nghĩa điểm CDN gần người xem không?** Không. Live center xử lý media; POP có vai trò ingest/distribution tại edge.

**4. Vì sao không thể phát mọi video ngay sau khi có VideoId?** Upload và transcoding là bất đồng bộ; cần chờ sự kiện phù hợp và trạng thái playback hợp lệ.

**5. PlayAuth có thay cho enrollment/authorization không?** Không. Backend phải quyết định ai được nhận PlayAuth.

**6. Để dùng Live-to-VOD phải bật gì?** Live và VOD phải hoạt động; cấu hình recording, template/đích, callback và quyền cần thiết.

**7. Vì sao HLS tiêu chuẩn thường trễ hơn RTS?** HLS dùng segment và buffer; RTS dùng đường truyền/protocol tối ưu cho độ trễ thấp hơn khi môi trường phù hợp.

**8. MPS transcode xong nghĩa là đã phân phối cho người xem chưa?** Chưa. Cần nơi lưu, URL/đường phân phối, player, authorization và trạng thái publish.

**9. Khi video private bị phát lậu, chỉ bật Referer restriction đã đủ chưa?** Không. Referer dễ bị giả; cân nhắc signed URL, PlayAuth, encryption/DRM và quyền ứng dụng.

**10. Chỉ số nào phản ánh trải nghiệm xem tốt hơn mỗi số người xem?** Playback failure rate, startup time, rebuffer ratio, Live latency, bitrate thực tế và lỗi theo mạng/thiết bị.

## 22. Tài liệu chính thức Alibaba Cloud

Các nguồn chính thức dưới đây giúp kiểm tra tên sản phẩm, workflow và giới hạn. **Danh sách Region, live center, codec, DRM, cách tính phí và giao diện console có thể đổi**; cần đối chiếu tại thời điểm triển khai.

1. [ApsaraVideo VOD – Overview](https://www.alibabacloud.com/help/en/vod/user-guide/overview-19): upload, lưu trữ, xử lý, CDN và playback credential.
2. [ApsaraVideo VOD – Media processing](https://www.alibabacloud.com/help/en/vod/user-guide/overview-media-processing/): transcoding, snapshot, watermark, review và workflow.
3. [ApsaraVideo VOD – Media upload](https://www.alibabacloud.com/help/en/vod/user-guide/media-uploader-t): upload credential và các event upload/processing.
4. [ApsaraVideo VOD – Media playback](https://www.alibabacloud.com/help/en/vod/user-guide/video-play-f): playback status, URL, credential và video security.
5. [ApsaraVideo VOD – Obtain playback credential](https://www.alibabacloud.com/help/en/vod/user-guide/use-playback-credentials-to-play-videos): PlayAuth, hạn dùng và giới hạn player.
6. [ApsaraVideo VOD – Event notification](https://www.alibabacloud.com/help/en/vod/user-guide/overview-event-notification): HTTP/MNS callback, loại sự kiện và retry.
7. [ApsaraVideo VOD – Live to VOD](https://www.alibabacloud.com/help/en/vod/use-cases/live-to-vod): recording cycle, merge/transcoding và callback VideoId.
8. [ApsaraVideo VOD – Billing overview](https://www.alibabacloud.com/help/en/vod/product-overview/billing-overview): storage, transcoding, CDN/egress và tính năng bổ sung.
9. [ApsaraVideo Live – What is ApsaraVideo Live?](https://www.alibabacloud.com/help/en/live/product-overview/what-is-apsaravideo-live): ingest, live center, processing, streaming.
10. [ApsaraVideo Live – Streaming domain names](https://www.alibabacloud.com/help/en/live/user-guide/streaming-domains): push/playback domain và liên kết.
11. [ApsaraVideo Live – Ingest a stream](https://www.alibabacloud.com/help/en/live/user-guide/live-stream-ingest): encoder, RTMP/SRT/ARTC và xử lý RTSP.
12. [ApsaraVideo Live – Configure live streaming latency](https://www.alibabacloud.com/help/en/live/user-guide/configure-the-live-streaming-latency): GOP, HLS/FLV/RTMP và buffer.
13. [ApsaraVideo Live – RTS overview](https://www.alibabacloud.com/help/en/live/rts-overview): so sánh RTS với live tiêu chuẩn.
14. [ApsaraVideo Live – Access control](https://www.alibabacloud.com/help/en/live/user-guide/access-control): URL signing, hotlink protection và policy.
15. [ApsaraVideo Live – Billing overview](https://www.alibabacloud.com/help/en/live/product-overview/billing-overview): traffic/RTS và xử lý media.
16. [MPS – What is ApsaraVideo Media Processing?](https://www.alibabacloud.com/help/en/mps/product-overview/what-is-apsaravideo-media-processing): transcode và mô hình dùng OSS.
17. [MPS – Workflow overview](https://www.alibabacloud.com/help/en/mps/workflow-overview): Input/Publish, Analyze/Encode/Snapshot/Pack.
18. [MPS – Features](https://www.alibabacloud.com/help/en/mps/product-overview/features): media processing, watermark, AI/format.
19. [IMS – Intelligent production](https://www.alibabacloud.com/help/en/ims/getting-started/introduction-of-intelligent-production-function): biên tập, template và production.

**Ghi nhớ để thiết kế:** trước tiên xác định **media đang phát hay tệp đã có**, nhu cầu xử lý, thiết bị/độ trễ, quyền phát và vị trí dữ liệu. Sau đó mới chọn dịch vụ, pipeline, CDN/player, callback và mô hình chi phí. Một hệ thống video tốt được kiểm chứng bằng **media phát đúng cho người có quyền**, **chất lượng ổn định** và **chi phí có thể dự báo**.
