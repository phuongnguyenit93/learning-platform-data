# Ma trận trình duyệt, hệ điều hành, JDK và cấu hình ứng dụng

Một phần mềm có thể hoạt động đúng trên một máy nhưng phát sinh lỗi trên máy khác do trình duyệt, hệ điều hành, JDK hoặc cấu hình ứng dụng khác nhau. Nếu nhóm chỉ kiểm thử trên một tổ hợp môi trường, kết quả chưa đủ đại diện cho các tổ hợp mà người dùng và hệ thống triển khai thực tế sử dụng. Ngược lại, kiểm thử mọi tổ hợp có thể tạo ra khối lượng công việc quá lớn, nhiều tổ hợp không hợp lệ và thời gian phản hồi chậm.

Ma trận môi trường (environment matrix) giúp nhóm xác định có hệ thống **những tổ hợp cần kiểm tra, lý do lựa chọn và cách ghi nhận kết quả**. Ma trận cần dựa trên phạm vi hỗ trợ của sản phẩm, kiến trúc hệ thống, dữ liệu sử dụng thực tế và rủi ro của thay đổi. Nó cũng là một phần của cấu hình lần chạy: mỗi kết quả phải truy vết được phiên bản trình duyệt, hệ điều hành, JDK và cấu hình ứng dụng đã tạo ra kết quả đó.

## 1. Ma trận môi trường dùng để làm gì?

Ma trận môi trường là danh sách các yếu tố môi trường và những giá trị cụ thể cần xác minh. Với chủ đề này, các yếu tố thường gồm:

- **Trình duyệt:** tên, phiên bản, engine, chế độ headless/headful, thiết bị hoặc viewport khi kiểm thử giao diện web.
- **Hệ điều hành:** họ hệ điều hành, phiên bản, kiến trúc CPU, image hoặc bản phân phối khi có ảnh hưởng.
- **JDK:** phiên bản JDK dùng để biên dịch, phiên bản JVM dùng để chạy và mức bytecode mục tiêu của ứng dụng Java.
- **Cấu hình ứng dụng:** profile, feature flag, endpoint phụ thuộc, chế độ xác thực, locale, timezone, cấu hình cache hoặc các tham số làm thay đổi hành vi.

Ma trận không chỉ là bảng ghi tên các nền tảng. Nó là một quyết định kiểm thử: giá trị nào được hỗ trợ, tổ hợp nào có thể xảy ra, tổ hợp nào có rủi ro cao và mức kiểm thử nào được thực hiện trên từng tổ hợp.

Ví dụ, một ứng dụng web có thể hỗ trợ các trình duyệt phổ biến trên một số hệ điều hành máy tính để bàn. Dịch vụ backend chạy trên JVM lại cần được kiểm tra với các JDK được hỗ trợ. Hai nhóm kiểm thử này có thể dùng chung một lần triển khai, nhưng không nhất thiết phải tạo tích Descartes giữa mọi trình duyệt và mọi JDK. Chỉ đưa các yếu tố vào cùng một tổ hợp khi chúng thực sự tương tác trong kiến trúc hoặc trong mục tiêu kiểm thử.

Ma trận giúp nhóm:

1. Xác định phạm vi tương thích với các nền tảng được cam kết hỗ trợ.
2. Phát hiện lỗi chỉ xuất hiện trên một phiên bản trình duyệt, hệ điều hành, JDK hoặc cấu hình nhất định.
3. Phân bổ thời gian và tài nguyên theo rủi ro thay vì kiểm thử tràn lan.
4. Chuẩn hóa cấu hình cho máy local, môi trường staging và CI/CD.
5. Tái lập kết quả và so sánh giữa các lần chạy.
6. Chỉ ra khoảng trống kiểm thử khi một tổ hợp không thể chạy hoặc chưa có tài nguyên.

## 2. Xác định các chiều của ma trận

Trước khi tạo ma trận, cần xác định yếu tố nào có khả năng làm thay đổi hành vi hoặc kết quả kiểm thử. Không nên thêm một chiều chỉ vì công cụ có thể cấu hình nó. Mỗi chiều làm tăng số tổ hợp và chi phí duy trì, vì vậy cần có lý do kiểm thử rõ ràng.

### 2.1. Trình duyệt

Với ứng dụng web, trình duyệt có thể ảnh hưởng đến cách diễn giải HTML, CSS, JavaScript, bảo mật, cookie, lưu trữ cục bộ, font chữ, media và API của nền tảng. Cần ghi ít nhất tên trình duyệt và phiên bản thực tế được chạy.

Những yếu tố có thể đưa vào ma trận:

- Trình duyệt và phiên bản thuộc phạm vi hỗ trợ của sản phẩm.
- Engine có liên quan, ví dụ Chromium, Gecko hoặc WebKit.
- Chế độ headless hoặc headful nếu pipeline và người dùng có thể gặp khác biệt.
- Nền tảng máy tính hoặc thiết bị di động nếu ứng dụng hỗ trợ cả hai.
- Kích thước viewport, mật độ điểm ảnh hoặc chế độ cảm ứng khi giao diện phụ thuộc các yếu tố này.
- Locale, timezone hoặc quyền trình duyệt nếu test xác minh nội dung, ngày giờ hay quyền truy cập.

Không nhất thiết tạo một tổ hợp cho mọi phiên bản trình duyệt đã từng phát hành. Hãy xác định phiên bản tối thiểu được hỗ trợ, phiên bản phổ biến hiện tại và phiên bản mới cần đánh giá trước khi nâng cấp. Nếu dùng kênh tự động cập nhật, cần ghi phiên bản đã được resolve ở thời điểm chạy thay vì chỉ ghi nhãn `latest`.

### 2.2. Hệ điều hành

Hệ điều hành có thể ảnh hưởng đến thư viện hệ thống, đường dẫn, phân biệt chữ hoa/chữ thường, quyền file, tiến trình, network stack, font, timezone và cách cài đặt trình duyệt. Các chiều thường gặp gồm:

- Họ hệ điều hành: Windows, macOS, Linux hoặc nền tảng di động.
- Phiên bản hệ điều hành được hỗ trợ hoặc được dùng trong triển khai.
- Kiến trúc CPU như x64 hoặc ARM64 khi artifact hoặc dependency có khác biệt.
- Bản phân phối hoặc container image đối với dịch vụ chạy trên Linux.
- Locale và timezone khi xử lý định dạng ngày giờ, sắp xếp hoặc nội dung đa ngôn ngữ.

Hãy ưu tiên các hệ điều hành nằm trong cam kết hỗ trợ hoặc có tỷ trọng sử dụng đáng kể. Với backend chạy trong container, phiên bản image nền và thư viện hệ thống thường có ý nghĩa trực tiếp hơn tên máy host.

### 2.3. JDK và JVM

Đối với ứng dụng Java, cần phân biệt ba thông tin:

| Thông tin | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| JDK biên dịch | Mã nguồn được biên dịch bằng bộ công cụ nào? | JDK được pin trong build pipeline |
| JVM/JDK chạy | Artifact được thực thi trên runtime nào? | JVM ở môi trường kiểm thử hoặc production |
| Mức bytecode mục tiêu | Artifact được tạo để chạy trên phiên bản Java nào? | `--release` hoặc cấu hình target tương ứng |

Một dự án có thể biên dịch bằng JDK mới hơn nhưng tạo bytecode tương thích với runtime cũ hơn. Vì vậy, chỉ ghi “đã test trên Java 17” chưa đủ nếu không biết đó là JDK biên dịch hay JVM chạy. Cần kiểm tra các phiên bản runtime mà sản phẩm cam kết hỗ trợ, đặc biệt khi thay đổi thư viện, compiler plugin, module system, garbage collector hoặc API Java.

Không phải mọi test đều cần chiều JDK. Test giao diện chạy trên browser có thể không phụ thuộc JDK nếu backend đã được triển khai độc lập. Test đơn vị hoặc tích hợp JVM cần chiều runtime. Khi một kịch bản thực sự kiểm tra cả client, dịch vụ và runtime, hãy ghi rõ quan hệ giữa các thành phần thay vì nhân mọi phiên bản JDK với mọi trình duyệt.

### 2.4. Cấu hình ứng dụng

Cấu hình ứng dụng là chiều thường bị bỏ sót vì nhiều giá trị không xuất hiện trong tên môi trường. Một profile hoặc feature flag có thể làm thay đổi đường xử lý, quyền, tích hợp và dữ liệu. Các yếu tố có thể cần kiểm tra gồm:

- Profile như `development`, `staging` hoặc `production-like`.
- Feature flag bật/tắt cho chức năng mới hoặc đường xử lý thay thế.
- Chế độ xác thực và phân quyền.
- Locale, timezone, định dạng tiền tệ hoặc khu vực triển khai.
- Phiên bản schema database và trạng thái migration.
- Cache bật/tắt, mức cache hoặc chiến lược invalidation.
- Chế độ tích hợp thật, sandbox, mock hoặc stub.
- Các tham số có ảnh hưởng đến timeout, retry, concurrency hoặc giới hạn tài nguyên.

Không đưa bí mật như mật khẩu, access token, private key hoặc connection string có thông tin xác thực vào ma trận hay log. Chỉ ghi tên cấu hình, giá trị không nhạy cảm hoặc tham chiếu an toàn đến secret store.

## 3. Xây dựng ma trận cơ sở

Ma trận cơ sở mô tả phạm vi hỗ trợ và các giá trị được chọn để kiểm thử. Trước hết, nhóm cần thu thập đầu vào từ yêu cầu sản phẩm, tài liệu hỗ trợ nền tảng, dữ liệu sử dụng, kiến trúc triển khai, dependency và lịch sử defect.

Quy trình đề xuất:

1. **Xác định mục tiêu kiểm thử.** Làm rõ đang kiểm tra tương thích giao diện, tương thích runtime, tích hợp hay toàn bộ hệ thống.
2. **Liệt kê chiều môi trường.** Chọn browser, OS, JDK và cấu hình có ảnh hưởng đến mục tiêu đó.
3. **Ghi các giá trị được hỗ trợ.** Dùng chính sách hỗ trợ sản phẩm và thông tin triển khai làm căn cứ; ghi rõ phiên bản tối thiểu, khuyến nghị và phiên bản đang được đánh giá.
4. **Xác định ràng buộc.** Ví dụ, một phiên bản trình duyệt chỉ hỗ trợ một số hệ điều hành; một JDK chỉ được dùng với một profile hoặc runtime cụ thể; một feature flag chỉ có mặt từ một phiên bản ứng dụng nhất định.
5. **Chọn mức bao phủ.** Quyết định tổ hợp nào cần kiểm thử đầy đủ, tổ hợp nào dùng pairwise hoặc mẫu đại diện, tổ hợp nào không áp dụng.
6. **Gán loại kiểm thử và mức ưu tiên.** Có thể chạy smoke trên toàn bộ tổ hợp được chọn, regression trên các tổ hợp trọng yếu và kiểm thử chuyên sâu trên tổ hợp rủi ro cao.
7. **Gắn phiên bản và người sở hữu.** Mỗi ma trận cần có phiên bản, ngày rà soát, nguồn dữ liệu và người chịu trách nhiệm cập nhật.

### 3.1. Ví dụ ma trận các chiều

Giả sử sản phẩm có phạm vi hỗ trợ giả định như sau. Các giá trị trong bảng chỉ để minh họa cách ghi, không phải khuyến nghị phiên bản cho một sản phẩm cụ thể.

| Chiều | Giá trị được chọn | Lý do |
|---|---|---|
| Browser | Chromium-based, Firefox, WebKit-based | Bao phủ các engine khác nhau trong phạm vi hỗ trợ |
| OS cho browser | Windows, macOS, Linux | Kiểm tra khác biệt nền tảng máy tính |
| JDK runtime backend | JDK 17, JDK 21 | Hai runtime được sản phẩm giả định hỗ trợ |
| Feature flag | `new_checkout=false`, `new_checkout=true` | Xác minh đường xử lý cũ và mới |
| Profile ứng dụng | `staging`, `production-like` | Kiểm tra cấu hình triển khai có ảnh hưởng |

Nếu nhân tất cả giá trị, ma trận có `3 × 3 × 2 × 2 × 2 = 72` tổ hợp. Tuy nhiên, 72 không nhất thiết là số tổ hợp cần chạy. Browser và OS có thể cần kiểm thử ở lớp giao diện; JDK và profile có thể cần kiểm thử ở lớp backend; feature flag chỉ cần bật trong các luồng liên quan. Phân chia theo lớp kiểm thử giúp tránh tạo các tổ hợp vô nghĩa.

### 3.2. Phân biệt tổ hợp hợp lệ và tổ hợp không áp dụng

Không phải mọi giá trị của các chiều đều có thể kết hợp. Ví dụ, một browser version không còn hỗ trợ một OS cũ; một kiến trúc ARM64 không có image runner phù hợp; hoặc một feature flag không tồn tại ở phiên bản ứng dụng đang chạy. Ma trận cần ghi ràng buộc để không coi những tổ hợp đó là test bị bỏ sót.

Phân loại nên dùng các trạng thái rõ ràng:

- **Required:** tổ hợp bắt buộc phải kiểm tra theo chính sách hỗ trợ hoặc rủi ro.
- **Selected:** tổ hợp được chọn trong chiến dịch hiện tại.
- **Not applicable:** chiều đó không liên quan đến loại test hoặc tổ hợp không hợp lệ theo kiến trúc.
- **Unsupported:** sản phẩm không cam kết hỗ trợ tổ hợp đó; có thể cần một kiểm tra giới hạn nếu yêu cầu sản phẩm quy định.
- **Unavailable:** tổ hợp hợp lệ nhưng hiện chưa có runner, license, thiết bị hoặc môi trường để thực thi.

Không dùng `Not applicable` để che giấu việc thiếu tài nguyên. `Unavailable` phải được báo cáo như khoảng trống thực thi, kèm tác động và kế hoạch xử lý.

## 4. Chọn mức bao phủ mà không tạo tổ hợp tràn lan

Nếu có nhiều chiều và mỗi chiều có nhiều giá trị, số tổ hợp tăng rất nhanh. Với `n` chiều có lần lượt `v_1, v_2, ..., v_n` giá trị, số tổ hợp đầy đủ là:

\[
N = \prod_{i=1}^{n} v_i
\]

Kiểm thử toàn bộ tích Descartes có ích khi số chiều ít, mỗi tổ hợp đều quan trọng hoặc có rủi ro tương tác cao. Với ma trận lớn, nhóm cần chiến lược chọn mẫu có căn cứ.

### 4.1. Bao phủ đầy đủ

Chọn toàn bộ tổ hợp hợp lệ khi:

- Số tổ hợp nhỏ và có đủ tài nguyên.
- Mỗi tổ hợp đại diện cho một cấu hình triển khai được hỗ trợ.
- Lỗi tương tác giữa nhiều chiều có hậu quả nghiêm trọng.
- Thay đổi ảnh hưởng sâu đến lớp nền tảng hoặc runtime.

Ví dụ, khi nâng cấp JDK cho một dịch vụ cốt lõi chỉ có hai runtime được hỗ trợ và vài profile triển khai, chạy toàn bộ tổ hợp backend có thể hợp lý.

### 4.2. Bao phủ pairwise

Pairwise testing chọn một tập tổ hợp sao cho mọi cặp giá trị của hai chiều đều xuất hiện ít nhất một lần, trong phạm vi các ràng buộc hợp lệ. Cách này hữu ích khi nhiều lỗi phát sinh từ tương tác giữa hai yếu tố, chẳng hạn browser và OS, JDK và profile, hoặc feature flag và chế độ xác thực.

Pairwise giảm số lần chạy so với bao phủ đầy đủ, nhưng **không bảo đảm phát hiện mọi lỗi phụ thuộc vào ba chiều trở lên**. Nếu một lỗi có khả năng chỉ xuất hiện khi browser, OS và feature flag cùng ở một giá trị cụ thể, cần bổ sung tổ hợp rủi ro đó hoặc dùng mức bao phủ cao hơn.

### 4.3. Chọn tổ hợp theo rủi ro

Ưu tiên tổ hợp dựa trên:

- Tỷ trọng người dùng hoặc lưu lượng thực tế.
- Cam kết hỗ trợ và mức độ quan trọng của nền tảng.
- Mức độ thay đổi trong bản phát hành hiện tại.
- Lịch sử defect theo browser, OS, JDK hoặc cấu hình.
- Độ phức tạp và mức độ mới của tích hợp.
- Tác động nếu tổ hợp thất bại trong production.

Một tổ hợp ít người dùng vẫn có thể cần ưu tiên cao nếu liên quan đến chức năng quan trọng, dữ liệu nhạy cảm hoặc nền tảng được khách hàng lớn sử dụng.

### 4.4. Kiểm thử biên và tổ hợp đặc biệt

Ngoài tổ hợp đại diện, hãy chọn các trường hợp biên: phiên bản OS thấp nhất được hỗ trợ, runtime JDK thấp nhất, browser mới nhất đang được đánh giá, locale khác biệt, timezone qua ranh giới ngày, feature flag bật/tắt và cấu hình timeout ngắn hoặc dài. Các trường hợp này thường bộc lộ lỗi tương thích mà tổ hợp phổ biến không phát hiện.

## 5. Ví dụ thiết kế ma trận theo lớp kiểm thử

Một ma trận hữu ích có thể tách theo lớp để mỗi tổ hợp có ý nghĩa rõ ràng. Ví dụ dưới đây mô tả một hệ thống gồm frontend web và backend Java.

### 5.1. Ma trận kiểm thử giao diện web

| ID | Browser | OS | Viewport | Cấu hình ứng dụng | Mức kiểm thử |
|---|---|---|---|---|---|
| UI-01 | Chromium-based | Windows | Desktop | `new_checkout=false` | Smoke + regression chính |
| UI-02 | Firefox | Windows | Desktop | `new_checkout=true` | Smoke + luồng checkout |
| UI-03 | WebKit-based | macOS | Desktop | `new_checkout=true` | Smoke + luồng checkout |
| UI-04 | Chromium-based | Linux | Desktop | `new_checkout=true` | Smoke |
| UI-05 | Browser di động thuộc phạm vi hỗ trợ | iOS hoặc Android phù hợp | Mobile | `new_checkout=true` | Responsive + checkout |

Danh sách trên là bộ tổ hợp minh họa được chọn theo mức rủi ro. Khi triển khai thực tế, phải ghi phiên bản browser và OS chính xác, thiết bị hoặc runner được dùng và lý do một tổ hợp được chọn.

### 5.2. Ma trận kiểm thử backend Java

| ID | JDK biên dịch | JVM chạy | OS/runtime image | Profile | Feature flag |
|---|---|---|---|---|---|
| BE-01 | JDK build đã pin | JDK 17 | Linux x64 image đã pin | `staging` | Tắt |
| BE-02 | JDK build đã pin | JDK 17 | Linux x64 image đã pin | `staging` | Bật |
| BE-03 | JDK build đã pin | JDK 21 | Linux x64 image đã pin | `staging` | Tắt |
| BE-04 | JDK build đã pin | JDK 21 | Linux ARM64 image đã pin | `production-like` | Bật |

Ma trận này giúp xác định rõ runtime nào được kiểm tra và cấu hình nào được áp dụng. Nếu dự án biên dịch riêng cho từng JDK, cần thêm chiều hoặc trường ghi JDK biên dịch tương ứng. Nếu artifact được build một lần rồi chạy trên nhiều JVM, hãy ghi rõ digest của cùng artifact để so sánh hành vi runtime.

### 5.3. Không ghép các chiều không liên quan

Frontend test thường kiểm tra tương thích browser/OS bằng cách gọi một backend đã triển khai cố định. Backend test thường kiểm tra JDK/OS/profile mà không cần chạy qua tất cả browser. Chỉ tạo ma trận kết hợp frontend và backend khi mục tiêu là kiểm tra tích hợp xuyên suốt, hoặc khi cấu hình backend thực sự làm thay đổi hành vi hiển thị mà test cần xác minh.

Ví dụ, nếu một lần chạy UI chỉ cần backend staging cố định, lưu build ID và cấu hình backend trong metadata của lần chạy. Không cần nhân từng browser với mọi JDK nếu các runtime backend đó đã được kiểm thử ở một bộ integration test riêng.

## 6. Lưu ma trận thành cấu hình có thể tái lập

Ma trận nên được lưu dưới dạng có thể quản lý phiên bản, review và dùng trực tiếp trong pipeline. Cấu hình cần phân biệt giá trị được chọn với ràng buộc loại trừ, đồng thời giữ lại thông tin phiên bản thực tế khi chạy.

Ví dụ cấu trúc YAML minh họa:

```yaml
matrix:
  id: "web-compatibility"
  revision: 3
  owner: "quality-engineering"
  reviewed_at: "2026-12-11"
  dimensions:
    browser:
      - "chromium-stable"
      - "firefox-supported"
      - "webkit-supported"
    os:
      - "windows-supported"
      - "macos-supported"
      - "linux-supported"
    app_profile:
      - "staging"
      - "production-like"
    feature_flags:
      new_checkout:
        - false
        - true
  strategy:
    coverage: "pairwise-plus-risk"
    required_cases:
      - "UI-01"
      - "UI-03"
  constraints:
    - "Chỉ chọn browser và OS nằm trong ma trận hỗ trợ hiện hành"
    - "Không chạy feature flag nếu phiên bản ứng dụng chưa khai báo flag"
```

Đây là cấu trúc tham khảo, không phải schema chuẩn của một công cụ cụ thể. Các nhãn như `chromium-stable` cần được resolve thành phiên bản cụ thể trước hoặc trong lần chạy và lưu lại vào report. Nếu chỉ lưu nhãn động, nhóm có thể không tái lập được kết quả sau khi browser tự cập nhật.

Một bản ghi thực thi nên chứa ít nhất:

- Matrix ID và revision.
- Test Run ID, thời điểm bắt đầu/kết thúc và kết quả.
- Phiên bản ứng dụng, Build ID, source revision và artifact digest.
- Browser name/version/engine và chế độ chạy.
- OS version, architecture, runner hoặc container image digest.
- JDK build/runtime version và mức bytecode mục tiêu khi có liên quan.
- Profile, feature flag và cấu hình không nhạy cảm đã resolve.
- Test suite, shard/worker, dữ liệu kiểm thử hoặc fixture version.
- Log, screenshot, video, report và liên kết defect tương ứng.

## 7. Tổ chức thực thi ma trận trong CI/CD

CI/CD có thể chạy ma trận theo job, shard hoặc worker. Mỗi job nhận một tổ hợp cụ thể và ghi metadata của tổ hợp vào kết quả. Cách tổ chức cần tránh dùng cấu hình động không được ghi nhận hoặc để các job thay đổi trạng thái của nhau.

### 7.1. Tạo job theo tổ hợp đã chọn

Một pipeline có thể nhận danh sách tổ hợp đã được chọn từ file ma trận hoặc từ bước lập kế hoạch. Mỗi job cần:

1. Cấp runner hoặc container phù hợp với OS/architecture.
2. Cài đặt hoặc chọn đúng browser và JDK theo tổ hợp.
3. Triển khai hoặc kết nối đến artifact ứng dụng đã được định danh.
4. Áp dụng profile và feature flag đã ghi trong ma trận.
5. Chạy đúng nhóm test và thu thập bằng chứng.
6. Xuất metadata đã resolve cùng kết quả của job.

Ví dụ cấu hình pipeline mang tính minh họa:

```yaml
jobs:
  ui_chromium_windows:
    matrix_case: "UI-01"
    runner: "windows-supported"
    browser: "chromium"
    browser_version: "pinned-by-runner-image"
    app_profile: "staging"
    new_checkout: false
    test_command: "run-ui-tests --suite smoke-regression"

  ui_webkit_macos:
    matrix_case: "UI-03"
    runner: "macos-supported"
    browser: "webkit"
    browser_version: "pinned-by-runner-image"
    app_profile: "staging"
    new_checkout: true
    test_command: "run-ui-tests --suite checkout"
```

Các khóa trên chỉ mô tả ý tưởng; cú pháp thực tế phải tuân theo hệ thống CI và cách quản lý runner của dự án. Nếu runner image pin phiên bản browser, cần ghi image digest hoặc phiên bản browser đã cài vào artifact report.

### 7.2. Quản lý tài nguyên và dữ liệu giữa các job

Mỗi job nên dùng namespace dữ liệu riêng hoặc fixture có khả năng cô lập. Tránh để hai job cùng cập nhật một tài khoản, cùng sử dụng một đơn hàng hoặc ghi vào một file report có tên cố định. Nếu một môi trường không hỗ trợ nhiều job đồng thời, khai báo giới hạn concurrency hoặc lock có thời hạn.

Job phải biết khi nào môi trường chưa sẵn sàng. Health check, kiểm tra phiên bản ứng dụng và xác minh feature flag nên chạy trước test chính. Nếu một tổ hợp không thể thực thi do runner hoặc thiết bị thiếu, ghi trạng thái unavailable và lý do; không tự động bỏ tổ hợp khỏi report.

### 7.3. Tách smoke, regression và kiểm thử chuyên sâu

Không nhất thiết chạy toàn bộ regression trên mọi tổ hợp trong mọi commit. Một chiến lược phổ biến là:

- Pull request: smoke và test trọng yếu trên một tập tổ hợp nhanh, đại diện.
- Build tích hợp: regression rộng hơn trên các browser, OS và runtime được ưu tiên.
- Nightly hoặc trước release: chạy ma trận pairwise hoặc đầy đủ theo rủi ro và kiểm thử tương thích chuyên sâu.
- Khi thay đổi một chiều: mở rộng tổ hợp liên quan đến chiều đó và các tương tác có khả năng bị ảnh hưởng.

Mức bao phủ phải phù hợp với chính sách chất lượng của dự án. Nếu một tổ hợp bắt buộc không chạy, quality gate cần thể hiện khoảng trống đó theo quy tắc đã thống nhất.

## 8. Đọc và phân tích kết quả theo từng tổ hợp

Không nên tổng hợp mọi job thành một tỷ lệ pass duy nhất mà bỏ mất chiều môi trường. Một lỗi chỉ xuất hiện trên một browser hoặc JDK có thể bị che khuất khi các tổ hợp khác pass.

Khi có lỗi, phân tích theo thứ tự:

1. Xác nhận tổ hợp thực tế bằng metadata của job; không dựa riêng vào tên job.
2. Xác nhận artifact, cấu hình, runner image và dữ liệu có khớp baseline không.
3. Xác định lỗi có tái hiện trên cùng tổ hợp và cùng test hay không.
4. So sánh với tổ hợp khác chỉ thay đổi một chiều để khoanh vùng yếu tố liên quan.
5. Kiểm tra log, screenshot, browser console, JVM log, system log và cấu hình đã resolve.
6. Phân loại là defect sản phẩm, lỗi môi trường, lỗi cấu hình, lỗi test hoặc blocker trước khi tính kết quả.
7. Tạo defect hoặc liên kết issue với Matrix ID, Test Run ID và tổ hợp cụ thể.

Nếu một test fail trên một tổ hợp nhưng pass trên tổ hợp khác, không nên kết luận ngay rằng browser hoặc JDK là nguyên nhân. Có thể job đã dùng dữ liệu khác, artifact khác, feature flag khác hoặc runner image khác. So sánh metadata trước khi quy kết.

### 8.1. So sánh có kiểm soát

Để cô lập yếu tố gây lỗi, chọn hai lần chạy chỉ khác một chiều nếu có thể. Ví dụ, giữ nguyên artifact, dữ liệu, OS và profile rồi đổi JVM từ phiên bản A sang B. Nếu kết quả thay đổi ổn định, bằng chứng sẽ hỗ trợ giả thuyết liên quan đến runtime. Với ma trận pairwise, một số chiều khác có thể thay đổi đồng thời; khi điều tra defect cụ thể, hãy chạy thêm tổ hợp xác nhận có kiểm soát.

### 8.2. Báo cáo độ bao phủ

Báo cáo nên hiển thị:

- Số tổ hợp bắt buộc, đã chọn, đã chạy, pass, fail, blocked và unavailable.
- Các tổ hợp chưa chạy cùng lý do.
- Độ bao phủ theo từng chiều: browser, OS, JDK và cấu hình.
- Các cặp giá trị đã được pairwise cover nếu dùng chiến lược này.
- Các tổ hợp rủi ro cao được kiểm thử đầy đủ.
- Defect tập trung theo tổ hợp hoặc theo chiều môi trường.
- Matrix revision và thời điểm tạo báo cáo.

Ví dụ, nếu 18 tổ hợp được chọn, 16 đã chạy, 15 pass và 1 fail, báo cáo cần nêu rõ hai tổ hợp còn lại unavailable hoặc blocked. Không mô tả chiến dịch là “100% tương thích” chỉ vì 15 tổ hợp pass.

## 9. Quản lý thay đổi ma trận

Ma trận môi trường không phải tài liệu viết một lần rồi giữ nguyên mãi. Browser, OS, JDK, runner image và cấu hình ứng dụng đều có vòng đời. Khi nền tảng mới được hỗ trợ hoặc nền tảng cũ hết hỗ trợ, ma trận cần được cập nhật có kiểm soát.

Rà soát ma trận khi:

- Sản phẩm thêm hoặc bỏ một nền tảng khỏi chính sách hỗ trợ.
- Browser hoặc OS có bản phát hành mới ảnh hưởng đến người dùng.
- Dự án nâng cấp JDK, compiler, build tool hoặc thư viện nền tảng.
- Thay đổi container base image, kiến trúc CPU hoặc dịch vụ triển khai.
- Thêm feature flag, profile, chế độ xác thực hoặc tích hợp mới.
- Defect cho thấy một tổ hợp trước đây chưa được kiểm tra có rủi ro đáng kể.
- Runner, thiết bị, license hoặc nhà cung cấp môi trường thay đổi.

Mỗi lần sửa nên ghi người thay đổi, lý do, ngày hiệu lực và tổ hợp bị thêm/bỏ. Khi loại bỏ một tổ hợp, cần xác nhận chính sách hỗ trợ đã thay đổi hoặc có quyết định chấp nhận rủi ro; không xóa chỉ vì tổ hợp đó khó chạy.

Nếu nâng phiên bản browser hoặc JDK, chạy thử trên một tập đại diện trước, sau đó mở rộng theo rủi ro. Giữ lại phiên bản cũ trong giai đoạn chuyển tiếp nếu sản phẩm còn cam kết hỗ trợ. Với runner image, cập nhật digest và kiểm tra lại các công cụ được cài đặt để tránh thay đổi ngoài dự kiến.

## 10. Sai sót thường gặp và cách phòng tránh

| Sai sót | Hệ quả | Cách phòng tránh |
|---|---|---|
| Chỉ ghi tên browser, không ghi phiên bản | Không tái lập được lỗi sau khi browser tự cập nhật | Lưu phiên bản thực tế và runner image/digest |
| Nhầm JDK biên dịch với JVM chạy | Bỏ sót lỗi tương thích runtime hoặc bytecode | Ghi riêng build JDK, runtime JDK và target bytecode |
| Nhân mọi chiều thành tích Descartes | Số job tăng lớn, nhiều tổ hợp không có ý nghĩa | Tách theo lớp kiểm thử, dùng pairwise và ưu tiên rủi ro |
| Dùng nhãn `latest` làm cấu hình cố định | Kết quả thay đổi theo thời điểm mà không có dấu vết | Resolve nhãn động và lưu phiên bản đã dùng |
| Không ghi feature flag hoặc profile | Không biết đường xử lý nào đã được kiểm tra | Lưu cấu hình đã resolve trong metadata lần chạy |
| Xem tổ hợp thiếu runner là không áp dụng | Báo cáo che giấu khoảng trống thực thi | Phân biệt `Not applicable` và `Unavailable` |
| Chỉ tổng hợp pass rate toàn suite | Lỗi riêng một tổ hợp bị che khuất | Báo cáo kết quả theo từng chiều và từng tổ hợp |
| Dùng dữ liệu chung giữa các job | Kết quả không ổn định khi chạy song song | Cô lập namespace, fixture và tài nguyên |
| Cập nhật ma trận mà không ghi revision | Không so sánh được hai chiến dịch | Version hóa ma trận và lưu lịch sử thay đổi |

## 11. Checklist trước khi chạy ma trận

- [ ] Đã xác định mục tiêu và lớp kiểm thử cần bao phủ.
- [ ] Đã chọn browser, OS, JDK và cấu hình có ảnh hưởng thực tế.
- [ ] Đã ghi riêng JDK biên dịch, JVM chạy và mức bytecode khi có liên quan.
- [ ] Đã xác định các giá trị được hỗ trợ và ràng buộc giữa các chiều.
- [ ] Đã phân biệt Required, Selected, Not applicable, Unsupported và Unavailable.
- [ ] Đã chọn chiến lược bao phủ đầy đủ, pairwise hoặc theo rủi ro.
- [ ] Đã xác định các tổ hợp biên và tổ hợp rủi ro cao cần kiểm thử riêng.
- [ ] Đã pin hoặc ghi lại phiên bản browser, OS, runner image và dependency.
- [ ] Đã ghi profile, feature flag và cấu hình đã resolve mà không lộ bí mật.
- [ ] Đã cô lập dữ liệu và tài nguyên giữa các job.
- [ ] Đã cấu hình thu thập report, log và bằng chứng theo từng tổ hợp.
- [ ] Đã quy định cách xử lý tổ hợp fail, blocked hoặc unavailable.
- [ ] Đã gắn Matrix ID/revision và Test Run ID vào kết quả.
- [ ] Đã xác định người sở hữu và thời điểm rà soát ma trận tiếp theo.

Ma trận trình duyệt, hệ điều hành, JDK và cấu hình ứng dụng có giá trị khi mỗi tổ hợp phản ánh một môi trường thực sự cần kiểm tra và kết quả có thể tái lập. Việc phân tách theo lớp kiểm thử, chọn mức bao phủ theo rủi ro và lưu metadata đã resolve giúp nhóm kiểm soát chi phí chạy test mà vẫn phát hiện được lỗi tương thích quan trọng trong CI/CD.
