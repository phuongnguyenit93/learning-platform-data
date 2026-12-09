# Tải lại động, tính nhất quán và thời điểm giá trị mới có hiệu lực

Cấu hình mô tả cách một chương trình hoặc dịch vụ cần hoạt động: địa chỉ dịch vụ phụ thuộc, timeout, giới hạn tài nguyên, chính sách retry, feature flag, mức log, thông tin kết nối và nhiều tham số khác. Trong lập trình khai báo, cấu hình thường được xem là một phần của trạng thái mong muốn. Ứng dụng đọc cấu hình, diễn giải nó thành trạng thái hoạt động và tiếp tục chạy theo trạng thái đó.

Khi cấu hình thay đổi, một câu hỏi quan trọng xuất hiện: **giá trị mới có hiệu lực từ lúc nào và ở phạm vi nào?** Việc ghi file thành công hoặc API trả về thành công không bảo đảm mọi request, thread hay instance đang chạy đã dùng giá trị mới. Một số cấu hình chỉ được đọc lúc khởi động; một số có thể tải lại động; một số cần restart hoặc rollout; và trong hệ thống phân tán, các instance có thể nhận cùng một phiên bản ở những thời điểm khác nhau.

Thiết kế reload tốt cần xác định rõ nguồn cấu hình, cách phát hiện thay đổi, cách kiểm tra và công bố phiên bản mới, tính nhất quán giữa các trường, thời điểm áp dụng, hành vi khi reload lỗi và cách quan sát phiên bản đang chạy. Mục tiêu là để hệ thống chuyển sang cấu hình mới có kiểm soát, không tạo trạng thái nửa cũ nửa mới.

## 1. Cấu hình là đầu vào của trạng thái hoạt động

### Cấu hình tĩnh và cấu hình động

Có thể chia cấu hình theo thời điểm ứng dụng đọc và khả năng thay đổi:

- **Cấu hình khởi động (startup configuration):** được đọc khi process khởi động và thường giữ nguyên trong suốt vòng đời process. Ví dụ cổng listen, kích thước pool thread được tạo một lần hoặc cấu hình runtime cần khởi tạo thư viện.
- **Cấu hình tải lại được (reloadable configuration):** có thể được đọc và áp dụng khi process đang chạy. Ví dụ mức log, ngưỡng cảnh báo, feature flag hoặc timeout mà thành phần sử dụng hỗ trợ cập nhật.
- **Cấu hình cần tái khởi động (restart-required configuration):** thay đổi nguồn có thể được phát hiện nhưng thành phần phụ thuộc không hỗ trợ đổi tại chỗ. Cần restart process, tạo Pod mới hoặc rollout.

Đây là phân loại theo hành vi của ứng dụng, không phải theo định dạng file. YAML, JSON, properties, environment variable hay ConfigMap đều có thể chứa cả trường động lẫn trường chỉ có hiệu lực khi khởi động.

### Cấu hình không phải dữ liệu nghiệp vụ

Cấu hình thường xác định chính sách hoặc cách vận hành của ứng dụng; dữ liệu nghiệp vụ là thông tin được ứng dụng tạo và xử lý trong hoạt động bình thường. Ranh giới có thể khác nhau giữa hệ thống, nhưng cần xác định rõ vì chúng có vòng đời, quyền truy cập, lịch sử và yêu cầu nhất quán khác nhau.

Ví dụ:

| Giá trị | Thường được xem là | Lý do |
|---|---|---|
| Timeout gọi dịch vụ | Cấu hình | Thay đổi cách ứng dụng thực thi |
| Số lượng kết nối tối đa | Cấu hình | Điều khiển tài nguyên runtime |
| Trạng thái đơn hàng | Dữ liệu nghiệp vụ | Được tạo và thay đổi bởi nghiệp vụ |
| Feature flag | Cấu hình/chính sách | Bật hoặc tắt một nhánh hành vi |
| API key hoặc mật khẩu | Bí mật cấu hình (secret) | Cần cơ chế bảo vệ và xoay vòng riêng |
| Nội dung email của khách hàng | Dữ liệu nghiệp vụ | Là dữ liệu được ứng dụng xử lý |

Không nên lưu secret như một giá trị cấu hình thông thường trong file có quyền đọc rộng hoặc log. Secret cần nguồn cấp, phân quyền, mã hóa, audit và quy trình rotation phù hợp.

### Desired configuration và effective configuration

Trong một hệ thống có reload, nên phân biệt:

- **Desired configuration:** phiên bản cấu hình mà control plane hoặc người quản trị muốn áp dụng.
- **Loaded configuration:** nội dung mà process đã đọc và phân tích thành công.
- **Effective configuration:** cấu hình thực sự đang được các thành phần dùng để xử lý.

Ba trạng thái này có thể khác nhau trong một khoảng thời gian. Ví dụ, control plane đã phát hành phiên bản 42, process đã tải phiên bản đó nhưng một connection pool chưa được tái cấu hình; hoặc một instance khác vẫn chạy phiên bản 41.

Việc theo dõi chỉ số desired_version là chưa đủ. Cần quan sát loaded_version và, nếu có thể, effective_version ở từng thành phần hoặc instance.

## 2. Các cách phát hiện thay đổi cấu hình

Ứng dụng chỉ có thể reload khi biết có thay đổi hoặc chủ động đọc lại cấu hình theo một lịch xác định.

### Đọc một lần lúc khởi động

Đây là cách đơn giản nhất:

1. Đọc file hoặc environment variable.
2. Parse và validate.
3. Khởi tạo các thành phần phụ thuộc.
4. Chạy process với cấu hình đã nạp.

Ưu điểm là hành vi dễ dự đoán và ít trạng thái đồng thời. Nhược điểm là thay đổi cấu hình thường cần restart hoặc rollout. Với container, việc thay environment variable thường cần tạo Pod mới vì process hiện tại không tự nhận giá trị môi trường mới.

### Polling theo chu kỳ

Ứng dụng định kỳ kiểm tra nguồn cấu hình, ví dụ mỗi 30 giây:

~~~java
while (!shutdownRequested) {
    ConfigDocument latest = configClient.fetch();
    if (latest.version() > currentVersion) {
        reload(latest);
    }
    sleep(pollInterval);
}
~~~

Polling dễ triển khai và có thể hoạt động với nguồn không hỗ trợ event. Đổi lại, thay đổi có độ trễ tối đa gần bằng chu kỳ polling cộng thời gian tải và áp dụng. Polling quá thường xuyên tạo tải; polling quá chậm làm cấu hình mới có hiệu lực muộn.

Nên dùng version, ETag hoặc revision để chỉ tải nội dung khi nguồn đã đổi. Cần có timeout, backoff, jitter và xử lý lỗi mạng.

### Watch event hoặc subscription

Nguồn cấu hình có thể phát sự kiện khi nội dung thay đổi: file watcher, message bus, database notification, watch API hoặc subscription từ configuration service.

Event thường giúp phản ứng nhanh hơn polling, nhưng cần hiểu các giới hạn:

- Event có thể bị gộp, lặp, đến sai thứ tự hoặc bị mất khi subscriber ngắt kết nối.
- Một lần ghi file có thể tạo nhiều event cho cùng một thay đổi.
- Một event có thể chỉ báo có thay đổi, không chứa snapshot hoàn chỉnh.
- Watcher có thể không hoạt động đáng tin cậy trên một số filesystem mạng hoặc môi trường container.

Vì vậy, event nên được xem là tín hiệu để đọc lại phiên bản mới từ nguồn có thẩm quyền. Sau khi reconnect, subscriber nên đồng bộ lại version hiện tại thay vì giả định đã nhận đủ mọi event.

### Reload theo yêu cầu quản trị

Một endpoint nội bộ, signal hoặc lệnh quản trị có thể yêu cầu ứng dụng đọc lại cấu hình. Ví dụ:

~~~bash
kill -HUP <pid>
~~~

Signal chỉ phù hợp khi process và thư viện hỗ trợ xử lý an toàn. Handler không nên thực hiện parse file, cấp phát lớn hoặc thao tác blocking trực tiếp trong signal context; thường chỉ đặt cờ để một luồng quản lý thực hiện reload.

Endpoint reload phải được bảo vệ bằng authentication/authorization và audit. Nếu bất kỳ người dùng nào cũng có thể gọi endpoint này, họ có thể gây tải, thay đổi hành vi hoặc kích hoạt lỗi lặp lại.

## 3. Quy trình reload an toàn

Một lần reload nên được xem như một giao dịch cấu hình nhỏ: tạo candidate, kiểm tra, chuẩn bị tài nguyên cần thiết, công bố phiên bản mới và quan sát kết quả.

### Không sửa trực tiếp cấu hình đang được dùng

Giả sử ứng dụng đang dùng:

~~~yaml
http:
  timeout: 2s
  maxConnections: 100
feature:
  newCheckout: false
~~~

Khi nhận cấu hình mới, không nên sửa từng trường trong object đang được các thread khác đọc. Trong lúc reload, một request có thể nhìn thấy timeout mới nhưng maxConnections cũ. Đây là trạng thái hỗn hợp chưa từng được người quản trị khai báo.

Thay vào đó:

1. Tải toàn bộ tài liệu cấu hình thành candidate riêng.
2. Parse kiểu dữ liệu và giá trị.
3. Validate quan hệ giữa các trường.
4. Chuẩn bị tài nguyên mới nếu cần.
5. Công bố candidate như một snapshot hoàn chỉnh.
6. Đóng tài nguyên cũ sau khi không còn request sử dụng.

### Snapshot bất biến và công bố nguyên tử

Một cách phổ biến trong Java là lưu cấu hình trong object bất biến và dùng AtomicReference để đổi tham chiếu:

~~~java
record AppConfig(
    long version,
    Duration requestTimeout,
    int maxConnections,
    boolean newCheckoutEnabled
) {}

final class ConfigStore {
    private final AtomicReference<AppConfig> current;

    ConfigStore(AppConfig initial) {
        this.current = new AtomicReference<>(initial);
    }

    AppConfig snapshot() {
        return current.get();
    }

    void publish(AppConfig validatedCandidate) {
        current.set(validatedCandidate);
    }
}
~~~

Mỗi request đọc một snapshot:

~~~java
AppConfig config = configStore.snapshot();
handleRequest(request, config);
~~~

Khi publish đổi tham chiếu, request đang giữ snapshot cũ có thể hoàn tất bằng cấu hình cũ; request đọc sau đó nhận snapshot mới. Không có request nào nhìn thấy object bị sửa dở giữa chừng.

AtomicReference chỉ bảo đảm việc đổi tham chiếu an toàn trong process. Nó không tự đồng bộ nhiều instance, không làm tài nguyên bên ngoài đổi nguyên tử và không bảo đảm các thành phần đã giữ cache cấu hình riêng đều nhận snapshot mới.

### Validate trước khi publish

Ví dụ:

~~~java
AppConfig candidate = parser.parse(document);

if (candidate.requestTimeout().isNegative()
        || candidate.requestTimeout().isZero()) {
    throw new IllegalArgumentException("requestTimeout must be positive");
}

if (candidate.maxConnections() < 1
        || candidate.maxConnections() > 10_000) {
    throw new IllegalArgumentException("maxConnections is out of range");
}

configStore.publish(candidate);
~~~

Trong hệ thống thực tế, validation cần kiểm tra cả quan hệ giữa các trường. Ví dụ minConnections không được lớn hơn maxConnections; timeout của client phải phù hợp với timeout của gateway; một feature flag chỉ được bật khi phiên bản backend tương thích.

Không nên publish candidate rồi mới phát hiện sai. Nếu candidate không hợp lệ, giữ nguyên cấu hình đang chạy, ghi lỗi có thể quan sát và báo trạng thái reload thất bại.

### Chuẩn bị tài nguyên trước khi chuyển

Một số cấu hình không chỉ là scalar. Thay đổi database endpoint có thể cần tạo connection pool mới; thay chứng thư TLS cần parse certificate và khởi tạo SSL context mới.

Quy trình tốt:

1. Tạo tài nguyên mới từ candidate.
2. Kiểm tra kết nối/health của tài nguyên mới.
3. Đổi snapshot hoặc tham chiếu để request mới dùng tài nguyên mới.
4. Chờ request cũ kết thúc hoặc hết thời gian grace period.
5. Đóng tài nguyên cũ.

Nếu bước chuẩn bị thất bại, hủy tài nguyên candidate và tiếp tục dùng tài nguyên cũ. Không đóng connection pool đang hoạt động trước khi pool mới sẵn sàng.

## 4. Tính nhất quán giữa các trường cấu hình

### Nhất quán trong một snapshot

Nhiều giá trị cấu hình có quan hệ với nhau. Ví dụ:

- retryCount và retryDelay cùng quyết định tổng thời gian retry.
- minConnections và maxConnections xác định giới hạn pool.
- issuerUrl và audience phải tương thích với token provider.
- Feature flag phía frontend cần tương thích với backend đang triển khai.

Nếu từng trường được cập nhật độc lập, ứng dụng có thể tạm thời thấy tổ hợp không hợp lệ. Một snapshot có version và nội dung hoàn chỉnh giúp các trường được publish cùng nhau ở cấp process.

### Cập nhật nhiều nguồn không tự động atomic

Giả sử timeout được lưu trong ConfigMap, API key nằm trong secret store, còn feature flag nằm trong configuration service. Ba nguồn có thể đổi ở ba thời điểm khác nhau. Đọc lần lượt có thể tạo ra một tổ hợp chưa được phát hành như một phiên bản thống nhất.

Có một số cách xử lý:

- Gom các giá trị liên quan vào một tài liệu phiên bản hóa duy nhất.
- Dùng manifest tham chiếu đến version cụ thể của từng nguồn.
- Publish một generation ID chung, chỉ kích hoạt khi mọi thành phần của generation đã sẵn sàng.
- Dùng một control plane quản lý snapshot và cung cấp API đọc nhất quán.

Nếu không thể có transaction xuyên nhiều nguồn, phải chấp nhận và thiết kế rõ trạng thái chuyển tiếp. Ví dụ hỗ trợ đồng thời secret cũ và mới trong một khoảng thời gian rotation.

### Version và thứ tự cập nhật

Mỗi cấu hình nên có version hoặc revision tăng đơn điệu:

~~~yaml
version: 42
http:
  timeout: 3s
  maxConnections: 150
~~~

Ứng dụng có thể bỏ qua event cũ nếu version nhỏ hơn hoặc bằng version đang dùng. Điều này tránh một event đến trễ làm cấu hình quay ngược về trạng thái cũ.

Nếu nguồn cung cấp version không có thứ tự, có thể dùng revision/ETag hoặc ID bất biến và truy vấn trạng thái mới nhất. Không dùng timestamp của máy client làm thứ tự duy nhất nếu đồng hồ giữa các máy có thể lệch.

### Một request nên dùng một phiên bản xuyên suốt

Nếu mỗi lần truy cập trường cấu hình lại gọi configStore.snapshot(), một request dài có thể đọc timeout từ version 41 rồi đọc feature flag từ version 42 sau khi reload xảy ra. Hãy lấy snapshot một lần ở đầu request hoặc một đơn vị công việc và truyền snapshot đó xuống các thành phần cần dùng.

Điều này tạo ra tính nhất quán theo request trong một process. Với workflow kéo dài qua nhiều service, cần truyền config version hoặc policy version nếu các bước sau phải dùng cùng một quyết định chính sách.

## 5. Thời điểm giá trị mới có hiệu lực

Không có một thời điểm duy nhất áp dụng cho mọi loại cấu hình. Cần phân biệt các mốc:

1. **Published:** nguồn quản lý đã ghi phiên bản mới.
2. **Detected:** process hoặc controller đã biết có thay đổi.
3. **Fetched:** nội dung mới đã được tải.
4. **Validated:** candidate đã vượt qua kiểm tra.
5. **Activated:** process đã chuyển sang dùng snapshot mới.
6. **Propagated:** các instance hoặc thành phần cần thiết đã nhận phiên bản mới.
7. **Observed:** telemetry xác nhận phiên bản mới đang có hiệu lực ở phạm vi mong muốn.

Một hệ thống có thể báo publish thành công ở bước 1 nhưng chưa thể khẳng định mọi instance đã áp dụng ở bước 6.

### Hiệu lực tức thời trong process

Nếu ứng dụng dùng snapshot và đổi tham chiếu nguyên tử, request mới trong process có thể dùng cấu hình mới ngay sau bước activate. Request đã lấy snapshot cũ vẫn có thể hoàn tất với cấu hình cũ.

Vì vậy, câu “cấu hình có hiệu lực ngay” cần được hiểu chính xác: request bắt đầu sau thời điểm publish trong process đó sẽ thấy version mới; công việc đang chạy có thể tiếp tục dùng version cũ.

### Hiệu lực sau restart

Các cấu hình được đọc khi khởi động, ví dụ biến môi trường hoặc tham số khởi tạo thư viện, thường cần restart process. Trong Kubernetes, thay environment variable trong Pod template tạo ra Pod mới qua rollout; container đang chạy không tự thay environment variable.

Một số thư viện cho phép thay đổi cấu hình runtime, một số khác không. Hãy phân loại từng trường và ghi rõ reloadable hay restart-required trong schema/tài liệu cấu hình.

### Hiệu lực theo chu kỳ đồng bộ

Với polling hoặc file projection, thay đổi có thể chỉ có hiệu lực sau chu kỳ đồng bộ tiếp theo. Một controller cũng có thể reconcile theo hàng đợi và backoff. Do đó, cần xác định mục tiêu propagation latency, ví dụ 95% instance áp dụng trong 30 giây, thay vì hứa mọi instance đổi cùng một thời điểm.

## 6. Reload trong môi trường Kubernetes

Kubernetes minh họa rõ sự khác nhau giữa cập nhật nguồn cấu hình và cập nhật process.

### ConfigMap và Secret dạng volume

Khi ConfigMap hoặc Secret được mount như volume thông thường, kubelet cập nhật nội dung projected volume theo cơ chế đồng bộ của node. Thay đổi không nhất thiết xuất hiện ngay lập tức trong container. Ứng dụng phải tự đọc lại file hoặc dùng watcher để nạp nội dung mới.

Nếu ứng dụng chỉ đọc file một lần lúc khởi động, volume có thể đã đổi nhưng process vẫn dùng giá trị cũ. Có file mới không đồng nghĩa cấu hình đã được activate.

### Environment variable

ConfigMap/Secret được đưa vào environment variable của container sẽ được thiết lập khi container khởi động. Thay đổi ConfigMap hoặc Secret không sửa environment variable trong process đang chạy. Muốn áp dụng giá trị mới theo cách này, cần tạo Pod mới, thường bằng rollout.

### subPath

File được mount bằng subPath không nhận cập nhật projected volume theo cách mount thư mục thông thường. Nếu cần reload file, hãy kiểm tra kỹ kiểu mount và cân nhắc mount cả thư mục hoặc dùng cơ chế rollout.

### Rollout khi cấu hình đổi

Một cách triển khai phổ biến là gắn checksum của ConfigMap/Secret vào Pod template annotation. Khi nội dung cấu hình đổi, checksum đổi và Deployment tạo rollout mới.

~~~yaml
spec:
  template:
    metadata:
      annotations:
        config-checksum: "sha256:REPLACE_WITH_GENERATED_HASH"
~~~

Giá trị checksum cần được sinh từ nội dung cấu hình ở pipeline triển khai. Không đặt secret plaintext vào annotation hoặc log chỉ để tính checksum; cần cân nhắc liệu hash có làm lộ thông tin qua khả năng đoán giá trị hay không.

Rollout giúp thay process bằng Pod mới đã đọc cấu hình lúc khởi động. Nó có thời gian chuyển tiếp khi Pod cũ và mới cùng phục vụ traffic; ứng dụng cần tương thích khi hai phiên bản cùng tồn tại.

## 7. Last-known-good và xử lý reload lỗi

### Không thay cấu hình đang chạy bằng candidate lỗi

Nếu parse YAML thất bại, giá trị vượt giới hạn hoặc không thể tạo connection pool mới, không nên thay snapshot hiện tại bằng một object thiếu trường hoặc giá trị mặc định bất ngờ.

Mẫu last-known-good:

1. Giữ snapshot đang hoạt động.
2. Tải candidate mới.
3. Parse và validate toàn bộ.
4. Chuẩn bị tài nguyên cần thiết.
5. Nếu mọi bước thành công, activate candidate.
6. Nếu có lỗi, ghi nhận lỗi và tiếp tục dùng snapshot cũ theo chính sách.

Điều này giúp lỗi cấu hình không làm dịch vụ ngừng ngay lập tức. Tuy nhiên, giữ cấu hình cũ có thể không an toàn trong mọi trường hợp, ví dụ secret đã bị thu hồi hoặc endpoint cũ đã ngừng hoạt động. Chính sách fallback phải phụ thuộc loại cấu hình.

### Fail-open và fail-closed

- **Fail-open:** tiếp tục hoạt động bằng cấu hình cũ hoặc giá trị an toàn mặc định khi nguồn mới lỗi. Phù hợp với một số tham số ít rủi ro, nhưng có thể giữ chính sách đã lỗi thời.
- **Fail-closed:** từ chối thao tác hoặc ngừng thành phần khi không thể xác nhận cấu hình an toàn. Phù hợp với quyền truy cập, chính sách bảo mật hoặc kiểm soát bắt buộc.

Không dùng một chính sách fallback chung cho mọi trường. Ví dụ, lỗi tải mức log có thể giữ mức cũ; lỗi tải danh sách quyền truy cập mới có thể yêu cầu fail-closed.

### Phân biệt lỗi tải và lỗi áp dụng

Telemetry nên tách:

- Không kết nối được nguồn.
- Tải thành công nhưng parse thất bại.
- Validate thất bại.
- Candidate hợp lệ nhưng không tạo được tài nguyên mới.
- Activate thành công nhưng thành phần downstream chưa áp dụng.

Nếu chỉ có một trạng thái reload_failed, người vận hành khó xác định cần sửa file, quyền truy cập, network hay runtime resource.

## 8. Cấu hình phân tán: nhiều instance, nhiều thời điểm

### Eventual consistency

Trong một dịch vụ chạy nhiều replica, mỗi process có thể nhận cấu hình mới ở thời điểm khác nhau. Trong khoảng chuyển tiếp, instance A có version 42 còn instance B vẫn version 41. Đây là trạng thái eventual consistency nếu hệ thống bảo đảm các instance cuối cùng sẽ hội tụ về version mới khi nguồn và mạng hoạt động bình thường.

Không nên giả định một lần ghi vào configuration service tạo ra hiệu lực đồng thời trên mọi instance. Hãy đặt propagation objective, đo độ trễ và xác định hành vi trong giai đoạn mixed-version.

### Khi nào cần nhất quán mạnh hơn?

Một số cấu hình có thể chấp nhận cập nhật dần, như mức log hoặc giới hạn cache. Nhưng các cấu hình ảnh hưởng đến quyền, giao dịch hoặc định dạng dữ liệu có thể cần phối hợp chặt hơn.

Ví dụ, nếu một phiên bản ứng dụng ghi dữ liệu theo schema mới nhưng một instance khác vẫn đọc theo schema cũ, hệ thống có thể lỗi. Cách triển khai an toàn thường dùng chiến lược tương thích nhiều phiên bản:

1. Triển khai reader hiểu cả định dạng cũ và mới.
2. Xác nhận toàn bộ instance đã hỗ trợ định dạng mới.
3. Bật writer hoặc feature flag tạo định dạng mới.
4. Sau thời gian chuyển tiếp, loại bỏ hỗ trợ cũ.

Đây là chiến lược expand-and-contract. Nó xử lý tương thích trong giai đoạn nhiều phiên bản cùng tồn tại.

### Version acknowledgment

Mỗi instance có thể báo version đang hoạt động về control plane:

~~~json
{
  "instance": "api-7f8c9",
  "desiredVersion": 42,
  "loadedVersion": 42,
  "effectiveVersion": 42,
  "reloadState": "ACTIVE"
}
~~~

Control plane có thể xác định:

- Bao nhiêu instance đã áp dụng version mới.
- Instance nào đang chậm hoặc reload lỗi.
- Có thể tiếp tục rollout bước tiếp theo hay chưa.
- Có cần rollback hoặc cảnh báo không.

Không nên coi loadedVersion là đủ nếu một thành phần đã tạo cache hoặc tài nguyên riêng vẫn dùng giá trị cũ. Nếu cần, hãy có trạng thái activation cho các subsystem quan trọng.

### Canary và staged rollout

Thay đổi cấu hình có thể được phát hành theo nhóm:

1. Một instance hoặc một tỷ lệ nhỏ nhận version mới.
2. Theo dõi error rate, latency, saturation và business metric.
3. Nếu ổn định, tăng tỷ lệ áp dụng.
4. Nếu có dấu hiệu xấu, dừng rollout hoặc quay về version trước.

Staged rollout giúp giới hạn phạm vi ảnh hưởng, nhưng đòi hỏi các phiên bản cấu hình cùng tồn tại tương thích. Với thay đổi bảo mật khẩn cấp, có thể cần chính sách lan truyền nhanh hơn và chấp nhận ít giai đoạn hơn.

## 9. Secret rotation và cấu hình nhạy cảm

Secret có vòng đời riêng vì thay đổi credential có thể làm kết nối hiện tại thất bại.

### Rotation có thời gian chồng lấp

Một quy trình an toàn thường:

1. Tạo credential mới trong hệ thống đích.
2. Phát hành secret version mới.
3. Các client tải và kiểm tra credential mới.
4. Chuyển kết nối mới sang credential mới.
5. Xác nhận không còn client dùng credential cũ.
6. Thu hồi credential cũ.

Nếu thu hồi secret cũ trước khi mọi client nhận secret mới, một số request có thể thất bại. Nếu giữ secret cũ quá lâu, rủi ro bảo mật tăng. Thời gian overlap cần được xác định theo khả năng propagation và thời gian sống của connection/session.

### Không log giá trị secret

Log version, nguồn và trạng thái rotation; không log token, password, private key hoặc toàn bộ nội dung Secret. Khi báo lỗi, tránh in object cấu hình đầy đủ vì nó có thể chứa thông tin nhạy cảm.

### Reload connection pool và TLS context

Khi credential hoặc chứng thư đổi, ứng dụng có thể cần tạo pool/context mới. Không phải kết nối đang mở nào cũng tự dùng credential mới. Cần xác định:

- Kết nối mới dùng secret version nào?
- Kết nối cũ được giữ đến khi nào?
- Có cần drain pool cũ không?
- Nếu tạo pool mới thất bại, dùng pool cũ được bao lâu?
- Khi nào có thể thu hồi credential cũ?

## 10. Feature flag và cấu hình thay đổi nhanh

Feature flag thường được tải động để bật/tắt chức năng mà không cần deploy lại. Tuy nhiên, flag cũng là một dạng chính sách có tác động trực tiếp tới hành vi.

### Snapshot cho một quyết định

Một request có thể kiểm tra nhiều flag. Nếu mỗi lần kiểm tra đọc một version khác nhau, request có thể đi qua luồng xử lý không nhất quán. Hãy lấy flag snapshot một lần cho request hoặc một đơn vị nghiệp vụ.

Ví dụ, một checkout flow cần đồng thời biết newPricing và newPaymentFlow. Nếu hai flag phải cùng bật mới hợp lệ, hãy phát hành chúng như một nhóm hoặc dùng một flag tổng hợp để tránh tổ hợp trung gian không mong muốn.

### Flag cần owner và ngày loại bỏ

Flag tạm thời thường tồn tại lâu hơn dự kiến. Mỗi flag nên có:

- Mục đích và ticket/decision liên quan.
- Owner chịu trách nhiệm.
- Nhóm người dùng hoặc điều kiện rollout.
- Ngày xem xét hoặc loại bỏ.
- Giá trị mặc định an toàn.
- Metric để đánh giá kết quả.

Khi tính năng đã ổn định, nên xóa nhánh cũ và flag không còn cần thiết. Một kho flag không được dọn dẹp sẽ tạo nhiều tổ hợp hành vi và làm tăng chi phí kiểm thử.

## 11. Quan sát và vận hành reload

Một hệ thống reload tốt cần cho người vận hành biết điều gì đang diễn ra mà không lộ dữ liệu nhạy cảm.

### Chỉ số nên theo dõi

- config_desired_version: phiên bản control plane muốn áp dụng.
- config_loaded_version: phiên bản process đã tải và parse.
- config_effective_version: phiên bản đang được thành phần runtime sử dụng.
- config_reload_success_total và config_reload_failure_total.
- config_reload_duration_seconds.
- config_propagation_lag_seconds.
- Số instance chưa hội tụ hoặc đang dùng last-known-good.

### Log và audit

Một log reload có ích nên chứa:

- Instance hoặc service.
- Version cũ và version mới.
- Thời điểm bắt đầu, hoàn tất.
- Kết quả validation và activation.
- Mã lỗi đã được làm sạch thông tin nhạy cảm.

Audit phía control plane nên ghi ai phát hành, thay đổi nhóm trường nào, lý do và phiên bản trước/sau. Không cần ghi secret plaintext hoặc dump toàn bộ cấu hình vào log.

### Cảnh báo

Có thể cảnh báo khi:

- Một instance không cập nhật sau ngưỡng propagation.
- Reload lỗi liên tục.
- Các instance chạy nhiều version ngoài khoảng cho phép.
- Cấu hình bảo mật quan trọng vẫn dùng version cũ.
- Reload tạo lỗi hoặc latency tăng bất thường.

## 12. Kiểm thử tính nhất quán và thời điểm hiệu lực

### Unit test cho parser và validator

Kiểm tra:

- Thiếu trường bắt buộc.
- Kiểu dữ liệu sai hoặc giá trị ngoài miền.
- Quan hệ giữa nhiều trường không hợp lệ.
- Giá trị mặc định và precedence giữa nguồn.
- Secret không xuất hiện trong thông báo lỗi.

### Test atomic publication

Tạo hai snapshot với các giá trị liên quan, sau đó chạy nhiều request đồng thời trong lúc reload. Mỗi request phải quan sát toàn bộ version cũ hoặc toàn bộ version mới; không được thấy một tổ hợp trộn trường nếu đặc tả yêu cầu snapshot nhất quán.

### Test reload failure

Mô phỏng file hỏng, nguồn timeout, permission denied, candidate không hợp lệ và resource mới không khởi tạo được. Xác nhận last-known-good còn hoạt động theo chính sách và trạng thái lỗi được quan sát.

### Test propagation đa instance

Chạy nhiều replica, phát hành một version mới và đo thời gian từng replica xác nhận. Kiểm tra instance reconnect sau khi mất event có tự đồng bộ về version mới nhất không. Kiểm tra event đến sai thứ tự không làm version bị lùi.

### Test restart-required

Với trường chỉ có hiệu lực lúc khởi động, thay đổi nguồn nhưng giữ process cũ phải không tạo cảm giác rằng process đã dùng giá trị mới. Sau rollout/restart, xác nhận process mới báo đúng version và giá trị.

### Test tương thích trong rollout

Kiểm tra hai phiên bản ứng dụng cùng tồn tại trong giai đoạn triển khai. Đặc biệt chú ý schema, message format, feature flag, quyền và secret rotation.

## 13. Checklist thiết kế cấu hình động

| Câu hỏi | Điều cần xác định |
|---|---|
| Trường nào reload được? | Danh sách reloadable và restart-required |
| Ai là nguồn có thẩm quyền? | File, config service, database, ConfigMap hay secret store |
| Phát hiện thay đổi bằng cách nào? | Polling, watch event, subscription hay thao tác quản trị |
| Candidate được validate ra sao? | Kiểu, miền giá trị, quan hệ giữa các trường và tương thích phiên bản |
| Công bố thế nào? | Snapshot bất biến, atomic reference hoặc cơ chế tương đương |
| Request dùng version nào? | Một snapshot cho mỗi request/workflow |
| Reload lỗi thì sao? | Last-known-good, fail-open hay fail-closed theo từng trường |
| Nhiều instance hội tụ ra sao? | Version acknowledgment, propagation SLO và retry |
| Secret đổi thế nào? | Overlap, chuyển pool, xác nhận rồi thu hồi |
| Quan sát bằng gì? | Version, reload state, duration, lag, lỗi và audit |
| Rollback ra sao? | Version trước, tương thích dữ liệu và hành vi khi rollback thất bại |

## 14. Những hiểu lầm thường gặp

**“File cấu hình đã đổi thì ứng dụng đã dùng giá trị mới.”** Không đúng. Process có thể chưa phát hiện, chưa tải, chưa validate hoặc thành phần runtime chưa activate.

**“Watch event bảo đảm không bỏ lỡ thay đổi.”** Không đúng trong mọi môi trường. Event có thể bị mất hoặc gộp; subscriber cần đồng bộ lại version từ nguồn có thẩm quyền.

**“Đổi một field trong object cấu hình là đủ.”** Không an toàn nếu nhiều thread cùng đọc. Hãy tạo candidate đầy đủ và publish snapshot nhất quán.

**“AtomicReference đồng bộ mọi instance.”** Không đúng. Nó chỉ đổi tham chiếu trong một process. Hệ thống phân tán cần versioning, propagation và acknowledgment riêng.

**“ConfigMap đổi thì environment variable trong container cũng đổi.”** Không đúng. Environment variable được thiết lập khi container khởi động; cần restart/rollout để process nhận giá trị mới.

**“Reload lỗi thì cứ dùng default.”** Có thể nguy hiểm. Giá trị mặc định có thể mở quyền quá rộng hoặc làm mất giới hạn an toàn. Chính sách fallback cần được xác định theo từng loại cấu hình.

**“Restart luôn là cách áp dụng cấu hình an toàn nhất.”** Không phải lúc nào cũng vậy. Restart có thể gây downtime, làm mất trạng thái trong bộ nhớ hoặc tạo tải kết nối đồng thời. Cần rollout và readiness phù hợp.

**“Mọi instance phải đổi cấu hình cùng một thời điểm.”** Điều này khó bảo đảm trong hệ thống phân tán. Hãy xác định cửa sổ propagation và thiết kế tương thích trong giai đoạn mixed-version; chỉ dùng giao thức phối hợp chặt khi nghiệp vụ thật sự yêu cầu.

## 15. Tự kiểm tra mức độ hiểu

1. Phân biệt desired configuration, loaded configuration và effective configuration.
2. Khi nào polling phù hợp hơn watch event? Vì sao subscriber vẫn cần đồng bộ lại version sau reconnect?
3. Tại sao nên tạo candidate và validate trước khi publish snapshot?
4. AtomicReference giải quyết vấn đề nào trong một process và không giải quyết vấn đề nào ở nhiều instance?
5. Một request dài nên lấy cấu hình ở thời điểm nào để tránh đọc lẫn nhiều version?
6. Vì sao thay environment variable trong ConfigMap không làm process đang chạy nhận giá trị mới?
7. Last-known-good phù hợp với loại cấu hình nào? Khi nào phải fail-closed?
8. Secret rotation cần khoảng overlap để giải quyết vấn đề gì?
9. Làm sao biết toàn bộ replica đã áp dụng một config version?
10. Những kiểm thử nào chứng minh reload không tạo trạng thái trộn giữa hai snapshot?

Tải lại động chỉ đáng tin cậy khi hệ thống xác định được ai sở hữu cấu hình, phiên bản nào đang được dùng và điều kiện nào cho phép chuyển sang phiên bản mới. Hãy validate candidate trước khi công bố, dùng snapshot nhất quán trong từng đơn vị xử lý, theo dõi propagation giữa các instance và quy định rõ fallback/rollback. Khi một trường không thể đổi an toàn lúc chạy, hãy coi restart hoặc rollout là một phần tường minh của vòng đời cấu hình.
