# Thiết lập tiêu chí chất lượng theo trải nghiệm và yêu cầu sản phẩm

## 1. Vì sao cần tiêu chí chất lượng ngay từ đầu?

Một ứng dụng di động có thể chạy đúng chức năng nhưng vẫn khiến người dùng bỏ cuộc: màn hình mở chậm, thao tác khó trên thiết bị nhỏ, mất dữ liệu khi mất mạng, xin quyền truy cập không rõ lý do hoặc tiêu hao pin khi chạy nền. Với sản phẩm Android và iOS, chất lượng phải được xác định từ **việc người dùng cần hoàn thành** và **điều kiện sử dụng thực tế**, rồi mới chuyển thành chỉ số kỹ thuật và cách kiểm thử.

Trong quá trình thiết kế, kiểm thử và phát hành ứng dụng di động, một *tiêu chí chất lượng* hữu ích cần trả lời được năm câu hỏi:

1. **Ai** sử dụng và trong **tình huống** nào (thiết bị, phiên bản hệ điều hành, mạng, quyền truy cập, trạng thái ứng dụng)?
2. **Kết quả mong đợi** của người dùng và mục tiêu sản phẩm là gì?
3. **Điều gì được coi là đạt**, diễn đạt bằng hành vi quan sát được hoặc ngưỡng đo cụ thể?
4. **Đo và xác minh** bằng cách nào, ở môi trường nào, với mẫu dữ liệu nào?
5. **Ai chịu trách nhiệm** khi tiêu chí không đạt và quyết định phát hành sẽ thay đổi ra sao?

Ví dụ, yêu cầu “ứng dụng phải nhanh” rất khó nghiệm thu. Một tiêu chí tốt hơn là: “Trong bộ thiết bị mục tiêu và điều kiện thử nghiệm đã xác định, thời gian từ lúc mở ứng dụng lạnh đến khi màn hình danh sách có thể thao tác có phân vị 95 (p95) không quá 3 giây”. Ngưỡng **3 giây chỉ là ví dụ minh họa**; nhóm phát triển phải hiệu chỉnh từ nghiên cứu người dùng, thiết bị được hỗ trợ và số đo ban đầu.

## 2. Phân biệt nhu cầu, yêu cầu, chỉ số và ngưỡng chấp nhận

| Khái niệm | Câu hỏi cần trả lời | Ví dụ trong ứng dụng di động |
|---|---|---|
| Mục tiêu sản phẩm | Sản phẩm cần tạo ra kết quả gì? | Nhân viên hoàn thành báo cáo tại hiện trường, kể cả lúc mất mạng. |
| Nhu cầu trải nghiệm | Người dùng muốn thực hiện việc gì với ít trở ngại nhất? | Nhập dữ liệu, chụp ảnh, lưu nháp và tiếp tục khi kết nối trở lại. |
| Yêu cầu chức năng | Hệ thống cần làm được gì? | Cho phép lưu bản ghi ngoại tuyến, hiển thị trạng thái đồng bộ. |
| Thuộc tính chất lượng | Hệ thống phải vận hành tốt ở khía cạnh nào? | Tin cậy, dễ dùng, phản hồi nhanh, an toàn dữ liệu, tiết kiệm pin. |
| Chỉ số đo (metric/SLI) | Quan sát chất lượng bằng đại lượng nào? | Tỷ lệ lưu nháp thành công khi ngoại tuyến; p95 thời gian mở màn hình. |
| Mục tiêu chất lượng (SLO) | Mức nào được coi là đạt trong khoảng đo cụ thể? | Ít nhất 97% lượt tạo báo cáo hợp lệ hoàn tất trong 28 ngày. |
| Tiêu chí nghiệm thu/phát hành | Bằng chứng nào cho phép chấp nhận tính năng hoặc bản phát hành? | Kịch bản không mất bản ghi qua lần ứng dụng bị hệ điều hành kết thúc phải vượt qua trên thiết bị thử. |

**SLI** (*Service Level Indicator*) là đại lượng quan sát; **SLO** (*Service Level Objective*) là mục tiêu cho đại lượng đó trong một phạm vi và khoảng thời gian xác định. Chỉ số trải nghiệm, ví dụ tỷ lệ hoàn thành tác vụ, cũng có thể được đặt mục tiêu tương tự. **SLA** là cam kết dịch vụ giữa các bên; không nên dùng thuật ngữ này để gọi mọi mục tiêu nội bộ.

Tiêu chí có thể là **định lượng** (tỷ lệ, thời gian, số lỗi, mức tiêu thụ tài nguyên) hoặc **định tính có quy tắc kiểm chứng** (người dùng hiểu trạng thái đồng bộ, thông báo lỗi hướng dẫn được bước tiếp theo). Một tính năng quan trọng thường cần cả hai.

## 3. Đi từ hành trình người dùng đến tiêu chí có thể kiểm chứng

### Bước 1 — Xác định người dùng, hành trình và bối cảnh

Với mỗi hành trình quan trọng, ghi rõ:

- **Nhân vật và mục tiêu:** người dùng mới hay quen, cần hoàn thành việc gì, mức độ khẩn cấp ra sao.
- **Điểm bắt đầu và kết thúc:** khi nào tính là bắt đầu tác vụ, khi nào kết quả thực sự có giá trị.
- **Bối cảnh di động:** màn hình nhỏ, sử dụng một tay, gián đoạn bởi cuộc gọi, ứng dụng vào nền rồi quay lại, thay đổi hướng màn hình, kết nối yếu hoặc mất mạng.
- **Phụ thuộc nền tảng:** camera, vị trí, thông báo, lưu trữ an toàn, quyền truy cập, giới hạn tác vụ nền trên Android/iOS.
- **Rủi ro người dùng:** lỗi nào gây khó chịu, lỗi nào làm mất dữ liệu, lộ thông tin hoặc khiến giao dịch bị lặp.

Ví dụ xuyên suốt bài: sản phẩm là **ứng dụng ghi nhận công việc hiện trường** cho nhân viên kỹ thuật. Người dùng cần nhập biểu mẫu, đính kèm ảnh, lưu khi mất mạng và đồng bộ khi có kết nối. Đây là tình huống giả định để minh họa phương pháp, không phải bộ yêu cầu bắt buộc cho mọi ứng dụng.

### Bước 2 — Chuyển từng điểm đau thành điều kiện chấp nhận

Mẫu mô tả nên có cấu trúc:

> **Trong** [bối cảnh cụ thể], **khi** [người dùng thực hiện thao tác], **ứng dụng phải** [hành vi có thể quan sát], **đạt** [ngưỡng hoặc điều kiện], **được kiểm tra bằng** [phương pháp và môi trường].

Ví dụ: “Khi nhân viên đang hoàn thành biểu mẫu và thiết bị mất mạng, ứng dụng phải lưu bản ghi cùng ảnh vào bộ nhớ bền vững, hiển thị ‘Chờ đồng bộ’ và giữ dữ liệu sau khi ứng dụng bị đóng rồi mở lại; kiểm tra trên thiết bị Android và iOS thuộc danh sách hỗ trợ”. Yêu cầu này chỉ ra hành vi để kiểm thử, thay vì một câu chung chung như “hỗ trợ offline”.

### Bước 3 — Gắn chỉ số, ngưỡng và điều kiện đo

Một chỉ số phải có **định nghĩa sự kiện, tử số, mẫu số, cửa sổ thời gian, phân nhóm và điều kiện loại trừ**. Nếu thiếu những phần này, hai nhóm có thể báo cáo cùng tên chỉ số nhưng tính ra kết quả khác nhau.

Ví dụ:

```text
Tỷ lệ hoàn thành tác vụ (%) =
  số lượt bắt đầu hợp lệ kết thúc thành công
  / tổng số lượt bắt đầu hợp lệ × 100

Tỷ lệ phiên không crash (%) =
  số phiên hợp lệ không xảy ra crash
  / tổng số phiên hợp lệ × 100
```

Phải thống nhất cách nhận biết một **lượt bắt đầu**, **thành công**, **phiên**, trường hợp người dùng chủ động hủy và việc sự kiện chưa được gửi lên do mất mạng. Theo dõi cả số lượng mẫu; một tỷ lệ đẹp từ vài lượt sử dụng không đủ làm bằng chứng cho quyết định lớn. Với thời gian phản hồi, sử dụng p50 và p95/p99 giúp nhìn thấy nhóm người dùng gặp trải nghiệm chậm mà giá trị trung bình che khuất.

### Bước 4 — Đặt ưu tiên theo tác động và khả năng xảy ra

Không phải mọi tiêu chí đều có trọng số như nhau. Ưu tiên cao cho luồng tạo giá trị chính, an toàn thông tin, mất dữ liệu, giao dịch trùng và khả năng tiếp cận. Với mỗi tiêu chí, nêu mức **bắt buộc để phát hành**, mức **mục tiêu cải thiện**, hoặc mức **theo dõi sau phát hành**. Cần có người sở hữu và cách xử lý khi không đạt.

## 4. Các nhóm tiêu chí chất lượng cho Android và iOS

### 4.1. Hiệu quả hoàn thành tác vụ và tính dễ sử dụng

- **Thành công tác vụ:** tỷ lệ người dùng thực sự hoàn tất một mục tiêu, không chỉ chạm nút “Gửi”.
- **Thời gian và công sức:** thời gian từ khi bắt đầu đến khi hoàn tất, số bước, số lần nhập lại và số lượt phải tìm hỗ trợ.
- **Khả năng hiểu trạng thái:** khi đang tải, chưa lưu, đã lưu cục bộ, chờ đồng bộ, đồng bộ lỗi hoặc hoàn tất, ứng dụng đưa ra phản hồi rõ ràng.
- **Khả năng khôi phục:** thông báo lỗi nêu bước có thể làm tiếp; nội dung đã nhập được giữ lại nếu có thể.
- **Tiếp cận:** các luồng chính hoạt động với TalkBack/VoiceOver, điều hướng hỗ trợ, phóng to cỡ chữ, tương phản phù hợp và vùng chạm đủ lớn theo hướng dẫn nền tảng.

Kiểm tra bằng thử nghiệm tác vụ với người dùng đại diện, đánh giá heuristic, bài thử hỗ trợ tiếp cận và dữ liệu sử dụng thực tế. Số lượt chạm thấp không tự động đồng nghĩa UX tốt; đôi khi một bước xác nhận giúp ngăn hành động nguy hiểm.

### 4.2. Độ ổn định và vòng đời ứng dụng

- Theo dõi tỷ lệ **crash-free sessions/users** với định nghĩa mẫu số nhất quán; phân đoạn theo phiên bản ứng dụng, hệ điều hành và dòng thiết bị.
- Theo dõi **ANR** (*Application Not Responding*) trên Android; trên iOS, theo dõi tình trạng treo/hang và crash bằng công cụ phù hợp, không xem các chỉ số nền tảng này là hoàn toàn tương đương.
- Xác minh dữ liệu và điều hướng khi ứng dụng vào nền, quay lại, bị hệ điều hành kết thúc tiến trình, thiết bị xoay hoặc khởi động lại.
- Đánh giá tình huống quyền bị từ chối/thu hồi, bộ nhớ thấp, hết dung lượng lưu trữ hoặc thiếu dịch vụ cần thiết.

Ứng dụng có thể bị hệ điều hành dừng bất cứ lúc nào. Vì vậy, dữ liệu quan trọng cần được lưu bền vững trước khi thông báo đã lưu; không dựa vào việc một callback đóng ứng dụng chắc chắn được gọi.

### 4.3. Hiệu năng cảm nhận và tài nguyên thiết bị

Đo những điểm người dùng cảm nhận trực tiếp: **khởi động lạnh/ấm**, thời gian mở màn hình quan trọng, độ trễ sau thao tác, độ mượt cuộn/chuyển cảnh, thời gian phản hồi khi tải ảnh và xử lý dữ liệu. Tách rõ thời gian xử lý trên thiết bị với thời gian phụ thuộc mạng hoặc máy chủ. Trên Android có thể dùng Android vitals, công cụ đo khởi động/frame và profiler; trên iOS có thể dùng MetricKit, Instruments và công cụ chẩn đoán hiệu năng phù hợp.

Khung hình ở màn hình 60 Hz có khoảng **16,7 ms** để đạt nhịp hiển thị tương ứng; với 120 Hz, khoảng thời gian còn **8,3 ms**. Đây là mốc vật lý để hiểu hiện tượng giật, không phải một SLO chung áp dụng nguyên xi cho mọi giao diện hay mọi thiết bị. Khi kiểm thử, cần ghi lại tần số quét, chế độ nguồn, trạng thái nóng máy và tải nền.

Pin, bộ nhớ RAM, dung lượng ứng dụng, lưu lượng mạng và tốc độ tăng dữ liệu cục bộ cũng thuộc chất lượng. So sánh với đường cơ sở trong **cùng điều kiện thiết bị, tác vụ và số lần lặp** trước khi kết luận bản mới gây hồi quy. Không suy ra mức tiêu hao pin chỉ từ một lần chạy ngắn.

### 4.4. Mạng không ổn định, lưu trữ ngoại tuyến và đồng bộ

Với những sản phẩm cần offline, tiêu chí phải bao trùm toàn bộ vòng đời dữ liệu:

1. Dữ liệu nào được phép sử dụng khi không có mạng; bản ghi được lưu ở đâu và được mã hóa khi cần.
2. Người dùng nhận biết **đã lưu trên máy** khác với **đã xác nhận trên máy chủ** như thế nào.
3. Thao tác gửi lại có **idempotency** để tránh tạo bản ghi trùng không.
4. Khi mạng trở lại, xử lý retry, backoff, xung đột chỉnh sửa và lỗi đồng bộ ra sao.
5. Sau khi hệ điều hành dừng tiến trình hoặc thiết bị khởi động lại, hàng đợi có còn nguyên và khôi phục đúng không.

Android và iOS đều giới hạn hoạt động nền để bảo vệ tài nguyên. WorkManager trên Android và BackgroundTasks trên iOS hỗ trợ lập lịch trong các điều kiện phù hợp, nhưng **không bảo đảm một tác vụ bất kỳ sẽ chạy ngay đúng thời điểm**. Vì vậy, nếu đặt ngưỡng đồng bộ “trong 60 giây”, phải nói rõ đó là **khi ứng dụng ở tiền cảnh, mạng ổn định và dịch vụ khả dụng**; không áp ngưỡng đó cho trường hợp hệ điều hành đang trì hoãn tác vụ nền.

### 4.5. Bảo mật, quyền riêng tư và quyền hệ điều hành

- Chỉ xin quyền camera/vị trí/thông báo khi tính năng cần; giải thích mục đích và xử lý được trường hợp người dùng từ chối.
- Giữ bí mật và khóa phù hợp trong cơ chế an toàn của nền tảng (Android Keystore, iOS Keychain khi thích hợp); bảo vệ dữ liệu nhạy cảm được lưu ngoại tuyến và khi truyền.
- Phân quyền truy cập phải được kiểm tra ở máy chủ; giao diện ẩn một nút không thay thế kiểm soát quyền.
- Không ghi mật khẩu, access token, ảnh nhạy cảm hoặc thông tin định danh không cần thiết vào log, crash report và sự kiện phân tích.
- Xây dựng kịch bản kiểm thử đăng xuất, hết phiên, thu hồi quyền, truy cập trái phép và xóa dữ liệu theo chính sách sản phẩm.

Có thể dùng OWASP MASVS/MASTG làm tài liệu tham chiếu để tổ chức các hạng mục kiểm tra an toàn ứng dụng. Ngưỡng “0 lỗ hổng nghiêm trọng chưa xử lý trước phát hành” là một **cổng chặn rủi ro**, khác với các chỉ số tỷ lệ được theo dõi liên tục.

### 4.6. Tương thích thiết bị và tính nhất quán nền tảng

Tạo **ma trận hỗ trợ** ghi rõ phiên bản Android/iOS tối thiểu, kích cỡ và mật độ màn hình, cấu hình phần cứng, phương thức nhập liệu, thiết bị có tai thỏ/vùng an toàn, chế độ sáng/tối, ngôn ngữ và mức cỡ chữ. Chọn thiết bị thử theo thị phần thực tế của người dùng mục tiêu và các nhóm rủi ro, thay vì chỉ theo thiết bị của nhóm phát triển.

Với ứng dụng đa nền tảng, vẫn phải kiểm chứng quyền, điều hướng, bàn phím, lưu trữ, tác vụ nền và trải nghiệm riêng trên **cả Android và iOS**. Dùng SDK gốc hay Flutter/React Native là quyết định kiến trúc; tiêu chí thành công của người dùng và cổng chất lượng cần được xác định trước, sau đó mới đo chi phí đạt tiêu chí theo phương án đã chọn.

## 5. Ví dụ: bộ tiêu chí cho ứng dụng ghi nhận công việc hiện trường

Giả định sản phẩm hỗ trợ nhân viên tạo báo cáo có ảnh, dùng được khi ngoại tuyến và đồng bộ khi có mạng. Bảng sau là **đề xuất minh họa cho một sản phẩm giả định**: các ngưỡng phải được thống nhất với bên sản phẩm sau khi có số đo đường cơ sở, thử nghiệm với người dùng và đánh giá rủi ro.

| Mục tiêu người dùng / rủi ro | Tiêu chí đo và mức chấp nhận minh họa | Điều kiện xác minh | Mức ưu tiên |
|---|---|---|---|
| Tạo báo cáo dễ dàng | Tỷ lệ hoàn thành ≥ 97% trong 28 ngày; đo thêm p95 thời gian hoàn thành | Chỉ tính lượt bắt đầu hợp lệ; phân tích hủy chủ động và lỗi; xem số mẫu theo nhóm người dùng | Cao |
| Mở ứng dụng để bắt đầu nhanh | p95 khởi động lạnh đến màn hình chính tương tác được ≤ 3 giây | Thử trên ma trận thiết bị mục tiêu, phân biệt chạy lạnh/ấm, có/không đăng nhập | Cao |
| Dữ liệu vẫn còn khi mất mạng | 100% kịch bản lưu nháp, kết thúc tiến trình và khởi động lại giữ nguyên nội dung đã xác nhận lưu | Kiểm thử tự động và thủ công trên Android/iOS với biểu mẫu, ảnh và bộ nhớ gần đầy | Chặn phát hành |
| Đồng bộ không nhân bản báo cáo | Không có bản ghi trùng trong bộ kịch bản gửi lại, timeout, phản hồi trễ và mở ứng dụng lại | Kiểm tra ID/idempotency và trạng thái phía máy chủ, không chỉ danh sách hiển thị | Chặn phát hành |
| Biết chính xác báo cáo đã gửi hay chưa | 100% luồng chính phân biệt “Đã lưu trên thiết bị”, “Chờ đồng bộ”, “Đã đồng bộ”, “Lỗi đồng bộ” | Kiểm tra bằng tác vụ thực tế, gồm chế độ offline và khi quay lại mạng | Cao |
| Đồng bộ kịp thời khi người dùng đang thao tác | ≥ 95% bản ghi hợp lệ nhận xác nhận máy chủ trong 60 giây sau khi mạng ổn định trở lại và ứng dụng ở tiền cảnh | Đo trên mạng thử xác định; tách lỗi máy chủ, kích thước ảnh và giới hạn upload | Cao |
| Ứng dụng hoạt động ổn định | ≥ 99,8% phiên không crash trong cửa sổ theo dõi 28 ngày | Định nghĩa phiên nhất quán, phân nhóm phiên bản OS/ứng dụng, thiết bị; theo dõi ANR Android riêng | Cao |
| Không bỏ sót người dùng có nhu cầu hỗ trợ | Toàn bộ luồng tạo và xem báo cáo cốt lõi dùng được với TalkBack/VoiceOver và cỡ chữ lớn | Kiểm thử thủ công trên cả hai nền tảng, kèm kiểm tra tự động khi có thể | Cao |
| Bảo vệ dữ liệu và tài khoản | Không có phát hiện truy cập trái phép hay lộ bí mật mức nghiêm trọng/cực nghiêm trọng chưa khắc phục | Kiểm thử phân quyền, lưu trữ, truyền dữ liệu, phiên đăng nhập và quyền thiết bị | Chặn phát hành |

Điều kiện “100%” trong các dòng **kiểm thử bất biến dữ liệu** áp dụng cho toàn bộ **bộ kịch bản kiểm thử đã xác định**, không có nghĩa đã chứng minh hệ thống không bao giờ lỗi trong thế giới thực. Tương tự, tỷ lệ crash-free phải được đánh giá với đủ lượng sử dụng thực; nếu chưa có dữ liệu vận hành thì kết quả thử nghiệm nội bộ không được trình bày như số liệu 28 ngày.

### Viết một tiêu chí nghiệm thu có thể chạy thử

**Tình huống:** Nhân viên điền báo cáo và chụp ảnh khi không có kết nối mạng.

```gherkin
Feature: Lưu báo cáo khi ngoại tuyến

  Scenario: Báo cáo đã lưu cục bộ tồn tại sau khi ứng dụng bị kết thúc
    Given người dùng đã đăng nhập và thiết bị đang ngoại tuyến
    And người dùng đã nhập mã công việc, ghi chú và đính kèm một ảnh
    When người dùng chọn "Lưu trên thiết bị"
    Then ứng dụng hiển thị "Chờ đồng bộ"
    When tiến trình ứng dụng bị kết thúc và người dùng mở lại ứng dụng
    Then báo cáo vẫn chứa đầy đủ mã công việc, ghi chú và ảnh
    And trạng thái báo cáo vẫn là "Chờ đồng bộ"

  Scenario: Gửi lại sau timeout không tạo báo cáo trùng
    Given một báo cáo đã lưu cục bộ đang chờ đồng bộ
    And dịch vụ đã nhận yêu cầu đầu tiên nhưng phản hồi bị mất
    When ứng dụng gửi lại yêu cầu với cùng khóa idempotency
    Then phía máy chủ chỉ tồn tại một báo cáo tương ứng
    And ứng dụng hiển thị "Đã đồng bộ" sau khi nhận xác nhận
```

Bộ kịch bản này kiểm tra cả **trạng thái giao diện**, **dữ liệu trên thiết bị** và **tính nhất quán phía máy chủ**. Cần kiểm tra thêm mất kết nối trong lúc tải ảnh, thiếu dung lượng, xung đột khi chỉnh sửa từ hai thiết bị, đăng xuất và thu hồi quyền. Cách giải quyết xung đột (ghi đè phiên bản cuối, hợp nhất hoặc yêu cầu người dùng chọn) phải do yêu cầu nghiệp vụ quyết định và được ghi thành tiêu chí riêng.

## 6. Thiết kế cách thu thập bằng chứng

### Kiểm thử trước phát hành

Ghép từng tiêu chí với cấp độ thử phù hợp:

| Phương pháp | Giá trị chính | Ví dụ |
|---|---|---|
| Unit test | Bảo đảm quy tắc xử lý dữ liệu có thể lặp lại | Chuẩn hóa trạng thái đồng bộ, khóa idempotency, kiểm tra dữ liệu đầu vào |
| Integration test | Kiểm tra giao tiếp giữa các thành phần | Cơ sở dữ liệu cục bộ ↔ hàng đợi ↔ API; retry và xung đột |
| UI/end-to-end test | Kiểm chứng hành trình mà người dùng thấy | Tạo, lưu, mở lại và gửi báo cáo trên thiết bị |
| Kiểm thử thiết bị thật và điều kiện mạng | Phát hiện vấn đề theo OS và phần cứng | Thu hồi quyền, xoay máy, bộ nhớ thấp, mạng chập chờn |
| Kiểm thử hiệu năng có kiểm soát | Phát hiện hồi quy và xác minh ngưỡng | Khởi động lạnh, mở màn hình, thao tác với ảnh lớn |
| Thử nghiệm với người dùng và tiếp cận | Xác minh khả năng hiểu và hoàn thành việc | Quan sát người dùng khi mất mạng; dùng TalkBack/VoiceOver |
| Đánh giá bảo mật và quyền riêng tư | Tìm lỗ hổng, lộ dữ liệu, vi phạm quyền | Kiểm tra phân quyền API, log, lưu trữ và phiên đăng nhập |

Gắn từng phép đo với **phiên bản build, thiết bị, OS, tình trạng pin, nhiệt độ nếu liên quan, loại mạng, tài khoản thử, kích thước dữ liệu, số lần đo**. Không so sánh trực tiếp p95 giữa hai tập thiết bị hay hai điều kiện mạng khác nhau rồi kết luận cải thiện/thoái hóa.

### Theo dõi sau phát hành

Sự kiện phân tích nên mô tả rõ mục đích và trạng thái, chẳng hạn `report_started`, `draft_saved_locally`, `sync_started`, `sync_succeeded`, `sync_failed` và `report_completed`. Mỗi sự kiện có thời điểm, phiên bản ứng dụng, nhóm thiết bị/OS và mã lỗi **không chứa dữ liệu nhạy cảm**. Chỉ thu thập dữ liệu phù hợp với thông báo quyền riêng tư và cơ sở cho phép thu thập; cần tuân thủ lựa chọn đồng ý của người dùng khi áp dụng.

Khi diễn giải báo cáo, kiểm tra khả năng mất sự kiện do ngoại tuyến, bản ghi gửi trễ, nhân đôi sự kiện và khác biệt giữa phiên bản ứng dụng. Tỷ lệ lỗi cần phân nhóm để nhận ra lỗi chỉ xảy ra trên một đời máy hoặc phiên bản OS. Thiết kế cảnh báo theo mức ảnh hưởng đến luồng quan trọng; kết hợp tín hiệu định lượng với phản hồi hỗ trợ của người dùng.

## 7. Tổ chức tiêu chí thành quy trình phát hành

Một bảng theo dõi ngắn gọn cho mỗi tiêu chí nên có các cột: **ID yêu cầu → hành trình/nhóm người dùng → nguy cơ → chỉ số và định nghĩa → ngưỡng → môi trường đo → phép thử/bảng điều khiển → người phụ trách → kết quả → quyết định**. Mã yêu cầu giúp truy vết khi tính năng thay đổi hoặc lỗi tái xuất hiện.

Quy trình thực hiện:

1. **Chọn hành trình thiết yếu:** thống nhất mục tiêu sản phẩm và nhóm người dùng cần bảo vệ trước tiên.
2. **Định nghĩa tiêu chí:** diễn đạt bằng hành vi quan sát được; với chỉ số, ghi đầy đủ mẫu số, cửa sổ đo và phân nhóm.
3. **Đo đường cơ sở và thương lượng ngưỡng:** sử dụng thử nghiệm, phân tích dữ liệu có sẵn và ràng buộc thiết bị; ghi rõ ngưỡng nào là tạm thời.
4. **Liên kết kiểm thử và đo lường:** mỗi tiêu chí có bằng chứng và người sở hữu; đưa kiểm thử ổn định vào CI khi khả thi.
5. **Đánh giá trước phát hành:** không phát hành khi còn lỗi gây mất dữ liệu, truy cập trái phép hoặc lỗi nghiêm trọng trong luồng cốt lõi; đánh giá các ngưỡng theo phạm vi mẫu thực tế.
6. **Phát hành theo giai đoạn và quan sát:** theo dõi phân nhóm, so với đường cơ sở, đặt điều kiện tạm dừng/rollback và cải thiện tiêu chí khi có dữ liệu mới.

**Ví dụ quyết định phát hành:** bản thử đạt các bài test chức năng nhưng một nhóm thiết bị Android mất bản ghi khi tiến trình bị hệ điều hành kết thúc. Vì đây là lỗi mất dữ liệu thuộc tiêu chí chặn phát hành, nhóm phải sửa và kiểm thử lại trên nhóm thiết bị đó. Trường hợp khác, bản thử có p95 khởi động tăng nhẹ nhưng dữ liệu còn ít và tập thiết bị thay đổi; nhóm cần đo lại cùng điều kiện trước khi kết luận ngưỡng hiệu năng bị vi phạm.

## 8. Những sai lầm thường gặp

- **Dùng tính từ thay cho ngưỡng:** “mượt”, “nhanh”, “ổn định” chưa chỉ ra phép đo hoặc tình huống cần đạt.
- **Chỉ nhìn số trung bình:** trung bình thời gian tải có thể thấp trong khi nhóm máy yếu gặp trễ rất lớn; cần p95, phân nhóm và cỡ mẫu.
- **Đánh đồng đã bấm Gửi với hoàn thành:** yêu cầu có thể còn nằm trong hàng đợi cục bộ hoặc đã thất bại ở máy chủ.
- **Hứa thời điểm chạy nền tuyệt đối:** Android/iOS giới hạn hoặc trì hoãn lịch chạy; chỉ số phải chỉ rõ trạng thái tiền cảnh/nền và điều kiện hệ thống.
- **Kiểm thử chỉ trên máy phát triển:** bỏ sót khác biệt RAM, màn hình, OS, quyền truy cập, bộ nhớ và chất lượng mạng.
- **Lấy số crash-free làm chất lượng tổng thể:** ứng dụng không crash vẫn có thể mất dữ liệu, chậm, khó dùng hoặc không an toàn.
- **Đặt ngưỡng tùy ý rồi xem là cam kết:** mọi ngưỡng nên có nguồn gốc, người chịu trách nhiệm, phạm vi hiệu lực và lịch xem xét.

## 9. Tự kiểm tra sau bài học

Hãy chọn một tính năng cụ thể, ví dụ đăng nhập, quét mã QR, đặt lịch hoặc điền biểu mẫu ngoại tuyến, rồi tự trả lời:

1. Người dùng đang cố đạt mục tiêu gì; trong bối cảnh di động nào hành trình dễ thất bại nhất?
2. Hai tiêu chí định lượng và hai điều kiện nghiệm thu hành vi nào phản ánh đúng thành công của tính năng?
3. Bạn sẽ định nghĩa tử số, mẫu số, thời gian đo và nhóm thiết bị cho ít nhất một chỉ số ra sao?
4. Những lỗi nào phải chặn phát hành, và bộ kiểm thử nào tạo bằng chứng cho từng lỗi?
5. Nếu cùng một tính năng được xây dựng bằng SDK gốc hoặc giải pháp đa nền tảng, tiêu chí người dùng có thay đổi không; cần kiểm tra khác biệt Android/iOS ở đâu?

Một bộ tiêu chí tốt giúp nhóm sản phẩm, thiết kế, lập trình, kiểm thử và vận hành cùng thống nhất **thế nào là trải nghiệm đạt yêu cầu**, **cần quan sát bằng chứng gì** và **khi nào đủ điều kiện đưa ứng dụng đến tay người dùng**.
