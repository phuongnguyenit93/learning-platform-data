# Đánh giá hiệu năng, kích thước ứng dụng và thời gian khởi động

> **Chương:** Lựa chọn công nghệ  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá khi nào nên chọn giải pháp đa nền tảng.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định các chỉ số đo hiệu năng phù hợp với một ứng dụng di động thay vì chỉ đánh giá qua cảm giác “nhanh/chậm”.
2. Phân biệt **thời gian khởi động**, **thời gian sử dụng được**, **độ mượt khung hình**, **độ trễ thao tác**, **bộ nhớ**, **năng lượng**, **dung lượng tải về** và **dung lượng đã cài đặt**.
3. Thiết lập phép đo công bằng trên Android/iOS bằng bản phát hành, thiết bị thật và các kịch bản có thể tái lập.
4. Phân tích tác động của lựa chọn native, đa nền tảng và web/PWA lên các chỉ số, nhận biết các yếu tố gây sai lệch.
5. Đặt ngưỡng chấp nhận theo nhu cầu sản phẩm, đánh giá các phương án công nghệ bằng số liệu và đề xuất hướng tối ưu.

## 1. Vì sao đánh giá hiệu năng là một bước chọn công nghệ?

Đội phát triển ứng dụng di động phải cân bằng trải nghiệm người dùng, khả năng tích hợp Android/iOS, tiến độ, chi phí bảo trì, kích thước gói và thời gian khởi động. Một framework cho phép dùng chung nhiều mã có thể tiết kiệm công sức nhưng vẫn cần đo trên thiết bị mục tiêu; một ứng dụng native cũng có thể chậm nếu tải quá nhiều dữ liệu hoặc xử lý sai luồng.

Ba câu hỏi thường xuất hiện trong giai đoạn lựa chọn công nghệ:

- **Ứng dụng có phản hồi đủ nhanh?** Mở ứng dụng, nhập liệu, cuộn danh sách, chuyển màn hình, mở camera hoặc xử lý ảnh có đáp ứng kỳ vọng sử dụng không?
- **Ứng dụng có đủ gọn?** Người dùng phải tải bao nhiêu dữ liệu, và ứng dụng chiếm bao nhiêu bộ nhớ lưu trữ sau khi cài đặt, sử dụng?
- **Người dùng có thể bắt đầu thao tác sau bao lâu?** Khác nhau thế nào giữa lần mở đầu tiên, khởi động nguội, quay lại ứng dụng và mở từ thông báo?

**Nguyên tắc:** Hiệu năng là thuộc tính của **sản phẩm chạy trên một thiết bị, phiên bản hệ điều hành, tập dữ liệu và kịch bản cụ thể**. Không thể kết luận “native luôn nhanh hơn đa nền tảng” hay “framework A luôn nhẹ hơn framework B” khi chưa kiểm tra cấu hình và điều kiện đo.

## 2. Chọn đúng chỉ số cần đo

Cần định nghĩa chỉ số trước khi lấy số liệu. Các con số khác tên nhưng cùng được gọi là “tốc độ” rất dễ gây nhầm lẫn.

| Nhóm | Chỉ số nên đo | Đơn vị / cách diễn giải | Câu hỏi được giải đáp |
|---|---|---|---|
| Khởi động | Thời gian từ mở app đến khung hình đầu tiên | ms hoặc s; xác định rõ mốc bắt đầu | Người dùng nhìn thấy giao diện sau bao lâu? |
| Sẵn sàng sử dụng | Thời gian đến khi màn hình chính thực sự thao tác được | ms hoặc s; mốc hoàn thành tác vụ rõ ràng | Khi nào người dùng có thể bắt đầu công việc? |
| Phản hồi | Thời gian từ chạm đến phản hồi có ý nghĩa | ms; kiểm tra các hành động quan trọng | Nút bấm, tìm kiếm, mở màn hình có nhanh không? |
| Hiển thị | Thời gian mỗi khung hình, khung hình chậm/giật | ms; phân bố và tỷ lệ vượt ngân sách | Cuộn danh sách và hoạt ảnh có mượt không? |
| Bộ nhớ | Mức sử dụng bộ nhớ khi mở, khi làm việc, khi chạy lâu | MB; dùng định nghĩa và công cụ nhất quán | Có nguy cơ bị hệ điều hành thu hồi hoặc thiếu bộ nhớ? |
| CPU/GPU và năng lượng | Hoạt động xử lý, mức dùng CPU/GPU và tác động đến pin | %/thời gian; số đo năng lượng tùy công cụ | Ứng dụng có nóng máy, hao pin hay tranh tài nguyên? |
| Dung lượng phân phối | Dung lượng tải xuống dành cho một thiết bị | MB; phụ thuộc kênh và cách đóng gói | Người dùng phải tải bao nhiêu? |
| Dung lượng trên máy | Kích thước ứng dụng đã cài, tệp/asset/cache/dữ liệu tăng thêm | MB; đo theo thời điểm xác định | Thiết bị cần bao nhiêu không gian lưu trữ? |
| Độ ổn định | Tỷ lệ crash, treo/ANR và thất bại tác vụ | Tỷ lệ theo phiên/lượt tác vụ | Trải nghiệm có đáng tin cậy không? |

Không phải dự án nào cũng cần đo tất cả chỉ số ở mức chi tiết như nhau. Ví dụ, ứng dụng nhập phiếu ngoại tuyến nên ưu tiên **thời gian mở form, độ trễ lưu phiếu, độ ổn định khi chuyển nền và khả năng phục hồi**; ứng dụng bản đồ cần quan tâm thêm độ mượt tương tác, GPS, pin và dữ liệu tải về.

### Đừng chỉ nhìn trung bình

Giả sử thời gian mở màn hình trên 20 lần đo phần lớn là 0,8 giây nhưng một số lần kéo dài 4 giây. Giá trị trung bình có thể che đi trải nghiệm khó chịu mà người dùng thỉnh thoảng gặp phải.

Thường dùng:

- **Median / p50:** một nửa kết quả không vượt quá giá trị này, hữu ích cho trải nghiệm điển hình.
- **p95:** khoảng 95% kết quả không vượt quá giá trị này theo cách tính phân vị đã chọn; giúp quan sát trải nghiệm chậm.
- **p99:** phản ánh đuôi rất chậm nhưng cần đủ mẫu để có ý nghĩa.
- **Tỷ lệ khung hình chậm**, **crash**, **lỗi/timeout**: bổ sung cho số đo thời gian.

Khi báo cáo p95, ghi rõ số lần đo, phương pháp tính phân vị và thiết bị. **Không nên coi p95 từ vài lần chạy là kết luận chắc chắn**; càng ít mẫu thì chỉ số ở đuôi càng thiếu ổn định. Có thể đo tối thiểu vài chục lượt cho mỗi điều kiện trong khảo sát ban đầu và tăng cỡ mẫu khi độ biến động cao hoặc khi cần quyết định quan trọng.

## 3. Đánh giá thời gian khởi động ứng dụng

Thời gian khởi động là một trong những chỉ số dễ nhận thấy nhất vì người dùng gặp lại nhiều lần trong ngày. Tuy nhiên, “mở ứng dụng” không chỉ có một trường hợp.

### 3.1. Các kiểu khởi động

| Tình huống | Định nghĩa thực hành | Điểm cần kiểm soát |
|---|---|---|
| **Cold start (khởi động nguội)** | Tiến trình ứng dụng chưa chạy; hệ điều hành phải tạo tiến trình và khởi tạo các thành phần cần thiết | Cách chuẩn bị trạng thái tiến trình; cache dữ liệu không nhất thiết bị xóa |
| **Warm start (khởi động ấm)** | Một phần trạng thái/tiến trình còn có thể được tận dụng nhưng giao diện cần khôi phục hoặc tạo lại, tùy nền tảng | Chính xác thành phần nào còn sống |
| **Hot start / resume (quay lại nhanh)** | Ứng dụng còn trong bộ nhớ và màn hình có thể trở lại nhanh chóng | Nền tảng có thật sự giữ nguyên tiến trình hay không |
| **First launch (lần mở sau cài đặt)** | Có thể bao gồm chuẩn bị dữ liệu lần đầu, di chuyển dữ liệu, onboarding hoặc xin quyền | Đo riêng với các lần cold start thông thường |
| **Mở từ deep link/thông báo** | Ứng dụng cần điều hướng đến một màn hình đích | Đo thời gian đến khi màn hình đích thao tác được |

Trên **Android**, các thuật ngữ cold/warm/hot start thường được dùng trong hướng dẫn đo khởi động Activity. Trên **iOS**, việc khởi chạy tiến trình mới và mở lại ứng dụng đang được hệ thống giữ lại cũng dẫn đến các đường đi thực thi khác nhau. Hãy ghi nhận đúng trạng thái nền tảng trước khi so sánh; không áp cùng một thủ thuật cưỡng ép trạng thái cho cả hai OS rồi mặc định chúng tương đương.

### 3.2. Đánh dấu hai mốc: “đã vẽ” và “đã dùng được”

Một màn hình splash hoặc skeleton được vẽ ngay chưa có nghĩa ứng dụng đã sẵn sàng. Giả sử:

- Sau **0,5 giây**: splash và logo đã hiện.
- Sau **1,2 giây**: giao diện chính được vẽ.
- Sau **2,8 giây**: danh sách đã có dữ liệu cần thiết và nút tìm kiếm hoạt động.

Nếu yêu cầu người dùng là “mở app và tìm đơn hàng”, mốc **2,8 giây** quan trọng hơn thời điểm logo xuất hiện.

Nên theo dõi ít nhất:

1. **Time to initial display:** từ tín hiệu mở ứng dụng đến lần hiển thị đầu tiên được định nghĩa nhất quán.
2. **Time to fully usable:** từ tín hiệu mở đến thời điểm hoàn tất công việc khởi tạo cần thiết để người dùng thao tác chính, có dấu mốc đo (instrumentation) rõ ràng.
3. **Thời gian đến nội dung cần thiết:** riêng cho màn hình có tải dữ liệu hay xác thực.

Trên Android, các công cụ đo khởi động có khái niệm thời điểm hiển thị ban đầu và cơ chế báo thời điểm đã hiển thị đầy đủ; trên iOS có các phép đo launch trong công cụ của Apple. Tên gọi của chỉ số trong hai hệ sinh thái có thể không hoàn toàn đồng nhất: phải ghi **định nghĩa mốc bắt đầu/kết thúc** trước khi đối chiếu.

### 3.3. Những thành phần thường kéo dài đường khởi động

~~~mermaid
flowchart TD
    A["Người dùng mở ứng dụng"] --> B["Hệ điều hành khởi tạo tiến trình"]
    B --> C["Khởi tạo runtime, thư viện, dịch vụ bắt buộc"]
    C --> D["Tạo và hiển thị màn hình đầu tiên"]
    D --> E["Tải/khôi phục dữ liệu thiết yếu"]
    E --> F["Màn hình chính thao tác được"]
    C -.-> G["Công việc không bắt buộc"]
    G --> H["Hoãn hoặc chạy sau khi UI sẵn sàng"]
~~~

Các nguyên nhân thường gặp:

- Khởi tạo quá nhiều SDK phân tích, quảng cáo, cơ sở dữ liệu hoặc dịch vụ ngay khi mở app.
- Đọc tệp lớn, giải nén asset, giải mã dữ liệu hoặc xây dựng đối tượng nặng trên luồng giao diện.
- Tải dữ liệu từ mạng trước khi hiển thị bất kỳ nội dung hữu ích nào, dù có thể dùng cache.
- Tạo cây giao diện phức tạp, nạp ảnh độ phân giải cao hoặc chuẩn bị nhiều màn hình chưa cần.
- Trong dự án đa nền tảng, thêm thời gian khởi tạo engine/runtime, tải bundle hoặc thiết lập phần tích hợp gốc tùy framework.

**Hướng cải thiện:** ưu tiên khởi tạo tối thiểu cho màn hình đầu tiên; hoãn công việc không bắt buộc; tải dữ liệu song song có kiểm soát; tận dụng dữ liệu cục bộ khi phù hợp; tránh chặn luồng chính; đo riêng từng giai đoạn bằng trace. Với tác vụ phải hoàn tất trước khi thao tác, không thể chỉ “đẩy sang nền” nếu điều đó làm sai trạng thái nghiệp vụ.

### 3.4. Cẩn thận với hiệu ứng đo

Thời gian mở app thay đổi theo nhiều yếu tố: phiên bản ứng dụng, bản release hay debug, trạng thái bộ nhớ/cache, OS, thiết bị, chế độ tiết kiệm pin, điều kiện nhiệt, mạng, trạng thái đăng nhập và dữ liệu được lưu.

Chạy một bản debug trên giả lập rồi so với một bản release trên điện thoại khác là phép so sánh **không có cơ sở**. Tương tự, lặp lại hàng chục cold start ngay sau một lần cài đặt có thể bị tác động bởi cache, trạng thái nhiệt và tối ưu sau cài đặt. Cần mô tả những điều kiện đó khi báo cáo.

## 4. Đánh giá độ mượt và độ trễ tương tác

Ứng dụng mở nhanh nhưng cuộn giật hoặc phản hồi nút chậm vẫn tạo trải nghiệm kém.

### 4.1. Ngân sách thời gian cho khung hình

Với mục tiêu hiển thị **60 khung hình/giây**, khoảng thời gian tương ứng cho một khung hình là:

\[
T_{\text{frame}} = \frac{1000}{60} \approx 16{,}67\ \text{ms}
\]

Với **120 khung hình/giây**, khoảng thời gian tương ứng là:

\[
T_{\text{frame}} = \frac{1000}{120} \approx 8{,}33\ \text{ms}
\]

Đây là **ngân sách thời gian minh họa theo tốc độ làm tươi**, không phải quy tắc duy nhất để quyết định mọi khung hình đều bị “jank”: cách hệ điều hành lên lịch, các luồng CPU/GPU và định nghĩa khung hình chậm của công cụ cần được xét cùng nhau. Màn hình có khả năng 120 Hz không có nghĩa mọi ứng dụng luôn chạy ở 120 FPS.

Ví dụ: nếu một ứng dụng được đo trên màn hình và chế độ chạy 60 Hz, việc nhiều khung hình kéo dài 25–35 ms là dấu hiệu cần xem trace để tìm đoạn xử lý gây trễ.

### 4.2. Những thao tác nên đo

- Cuộn nhanh danh sách hàng trăm hoặc hàng nghìn phần tử.
- Chuyển từ danh sách sang chi tiết; đóng/mở màn hình.
- Mở bàn phím ảo, nhập và lọc dữ liệu.
- Hiển thị ảnh, bản đồ, biểu đồ hoặc camera preview.
- Lưu biểu mẫu vào bộ nhớ cục bộ và cập nhật trạng thái giao diện.
- Thao tác trong khi có yêu cầu mạng, đồng bộ hoặc xử lý ảnh đang chạy.

Ngoài FPS trung bình, ghi tỷ lệ khung hình chậm, phân bố thời gian khung hình (p50, p95, p99 nếu đủ dữ liệu), độ trễ từ thao tác đến phản hồi và hiện tượng đóng băng giao diện. Chỉ số **FPS trung bình bằng 60** có thể che khuất những lần giật ngắn.

### 4.3. Tìm nguyên nhân trước khi đổi công nghệ

Một số nguyên nhân không phụ thuộc framework:

- Tải toàn bộ danh sách thay vì render theo vùng đang xem.
- Decode ảnh lớn trên luồng giao diện hoặc dùng kích thước ảnh vượt nhu cầu.
- Tính toán, truy vấn cơ sở dữ liệu hoặc xử lý JSON nặng trên luồng chính.
- Xây dựng lại giao diện quá rộng, tạo object không cần thiết hoặc gây nhiều đợt gom rác.
- Thực hiện quá nhiều thao tác vẽ, hiệu ứng hoặc bố cục lồng nhau.

**Native** thường tích hợp trực tiếp với API nền tảng, nhưng vẫn có thể giật vì sử dụng luồng chính sai cách. **Flutter** có engine đồ họa và cơ chế dựng UI riêng; cần quan sát cả thời gian phía UI và raster/GPU khi công cụ cung cấp. **React Native** có lớp JavaScript và các thành phần gốc; với từng phiên bản/kiến trúc, cần xem công việc của JS, luồng giao diện và điểm giao tiếp giữa chúng. Những khác biệt này là **giả thuyết cần đo**, không phải kết luận sẵn về thứ hạng hiệu năng.

## 5. Đánh giá kích thước ứng dụng: phải nói rõ đang đo “kích thước” nào

Một nhầm lẫn phổ biến là đem kích thước tệp build ở máy phát triển so với con số tải về trên cửa hàng và kết luận công nghệ này lớn hơn công nghệ kia. Những đại lượng đó khác nhau.

### 5.1. Các loại dung lượng

| Đại lượng | Ý nghĩa | Điều có thể làm thay đổi |
|---|---|---|
| **Artifact build** | Tệp sinh ra khi build: APK, AAB, IPA hoặc bộ hồ sơ phát hành tương ứng | Cấu hình đóng gói, ký số, ABI, asset, debug symbols |
| **Dung lượng tải xuống** | Dữ liệu mà thiết bị cụ thể thực sự phải tải khi cài ứng dụng | Nén, chia gói theo thiết bị, kiến trúc, ngôn ngữ, kênh phân phối |
| **Dung lượng đã cài đặt** | Không gian ứng dụng chiếm trên thiết bị sau cài đặt | Giải nén, thư viện, asset, tổ chức lưu trữ của OS |
| **Dung lượng sau một thời gian sử dụng** | Dung lượng ứng dụng cùng cache, ảnh, dữ liệu tải về, CSDL và tệp do ứng dụng tạo ra | Hành vi người dùng, dữ liệu ngoại tuyến, chính sách dọn cache |
| **Dung lượng cập nhật** | Dữ liệu tải về khi nâng cấp từ một phiên bản cụ thể | Cơ chế cập nhật, thành phần đã thay đổi và kênh phân phối |

**Android App Bundle (AAB)** là định dạng phát hành chứa thông tin để kênh phân phối tạo gói phù hợp thiết bị; **không được lấy kích thước AAB làm kích thước tải về của mọi điện thoại**. Android có thể dùng phân phối theo ABI, mật độ màn hình, ngôn ngữ và các thành phần cấu hình. Trên iOS, cơ chế phân phối có thể tối ưu ứng dụng theo thiết bị và asset; kích thước tệp lưu ở máy build không nhất thiết tương đương kích thước người dùng tải.

Để so sánh phương án native/Flutter/React Native:

1. Dùng **bản release** với cùng tập tính năng và asset tương đương.
2. Đo dung lượng tải qua cách phân phối dự kiến hoặc công cụ ước tính tương ứng với **một thiết bị mục tiêu cụ thể**.
3. Cài đặt trên thiết bị và ghi dung lượng ứng dụng ngay sau cài đặt, sau đó thử kịch bản dùng offline để đo mức tăng.
4. Ghi nền tảng và thiết bị. Không so trực tiếp APK Android với IPA iOS như thể là cùng một phép đo.

### 5.2. Cấu phần làm tăng kích thước

- Runtime, engine, thư viện và mã nhị phân của framework.
- Thư viện bên thứ ba và nhiều SDK không thật sự cần.
- Asset ảnh, video, âm thanh, font, model AI hoặc bản đồ ngoại tuyến.
- Tài nguyên dành cho nhiều kiến trúc, ngôn ngữ và độ phân giải.
- Mã debug, symbols hoặc cấu hình đóng gói chưa tối ưu cho release.
- Dữ liệu cache, log và file tạm không được quản lý sau khi ứng dụng hoạt động.

**Lưu ý công bằng:** một ứng dụng mẫu chỉ có nút bấm có thể bộc lộ chi phí nền của framework; nhưng ứng dụng nghiệp vụ có camera, lưu offline, bản đồ và đăng nhập mới phản ánh chi phí thực tế của sản phẩm. Nên đo **cả baseline tối giản và prototype có tính năng đại diện** khi lựa chọn công nghệ.

### 5.3. Các hướng tối ưu dung lượng

- **Chung:** loại bỏ thư viện không dùng, tối ưu định dạng/kích thước asset, chỉ tải dữ liệu theo nhu cầu, giới hạn cache và đo lại sau mỗi lần thay đổi.
- **Android:** cấu hình tối ưu mã/tài nguyên cho release khi phù hợp, xem xét App Bundle và cách phân phối theo thiết bị; dùng công cụ phân tích APK/AAB để tìm thành phần lớn.
- **iOS:** dùng báo cáo kích thước ứng dụng và công cụ của Xcode; tổ chức asset hợp lý, đánh giá cơ chế phân phối/tải tài nguyên theo nhu cầu khi phù hợp.
- **Flutter:** dùng công cụ phân tích kích thước bản release; xem nguồn tăng từ engine, mã, plugin và asset; tối ưu biểu tượng/font, hình ảnh và plugin không cần.
- **React Native:** đánh giá mã/bundle JavaScript, engine JS, thư viện native, asset và cấu hình bản release; không đánh giá bằng gói debug.
- **Web/PWA:** đo trọng lượng tài nguyên cần tải cho lần sử dụng đầu, tài nguyên có thể cache và bộ nhớ offline; không có “APK size” tương đương nếu người dùng chạy ứng dụng trong trình duyệt.

Không được hy sinh tính năng quan trọng chỉ để có tệp nhỏ hơn. Ví dụ, ứng dụng nhân viên y tế hoặc giao hàng cần dùng offline có thể cần bộ dữ liệu cục bộ đáng kể; mục tiêu đúng là **dung lượng được kiểm soát và có thể giải thích**, không phải dung lượng nhỏ nhất bằng mọi giá.

## 6. Bộ nhớ, CPU, nhiệt và pin: hiệu năng lâu dài

Hiệu năng đo trong 30 giây đầu chưa đủ cho ứng dụng phải chạy nhiều giờ.

### Bộ nhớ

Đo bộ nhớ sau khởi động, sau mở những màn hình nặng, sau thực hiện thao tác lặp lại và sau khi quay về màn hình ban đầu. Dấu hiệu đáng chú ý là bộ nhớ tăng liên tục mà không giảm hợp lý, cache không giới hạn hoặc ứng dụng dễ bị hệ điều hành thu hồi.

Các công cụ Android có những đại lượng như PSS, RSS hoặc thông tin theo thành phần; iOS có các chỉ số bộ nhớ theo hệ công cụ riêng. **Không lấy một con số bộ nhớ Android so ngang một chỉ số có định nghĩa khác trên iOS rồi kết luận nền tảng nào tối ưu hơn.** Nên so các phương án *trong cùng nền tảng*, cùng thiết bị và cùng công cụ.

### CPU/GPU, nhiệt và năng lượng

Một tác vụ quét mã, xử lý ảnh hay vẽ biểu đồ có thể chạy nhanh nhưng tiêu thụ CPU/GPU cao và làm nóng thiết bị. Khi nhiệt tăng, thiết bị có thể tự giảm hiệu suất, khiến thử nghiệm dài có kết quả khác thử nghiệm ngắn. Vì vậy cần ghi nhiệt độ/điều kiện nhiệt khi công cụ hỗ trợ, trạng thái nguồn và thời lượng bài test.

Kiểm tra thêm mức dùng GPS, camera, Bluetooth, hoạt động mạng và đồng bộ nền. Tác vụ nền trên Android/iOS có hạn chế và thời điểm chạy do hệ điều hành kiểm soát; không thể coi một lịch chạy lý tưởng trên máy thử nghiệm là bảo đảm thời gian thực tế trên mọi thiết bị.

**Ví dụ:** Ứng dụng kiểm kê liên tục quét camera và nhận diện hình ảnh có thể mất 150 ms/ảnh nhưng hao pin gấp đôi một cách xử lý khác. Khi nhân viên cần làm việc cả ca, thời lượng pin là tiêu chí quan trọng ngang với độ trễ nhận diện.

## 7. Công cụ đo trên từng nền tảng

Tên công cụ, giao diện và loại chỉ số có thể thay đổi theo phiên bản SDK. Khi chọn công cụ cần kiểm tra tài liệu chính thức tương ứng với phiên bản dự án đang dùng.

| Môi trường | Công cụ thường dùng | Dùng để |
|---|---|---|
| Android native hoặc app Android được build từ framework | **Android Studio Profiler, Perfetto/System Trace** | Phân tích CPU, bộ nhớ, luồng thực thi, thời gian khung hình và sự kiện hệ thống |
| Android: đo có thể lặp lại | **Jetpack Macrobenchmark** (ví dụ startup/frame timing) | Tự động hóa hành trình sử dụng và thu thập chỉ số trên thiết bị mục tiêu |
| Android: kích thước | **APK Analyzer, bundletool và thống kê phân phối phù hợp** | Phân tích mã/tài nguyên và gói phân phối cho từng cấu hình thiết bị |
| iOS native hoặc app iOS từ framework | **Xcode Instruments** (Time Profiler, Allocations, Hangs, công cụ đồ họa thích hợp) | Xác định công việc tốn CPU, bộ nhớ, treo giao diện và biểu hiện khung hình |
| iOS: dữ liệu vận hành | **Xcode Organizer, MetricKit khi tích hợp phù hợp** | Tổng hợp số liệu hiệu năng và độ ổn định từ môi trường phù hợp |
| Flutter | **Flutter DevTools**, kết hợp công cụ Android/iOS bên dưới | Theo dõi UI/raster timing, memory, app size theo chế độ hỗ trợ |
| React Native | Công cụ profiling phù hợp của React Native/JS engine cùng **Android Studio, Xcode Instruments** | Xem phần việc JavaScript và phần native; cần kiểm tra hành vi bản release |
| Web/PWA trên di động | **Chrome DevTools, Lighthouse, Web Vitals**, kèm kiểm thử trên Safari và trình duyệt mục tiêu | Đo tải trang, tương tác, tài nguyên mạng và trải nghiệm trình duyệt |

Không cần dùng tất cả công cụ cùng một lúc. Một bài toán đo startup nên dùng công cụ có khả năng đánh dấu đường khởi động; bài toán giật cuộn nên dùng trace thời gian khung hình; bài toán kích thước cần công cụ phân tích gói.

**Cẩn trọng về web/PWA:** các chỉ số như Largest Contentful Paint (LCP), Interaction to Next Paint (INP) hay thời gian tải trang phản ánh trải nghiệm web. Chúng **không đồng nhất về định nghĩa** với cold start hay thời gian fully usable của ứng dụng native. Có thể so mục tiêu người dùng ở cấp “từ lúc chạm biểu tượng đến lúc tìm kiếm được”, nhưng phải dựng hành trình và mốc đo chung.

## 8. Quy trình benchmark công bằng và có thể tái lập

Một so sánh công nghệ đáng tin cậy phải đo **cùng nghiệp vụ**, không chỉ so hai ứng dụng demo có mức tính năng khác nhau.

### Bước 1 — Xác định kịch bản và ngân sách

Trả lời: ai dùng ứng dụng, thiết bị nào, thao tác nào xảy ra nhiều nhất, mạng có ổn định không, dữ liệu offline có bao nhiêu, người dùng quan tâm thời gian mở hay độ mượt? Đặt ngưỡng mục tiêu, chẳng hạn “p95 cold start dưới 2 giây trên nhóm máy mục tiêu” hoặc “dung lượng cài đặt dưới 100 MB”. Các số này là **ngưỡng do sản phẩm tự chọn**, không phải chuẩn bắt buộc cho mọi ứng dụng.

### Bước 2 — Tạo prototype tương đương

Hai phiên bản cần cùng các chức năng then chốt: đăng nhập giả lập hoặc thống nhất, danh sách nhiều phần tử, mở chi tiết, nhập biểu mẫu, lưu cục bộ, tải ảnh, chạy tác vụ nền đại diện nếu sản phẩm cần. Cùng số lượng bản ghi, ảnh, thư viện thiết yếu, cấu hình mạng và cơ chế cache phù hợp.

Nếu một phương án tải 100 ảnh còn phương án khác chỉ tải 10 ảnh, kết quả không đánh giá riêng công nghệ.

### Bước 3 — Chuẩn hóa thiết bị và bản build

Tối thiểu ghi:

- Mẫu máy, CPU/RAM nếu cần, phiên bản Android/iOS, tốc độ làm tươi mục tiêu.
- Phiên bản mã nguồn, SDK/framework, cấu hình build và công cụ đo.
- **Release/production-like build** cho mọi phương án; tắt chế độ debug, hot reload và công cụ giám sát làm sai lệch thông số khi đo chuẩn.
- Trạng thái pin, nguồn cấp, tiết kiệm pin, mạng, điều kiện nhiệt, cache và bộ dữ liệu.
- Phương pháp tạo cold/warm/hot start; người dùng đã đăng nhập hay chưa; quyền đã được cấp hay từ chối.

Đo cùng một công nghệ trên **cùng thiết bị** trước. Nếu sản phẩm hỗ trợ cả Android/iOS, nên lập bảng độc lập cho mỗi OS, sau đó đối chiếu theo ngưỡng của từng nhóm thiết bị.

### Bước 4 — Thu thập lặp lại và ghi trace

Với từng hành trình, chạy nhiều lượt theo lịch thử nghiệm đã thống nhất. Thứ tự phương án đo nên được luân phiên nếu có thể, để giảm tác động của máy nóng dần. Loại bỏ lượt đo chỉ theo **quy tắc loại trừ được định nghĩa trước**, không bỏ tùy ý các lần chậm.

Ví dụ một bản ghi dữ liệu có thể dùng các cột:

~~~text
technology, os, device, build, scenario, run_id,
startup_initial_ms, startup_usable_ms, tap_response_ms,
slow_frame_percent, download_mb, installed_mb,
network_mode, thermal_condition, notes
~~~

Dung lượng gói thường không đổi theo từng lượt khởi động; ghi ở mức **phiên bản build + thiết bị** thay vì coi nó là phép đo lặp lại như thời gian startup.

### Bước 5 — Tổng hợp và trực quan hóa

Báo cáo p50, p95, độ phân tán và số lượng mẫu; với khung hình, báo tỷ lệ chậm và kịch bản; với dung lượng, ghi đúng loại số đo. Giữ dữ liệu thô để truy nguyên. Nếu chênh lệch nhỏ so với độ biến động, chưa đủ cơ sở kết luận phương án nào nhanh hơn.

### Bước 6 — Tối ưu dựa trên nguyên nhân rồi đo lại

Trước khi đổi framework, dùng trace xác định nút thắt thuộc khởi tạo SDK, truy vấn dữ liệu, vẽ UI, asset, network hay xử lý trên luồng chính. Chỉ đo lại với **cùng điều kiện** sau thay đổi. Khi so nhiều phương án, ghi lại chi phí kỹ thuật và độ phức tạp vận hành bên cạnh chỉ số hiệu năng.

~~~mermaid
flowchart TD
    A["Định nghĩa tác vụ và ngưỡng yêu cầu"] --> B["Xây prototype cùng chức năng"]
    B --> C["Chuẩn hóa thiết bị, bản release và dữ liệu"]
    C --> D["Đo lặp lại, ghi chỉ số và trace"]
    D --> E["So với ngưỡng và phân tích chênh lệch"]
    E --> F{"Có nút thắt cần khắc phục?"}
    F -->|"Có"| G["Tối ưu theo trace"]
    G --> D
    F -->|"Không / đã đạt"| H["Đánh giá cùng chi phí và yêu cầu nền tảng"]
~~~

## 9. Hiểu đúng khác biệt giữa native, đa nền tảng và PWA

| Phương án | Điểm cần đo kỹ | Giả thuyết cần kiểm chứng | Bẫy khi kết luận |
|---|---|---|---|
| **Native Android/iOS** | Khởi động ứng dụng, UI native, bộ nhớ, quyền và tác vụ hệ thống | Tích hợp SDK gốc trực tiếp có thể thuận lợi cho tính năng chuyên biệt | Native vẫn có thể chậm hoặc nặng nếu thiết kế và thư viện không phù hợp |
| **Flutter** | Khởi tạo engine, thời gian dựng/raster khung hình, bộ nhớ, asset và plugin gốc | Chia sẻ UI có thể tạo tính nhất quán; engine có chi phí nền cần đo | Không dùng bản debug/hot reload để đại diện bản phát hành |
| **React Native** | Khởi tạo runtime JS, bundle, luồng UI/JS, thành phần native, render danh sách | Chia sẻ logic/giao diện có thể giảm thời gian phát triển | Không đồng nhất hiệu năng giữa các đời kiến trúc, engine và thư viện |
| **Web responsive/PWA** | Tốc độ tải nội dung, tương tác, cache và hoạt động offline trên trình duyệt mục tiêu | Triển khai nhanh, có thể tránh yêu cầu cài đặt truyền thống | Không so LCP với cold start native như cùng định nghĩa; mức hỗ trợ API có thể khác nhau |

Một lựa chọn có thể đứng đầu về startup nhưng thua về dung lượng; lựa chọn khác có thể đạt hiệu năng vừa đủ và tiết kiệm chi phí phát triển lớn. Quyết định phải xét các **ràng buộc không được vi phạm** (quyền, phần cứng, offline, nền tảng hỗ trợ) rồi mới đánh đổi các chỉ số còn lại.

### Chi phí tích hợp và bảo trì cũng là hiệu năng của dự án

Với ứng dụng cần camera, GPS, lưu trữ ngoại tuyến và đồng bộ nền, hãy làm một prototype tích hợp tính năng khó nhất **trên cả Android và iOS**. Nếu framework đa nền tảng phải viết nhiều mã native riêng, phụ thuộc plugin thiếu cập nhật hoặc khó xử lý vòng đời, lợi ích chia sẻ mã có thể thấp hơn dự kiến. Ngược lại, nếu phần lớn tính năng giống nhau và chỉ cần tích hợp API phổ biến, đa nền tảng có thể giúp một đội nhỏ duy trì chất lượng tương đương trên hai hệ điều hành.

Đánh giá cùng lúc **chất lượng trải nghiệm người dùng và chi phí phát triển/phát hành/bảo trì**, thay vì dùng vài mili giây làm tiêu chí duy nhất.

## 10. Ví dụ tính toán: chọn công nghệ cho ứng dụng kiểm kê ngoại tuyến

Giả sử đội phát triển muốn triển khai ứng dụng quét mã, xem danh sách tồn kho và ghi phiếu khi mất mạng. Người dùng sử dụng điện thoại Android tầm trung, nhiều người có bộ nhớ lưu trữ hạn chế. Sau khi tạo hai prototype tương đương và thử nghiệm theo một quy trình, đội thu được **số liệu giả định phục vụ bài học**, như sau:

| Chỉ số trên cùng thiết bị Android, cùng bài test | Phương án A: native | Phương án B: đa nền tảng |
|---|---:|---:|
| p95 khởi động nguội | 1,20 giây | 1,50 giây |
| p95 đến khi màn hình kiểm kê thao tác được | 1,65 giây | 1,85 giây |
| Dung lượng tải xuống cho thiết bị thử | 20 MB | 29 MB |
| Dung lượng ứng dụng ngay sau cài đặt | 68 MB | 89 MB |
| Tỷ lệ khung hình chậm trong bài test cuộn 60 Hz | 2,4% | 3,1% |

**Giả định đo:** các số p95 được tổng hợp từ nhiều lượt thử, cùng thiết bị, build release, dữ liệu và điều kiện thử; tỷ lệ khung hình chậm do cùng công cụ/định nghĩa đo; số MB là phép đo theo cùng kênh phân phối và trạng thái ứng dụng. Dữ liệu được tạo ra để luyện phân tích, **không phải kết quả benchmark thực tế về native so với một framework cụ thể**.

Nhóm đặt ngân sách minh họa:

| Ràng buộc sản phẩm | Ngưỡng phải đạt | A | B |
|---|---:|:---:|:---:|
| p95 cold start | Không quá 2,00 giây | Đạt | Đạt |
| p95 dùng được màn hình kiểm kê | Không quá 2,50 giây | Đạt | Đạt |
| Tải xuống | Không quá 30 MB | Đạt | Đạt |
| Dung lượng sau cài | Không quá 100 MB | Đạt | Đạt |
| Tỷ lệ khung hình chậm | Dưới 4% | Đạt | Đạt |

### Phân tích chênh lệch

Về cold start, B chậm hơn A:

\[
1{,}50 - 1{,}20 = 0{,}30\ \text{giây}
\]

Tương đối so với A:

\[
\frac{1{,}50-1{,}20}{1{,}20}\times 100\% = 25\%
\]

Về kích thước tải xuống, B lớn hơn A:

\[
29 - 20 = 9\ \text{MB},\quad \frac{9}{20}\times 100\% = 45\%
\]

Tuy nhiên, **cả hai đáp ứng toàn bộ ngưỡng đã đặt**. Không thể kết luận A luôn là lựa chọn tốt nhất chỉ vì nhanh và gọn hơn: nếu B rút ngắn đáng kể thời gian phát triển, đơn giản hóa duy trì Android/iOS hoặc giúp đội ngũ thực hiện yêu cầu khác tốt hơn, B vẫn có thể là phương án hợp lý.

Ngược lại, nếu đối tượng sử dụng phải tải ứng dụng qua mạng rất yếu và nhiều máy chỉ còn ít dung lượng trống, độ chênh **9 MB tải xuống** và **21 MB sau cài** có thể đáng giá về mặt sản phẩm. Hãy đưa mức ưu tiên đó vào yêu cầu rồi đánh giá lại.

### Trường hợp đổi quyết định

Nếu doanh nghiệp hạ ngân sách dung lượng tải xuống xuống **25 MB** do chính sách phân phối ở khu vực mạng yếu, B không còn đạt điều kiện; nhóm cần tối ưu B và đo lại hoặc chọn A. Nếu hai phương án vẫn đạt ngưỡng nhưng B giảm một phần lớn chi phí xây dựng và kiểm thử đa nền tảng, có thể chọn B với kế hoạch theo dõi hiệu năng sau phát hành.

**Kết luận từ ví dụ:** đặt điều kiện chấp nhận trước, so với nhu cầu thực tế, rồi mới đánh đổi hiệu năng với chi phí, bảo trì và khả năng tích hợp hệ điều hành.

## 11. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách khắc phục |
|---|---|---|
| Đo bản debug của framework A và bản release của B | Debug có chi phí giám sát và tối ưu khác release | Dùng cấu hình production tương đương |
| So kích thước APK với AAB hoặc IPA | Đây là các artifact có vai trò và cơ chế đóng gói khác nhau | So dung lượng tải/cài trên cùng thiết bị, cùng kênh |
| Chỉ đo splash screen | Logo có thể hiện sớm nhưng nút chính chưa dùng được | Đo cả initial display và fully usable |
| Đo một lần trên một thiết bị | Nhiệt, cache, mạng và trạng thái tiến trình gây biến động | Lặp lại, ghi điều kiện và báo phân bố |
| So cold start với warm/hot start | Khác trạng thái tiến trình và công việc khởi tạo | Phân loại kịch bản riêng |
| Đo app danh sách trống thay cho app có dữ liệu thật | Không đại diện chi phí layout, decode ảnh, CSDL và mạng | Dùng dữ liệu/tác vụ giống sản phẩm |
| Chỉ báo FPS trung bình | Các đoạn giật ngắn bị che | Đo frame time/tỷ lệ khung hình chậm |
| Chỉ đo dung lượng ngay sau cài đặt | Cache và dữ liệu offline có thể tăng nhanh | Đo thêm sau kịch bản sử dụng điển hình |
| So PWA LCP trực tiếp với native cold start | Hai chỉ số định nghĩa khác nhau | Định nghĩa hành trình từ mở app/trang đến thao tác chính |
| Thấy một framework chậm là đổi toàn bộ công nghệ | Nút thắt có thể đến từ ảnh, mạng hoặc truy vấn | Dùng trace, tối ưu trước rồi đo lại |
| Bỏ qua quyền, vòng đời và tác vụ nền | Ứng dụng có thể nhanh khi foreground nhưng lỗi khi bị gián đoạn | Thử mất quyền, chuyển nền, kill process, offline và đồng bộ |
| Tối ưu đến mức vượt ngân sách phát triển | Lợi ích vài chục ms có thể không cải thiện tác vụ quan trọng | Ưu tiên ngưỡng sản phẩm và tác động thực tế |

## 12. Bài tập thực hành và tự đối chiếu

**Tình huống:** Nhóm bạn đang chọn native hoặc đa nền tảng để phát triển ứng dụng đặt lịch bảo trì cho nhân viên sử dụng cả Android và iOS. Ứng dụng cần lưu phiếu ngoại tuyến, chụp ảnh, nhận thông báo và mở lại nhanh trong ca làm việc. Trên nhóm điện thoại Android cấu hình mục tiêu, yêu cầu giả định là:

- p95 cold start không quá **2,0 giây**.
- p95 thời gian đến màn hình lập phiếu thao tác được không quá **2,5 giây**.
- Dung lượng tải xuống không quá **35 MB** và dung lượng sau cài đặt không quá **120 MB**.
- Tỷ lệ khung hình chậm dưới **5%** khi cuộn danh sách phiếu trong điều kiện thử 60 Hz.

Sau thử nghiệm, nhóm nhận **dữ liệu minh họa giả định**:

| Chỉ số | Native | Đa nền tảng |
|---|---:|---:|
| p95 cold start | 1,7 s | 1,9 s |
| p95 màn hình lập phiếu dùng được | 2,3 s | 2,8 s |
| Dung lượng tải xuống | 31 MB | 33 MB |
| Dung lượng sau cài | 101 MB | 112 MB |
| Tỷ lệ khung hình chậm | 3,2% | 4,1% |

**Nhiệm vụ:**

1. Chỉ ra những ngưỡng mỗi phương án đạt hoặc không đạt.
2. Tính chênh lệch thời gian đến màn hình dùng được giữa hai phương án bằng giây và phần trăm so với native.
3. Đề xuất **hai giả thuyết kỹ thuật** cần xác minh bằng trace nếu muốn cải thiện phương án đa nền tảng.
4. Nêu ít nhất **ba tình huống** kiểm thử bổ sung liên quan đến vòng đời, quyền và ngoại tuyến trước khi chọn phương án.
5. Giả sử đội ngũ có kinh nghiệm đa nền tảng hơn nhiều so với native: nên quyết định ngay hay cần thêm hoạt động nào để đánh giá công bằng? Giải thích bằng số liệu và rủi ro.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Native đạt cả năm ngưỡng đã nêu. Phương án đa nền tảng đạt cold start, dung lượng tải, dung lượng sau cài và tỷ lệ khung hình chậm; **chưa đạt** mốc màn hình lập phiếu dùng được vì 2,8 s lớn hơn 2,5 s.
2. Chênh lệch là 2,8 − 2,3 = **0,5 giây**. Tỷ lệ so với native: 0,5 / 2,3 × 100% ≈ **21,7%**.
3. Có thể giả định việc khởi tạo quá nhiều thư viện/SDK hoặc chờ tải dữ liệu trước khi màn hình cho thao tác. Cũng nên kiểm tra việc xử lý JSON/CSDL trên luồng giao diện, quá trình khởi động runtime hay giao diện vẽ lại quá rộng. Trace cần kiểm chứng giả thuyết, không kết luận chỉ từ con số tổng.
4. Ví dụ: khóa màn hình khi đang nhập phiếu; hệ điều hành kết thúc tiến trình rồi mở lại; từ chối quyền camera; mất mạng lúc lưu hoặc đồng bộ; nhận thông báo trong khi app đang chạy nền; nâng cấp app khi còn dữ liệu chưa đồng bộ.
5. Không nên bỏ qua ngưỡng chưa đạt chỉ vì đội ngũ quen công nghệ. Hãy phân tích trace, thử tối ưu phương án đa nền tảng, đo lại cùng điều kiện và đánh giá thời gian phát triển/bảo trì Android+iOS. Nếu đạt ngưỡng, phương án đa nền tảng có thể tốt hơn cho dự án; nếu không, cần thay thiết kế hoặc xem xét native tùy ưu tiên.

</details>

## 13. Danh sách kiểm tra khi công bố kết quả đánh giá

Trước khi trình bày bảng lựa chọn công nghệ, người đánh giá cần xác nhận:

- [ ] Đã xác định rõ người dùng, thao tác quan trọng và **ngưỡng chấp nhận**.
- [ ] Các phương án có chức năng, dữ liệu, asset và điều kiện mạng tương đương.
- [ ] Dùng build release và ghi phiên bản Android/iOS, thiết bị, công cụ, framework.
- [ ] Phân biệt first launch, cold, warm, hot và mở từ thông báo/deep link.
- [ ] Đo cả **thời gian hiển thị** và **thời gian người dùng thao tác được**.
- [ ] Ghi p50/p95 với cỡ mẫu và cách tính; lưu dữ liệu thô.
- [ ] Đo frame time, thao tác thực tế và tình trạng bộ nhớ/nhiệt khi có liên quan.
- [ ] Phân biệt artifact build, dung lượng tải và dung lượng trên máy sau dùng offline.
- [ ] Dùng trace để xác định nút thắt, có đo lại sau tối ưu.
- [ ] Thử tính năng rủi ro cao trên cả Android và iOS, bao gồm quyền, nền và dữ liệu offline.
- [ ] Đưa chi phí phát triển, tích hợp SDK gốc, kiểm thử và phát hành vào quyết định.

**Điểm cần nhớ:** Chọn công nghệ di động bằng **mức độ đáp ứng mục tiêu sử dụng đo được**, chứ không chỉ bằng tên framework, kích thước tệp build hay một lần bấm giờ. Hiệu năng, kích thước và khởi động phải được xem xét cùng khả năng lưu ngoại tuyến, vòng đời ứng dụng, quyền hệ thống, tác vụ nền và chi phí duy trì Android/iOS.
