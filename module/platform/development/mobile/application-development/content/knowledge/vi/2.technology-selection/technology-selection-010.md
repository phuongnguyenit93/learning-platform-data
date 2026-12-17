# Xác định điều kiện cần xem xét lại lựa chọn công nghệ

## 1. Vì sao phải đánh giá lại một lựa chọn đã được chốt?

Trong phát triển ứng dụng di động, nhóm thường chọn giữa **Android/iOS native** (Kotlin, Swift), **giải pháp đa nền tảng** (Flutter, React Native) hoặc kết hợp hai cách. Quyết định còn bao gồm SDK nhà cung cấp, cơ sở dữ liệu cục bộ, thư viện mạng, kiến trúc ứng dụng và công cụ kiểm thử, build, phát hành. Một công nghệ phù hợp khi bắt đầu dự án có thể không còn phù hợp khi sản phẩm mở rộng, số lượng thiết bị tăng hoặc nền tảng thay đổi.

Ví dụ, một ứng dụng ban đầu chỉ hiển thị dữ liệu trực tuyến và cần ra mắt nhanh trên hai hệ điều hành. Một năm sau, sản phẩm phải quét mã qua thiết bị Bluetooth, lưu dữ liệu ngoại tuyến nhiều ngày và đồng bộ an toàn khi có mạng. Các yêu cầu mới có thể làm thay đổi mức độ phù hợp của framework, thư viện và kiến trúc đã chọn.

**Xem xét lại lựa chọn công nghệ** là kiểm tra giả định ban đầu, đo tác động, so sánh phương án và ghi nhận quyết định tiếp theo. **Xem xét lại không mặc nhiên là viết lại ứng dụng**. Kết quả hợp lý có thể là giữ công nghệ, nâng cấp dependency, tối ưu cấu trúc, bổ sung mô-đun native, chuyển một phần hoặc chuyển toàn bộ khi có đủ bằng chứng.

Sau bài này, người học có thể nhận diện điều kiện kích hoạt đánh giá lại, phân biệt triệu chứng với nguyên nhân, đặt ngưỡng dựa trên dữ liệu và đề xuất lộ trình thay đổi an toàn cho Android/iOS. Các ví dụ chú trọng SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và tính phù hợp của giải pháp đa nền tảng.

## 2. Ba nhóm điều kiện kích hoạt

Để tránh thay đổi vì cảm tính, hãy tìm dấu hiệu thuộc một hoặc nhiều nhóm sau:

1. **Ràng buộc mới:** yêu cầu sản phẩm, thiết bị, thị trường hoặc chính sách nền tảng đã khác lúc chọn công nghệ. Ví dụ bắt buộc hỗ trợ SDK máy quét chuyên dụng, luồng thanh toán mới hoặc phiên bản OS mới.
2. **Bằng chứng vận hành không đạt:** phép đo lặp lại cho thấy hiệu năng, độ ổn định, độ tin cậy hoặc tốc độ phát triển không đáp ứng mục tiêu. Ví dụ tỷ lệ crash tăng liên tục hoặc tính năng quan trọng có độ trễ vượt ngưỡng.
3. **Khả năng duy trì suy giảm:** thư viện hết hỗ trợ, bản vá bảo mật chậm, tích hợp native trở nên quá phức tạp, nhóm thiếu kỹ năng cốt lõi hoặc chi phí bảo trì tăng đến mức ảnh hưởng lộ trình sản phẩm.

Một sự cố đơn lẻ thường là **lý do điều tra**, chưa đủ để quyết định thay stack. Ngoại lệ có thể là rủi ro nghiêm trọng về bảo mật, mất dữ liệu hoặc điều kiện bắt buộc không thể đáp ứng; khi đó cần giảm thiểu tác động và mở đánh giá ngay.

## 3. Các dấu hiệu cần xem xét theo đặc thù ứng dụng di động

| Nhóm | Điều kiện có thể kích hoạt đánh giá lại | Bằng chứng cần có | Điều phải kiểm tra trước khi đổi |
|---|---|---|---|
| **Tính năng và phần cứng** | Tính năng cốt lõi phải truy cập SDK native, camera, Bluetooth, NFC, sinh trắc học hoặc thiết bị chuyên dụng mà tích hợp hiện tại chưa hỗ trợ. | API/SDK chính thức, bản thử trên thiết bị thật, danh sách tính năng bắt buộc. | Có thể viết một adapter/native module nhỏ hoặc thay plugin không? |
| **Vòng đời, tác vụ nền** | Công việc cần chạy khi app không hiển thị nhưng xử lý hiện tại không đạt mục tiêu. | Log trạng thái ứng dụng, điều kiện pin/mạng, bản OS, kết quả lập lịch. | Chính Android/iOS có cho phép hành vi đó không? Native không vượt được giới hạn OS. |
| **Quyền truy cập** | Quyền vị trí, thông báo, ảnh, Bluetooth… thay đổi khiến chức năng trọng yếu bị ảnh hưởng. | Kết quả xin/cấp/từ chối quyền theo OS, khai báo manifest/entitlement. | Lỗi có chỉ do cấu hình hoặc luồng xin quyền? |
| **Hiệu năng và UX** | Giật khung hình, khởi động chậm, dùng nhiều pin/RAM hoặc độ trễ cao ở luồng chính. | Profile CPU/GPU, p95/p99, mẫu thiết bị yếu, log mạng và database. | Có truy vấn chậm, render thừa, ảnh quá lớn, logic thiếu tối ưu? |
| **Lưu trữ ngoại tuyến** | Migration làm mất dữ liệu; hàng đợi đồng bộ tạo bản ghi trùng hoặc không thể phục hồi. | Dữ liệu trước/sau cập nhật, log giao dịch, thử ngắt mạng, kiểm tra khôi phục. | Sai sót thuộc thiết kế database/đồng bộ hay thật sự là giới hạn thư viện? |
| **Bảo mật, chính sách** | Dependency có lỗ hổng chưa thể vá, SDK ngừng hỗ trợ, bản phát hành không đáp ứng yêu cầu nền tảng. | Thông báo bảo mật, phạm vi ảnh hưởng, yêu cầu cửa hàng, trạng thái hỗ trợ SDK. | Có thể nâng cấp hoặc thay thành phần bị ảnh hưởng riêng lẻ? |
| **Khả năng bảo trì** | Mỗi lần nâng OS phải sửa nhiều plugin; lỗi Android/iOS chồng chéo và khó tái hiện. | Tần suất lỗi hồi quy, thời gian cập nhật SDK, số fork và lớp bridge tùy chỉnh. | Kiến trúc mô-đun, test và quy trình build hiện có đã tốt chưa? |
| **Nhân lực** | Dự án phụ thuộc một chuyên gia, khó review native code, tuyển dụng hoặc onboarding kéo dài. | Bus factor, thời gian đào tạo, tình trạng review và giải quyết sự cố. | Đào tạo hoặc bổ sung chuyên gia có ít rủi ro hơn thay stack? |
| **Chi phí, chiến lược** | Chi phí duy trì hai codebase vượt lợi ích, hoặc nhu cầu các nền tảng khác biệt mạnh. | Giờ công, phí giấy phép, tiến độ ra mắt theo OS, dự báo 12–24 tháng. | Có thể chia sẻ riêng logic nghiệp vụ hoặc thư viện dữ liệu? |

**Ví dụ cần tránh kết luận sai:** ứng dụng Flutter không đồng bộ đúng 02:00 khi iOS đã đưa tiến trình vào trạng thái đình chỉ. Viết lại màn hình bằng Swift không tự tạo quyền chạy tác vụ nền vào một thời điểm tuyệt đối. Trước tiên phải kiểm tra mô hình lập lịch do OS cho phép, rồi thảo luận lại yêu cầu sản phẩm hoặc thiết kế đồng bộ với server.

## 4. Đặt ngưỡng định lượng và mức ưu tiên

Không có một ngưỡng chung áp dụng cho mọi ứng dụng. Mỗi nhóm cần xác định **chỉ số, mục tiêu, phương pháp đo, khoảng thời gian, người phụ trách và hành động khi vượt ngưỡng**. Ngưỡng dưới đây chỉ để minh họa cách xây dựng quy tắc, không phải tiêu chuẩn của Android/iOS.

| Chỉ số cho một sản phẩm giả định | Mục tiêu nội bộ | Điều kiện mở điều tra | Gợi ý phân tích |
|---|---:|---|---|
| Phiên sử dụng không crash | ≥ 99,7% | Dưới 99,7% qua 2 bản phát hành, hoặc xuất hiện lỗi nặng lặp lại. | Phân theo build, OS, dòng máy và thao tác. |
| Khởi động lạnh ở p95 | ≤ 3 giây | Trên 3 giây trong 3 tuần với tập mẫu đại diện. | Profile SDK khởi tạo, ảnh, dữ liệu, mạng. |
| Tỷ lệ đồng bộ thành công sau khi khôi phục mạng, trong cửa sổ đo quy định | ≥ 99,5% | Dưới 99,5% qua 2 vòng thử độc lập. | Queue offline, retry, xung đột, idempotency và lỗi API. |
| Công sức duy trì tương thích SDK/OS | ≤ 10 ngày công/quý | Trên 20 ngày công/quý trong 2 quý liên tục. | Tách chi phí bắt buộc của OS khỏi chi phí do framework/plugin. |

Các số đo cần đủ đại diện: thiết bị mạnh/yếu, bản OS, loại mạng, bản build release và nhóm người dùng. Một mẫu nhỏ trong phòng QA không thể đại diện toàn bộ người dùng. Telemetry phải tuân thủ nguyên tắc thu thập dữ liệu phù hợp và bảo vệ quyền riêng tư.

Phân biệt **chỉ số kết quả** (crash, mất dữ liệu, chậm, lỗi đồng bộ) với **chỉ số dẫn đường** (số plugin phải fork, thời gian nâng SDK, số luồng phải viết bridge). Chỉ số kết quả cho biết hệ quả với người dùng; chỉ số dẫn đường giúp nhận ra nguy cơ bảo trì trước khi xuất hiện sự cố lớn.

### Phân mức xử lý

- **Khẩn cấp:** lỗ hổng nghiêm trọng đã xác nhận mà không thể vá kịp, nguy cơ mất dữ liệu hoặc vi phạm yêu cầu bắt buộc. Cần giảm thiểu ngay và đánh giá giải pháp thay thế sớm.
- **Cần điều tra trong chu kỳ hiện tại:** yêu cầu cốt lõi không đạt, chất lượng xuống liên tục, chi phí sửa tương thích tăng rõ. Tái hiện, phân tích nguyên nhân và làm PoC có giới hạn.
- **Theo dõi định kỳ:** cộng đồng thư viện suy giảm, chi phí đào tạo tăng hoặc tiến độ hai hệ điều hành chênh lệch. Ghi lại trong danh sách rủi ro, rà soát tại mốc kiến trúc tiếp theo.

## 5. Chẩn đoán trước khi quyết định

Giả sử app React Native hiển thị danh sách 5.000 sản phẩm chậm. Nguyên nhân có thể là truy vấn thiếu chỉ mục, tải ảnh quá lớn, phân trang sai, render lại toàn danh sách hoặc API chậm. Thay framework UI trước khi xác định nguyên nhân có thể tạo thêm chi phí mà không cải thiện được trải nghiệm.

Thực hiện theo thứ tự:

1. **Mô tả triệu chứng đo được:** thao tác nào, dữ liệu đầu vào bao nhiêu, OS nào, thiết bị nào, bản build nào, mạng có ổn định không?
2. **Tái hiện:** thử trên Android/iOS, thiết bị yếu và mạnh, build release và dữ liệu đại diện; ghi nhận điều kiện tái hiện.
3. **Khoanh vùng:** UI, logic nghiệp vụ, API, database, plugin/bridge, SDK native hay giới hạn hệ điều hành.
4. **Thử sửa nhỏ:** tối ưu truy vấn, giảm render, nâng dependency, cấu hình permission, điều chỉnh tác vụ nền hoặc viết adapter native cho phần bị thiếu.
5. **Đo trước/sau:** đánh giá bằng cùng kịch bản và thang đo; chỉ mở phương án chuyển đổi lớn nếu các cách sửa nhỏ không đáp ứng điều kiện bắt buộc hoặc tổng chi phí không hợp lý.

### Sơ đồ quyết định

~~~mermaid
flowchart TD
    A[Phát hiện yêu cầu mới hoặc chỉ số không đạt] --> B[Đo mức ảnh hưởng và thu thập bằng chứng]
    B --> C{Rủi ro khẩn cấp?}
    C -->|Có| D[Giảm thiểu ngay và giới hạn tác động]
    C -->|Không| E[Chẩn đoán nguyên nhân]
    D --> E
    E --> F{Sửa trong công nghệ hiện tại có đáp ứng?}
    F -->|Có| G[Tối ưu hoặc nâng cấp]
    F -->|Chưa rõ hoặc không| H[PoC cho các phương án khả thi]
    H --> I{Thỏa điều kiện bắt buộc?}
    I -->|Không| J[Loại phương án hoặc điều chỉnh yêu cầu]
    I -->|Có| K[So sánh chi phí và rủi ro]
    K --> L[Giữ / bổ sung native / chuyển đổi từng phần / chuyển đổi lớn]
    G --> M[Ghi quyết định và hẹn rà soát]
    L --> M
~~~

Một PoC chỉ hữu ích nếu thực hiện trên **tính năng khó nhất hoặc rủi ro chưa biết**, dùng điều kiện gần thực tế. Một demo chạy mượt trên máy cao cấp chưa chứng minh rằng đổi framework sẽ giải quyết được lỗi trên thiết bị giá rẻ, dưới mạng yếu và sau khi nâng cấp dữ liệu cũ.

## 6. Cách tổ chức một đợt đánh giá lại

### Bước 1 — Ghi lại ràng buộc và giả định

Từ yêu cầu sản phẩm, tách hai loại:

- **Điều kiện bắt buộc (hard constraints):** phương án không thỏa thì bị loại, bất kể các điểm khác cao thế nào. Ví dụ SDK theo hợp đồng phải chạy cả Android và iOS; không được mất giao dịch offline sau cập nhật; đáp ứng chính sách phát hành liên quan.
- **Tiêu chí tối ưu (trade-offs):** tốc độ ra tính năng, lượng mã dùng chung, hiệu năng, chất lượng UI, khả năng tuyển dụng, số giờ bảo trì, thời gian kiểm thử và khả năng mở rộng.

Ghi rõ giả định cũ còn đúng hay đã thay đổi. Đừng chấm điểm cao để hợp thức hóa công nghệ **không đáp ứng điều kiện bắt buộc**.

### Bước 2 — Liệt kê các phương án thực tế

| Phương án | Khi thích hợp | Rủi ro chính |
|---|---|---|
| **Giữ công nghệ, cải tiến** | Đáp ứng chức năng; lỗi do cách sử dụng, cấu hình hoặc kiến trúc. | Phải xử lý nợ kỹ thuật và nâng chất lượng kiểm thử. |
| **Giữ ứng dụng đa nền tảng, gọi native API** | Chỉ một số tính năng cần SDK hoặc hành vi đặc thù từng OS. | Phải bảo trì bridge/native module và cần kỹ năng native. |
| **Chuyển một mô-đun sang native** | Luồng phần cứng/hiệu năng có ranh giới rõ với phần còn lại. | Tích hợp trạng thái, điều hướng và dữ liệu giữa các phần. |
| **Chuyển đổi stack theo giai đoạn** | Nhiều giới hạn cốt lõi đã được chứng minh, công nghệ mới đem lại lợi ích rõ. | Migration dữ liệu, đào tạo, hồi quy, thời gian và chi phí. |
| **Điều chỉnh yêu cầu sản phẩm** | Yêu cầu xung đột giới hạn OS hoặc không khả thi với nguồn lực hiện có. | Cần thống nhất lại kỳ vọng với bên liên quan. |

Đánh giá cả **giải pháp đa nền tảng có tích hợp native**. Lựa chọn không phải lúc nào cũng chỉ là “100% Flutter/React Native” so với “100% native”. Mức độ chia sẻ mã có thể khác nhau giữa UI, xử lý nghiệp vụ và tầng dữ liệu.

### Bước 3 — Làm PoC có tiêu chí đạt/trượt

PoC nên tập trung vào rủi ro thật: máy quét Bluetooth bị ngắt kết nối, xử lý quyền khi người dùng từ chối, dữ liệu offline tồn tại sau migration, luồng camera trên máy yếu hoặc tác vụ khi ứng dụng bị đưa vào nền. Quy định thiết bị, bản OS, số lượt thử, tiêu chí thành công và người xác nhận trước khi chạy.

### Bước 4 — Tính tổng chi phí sở hữu

Không chỉ so thời gian viết màn hình mới. Cần tính phát triển, CI/CD, bảo trì SDK, kiểm thử hai OS, hỗ trợ người dùng, license, đào tạo, tuyển dụng, chi phí di chuyển dữ liệu và cơ hội sản phẩm bị trì hoãn.

Một khung ước lượng:

**Lợi ích ròng trong kỳ đánh giá = lợi ích chất lượng/năng suất/chi phí vận hành − chi phí chuyển đổi − chi phí duy trì mới − dự phòng rủi ro.**

Quy đổi các giá trị về cùng đơn vị và cùng kỳ (ví dụ ngày công hoặc ngân sách trong 12 tháng); ghi khoảng ước lượng khi chưa đủ dữ liệu. Thử độ nhạy: nếu công sức migration tăng thêm 50%, phương án còn đáng chọn không?

### Bước 5 — Ghi ADR và đặt ngày đánh giá lại

ADR (Architecture Decision Record) ngắn cần có: bối cảnh và giả định cũ; yêu cầu, dữ liệu và kết quả PoC; những phương án đã cân nhắc; quyết định và trade-off chấp nhận; người phụ trách; ngưỡng kiểm chứng và mốc rà soát tiếp theo. Nhờ vậy nhóm có thể kiểm tra quyết định bằng bằng chứng thay vì sở thích cá nhân.

## 7. Tình huống minh họa: kiểm kê với máy quét Bluetooth

Một công ty dùng **React Native** cho ứng dụng kiểm kê trên Android/iOS. Ứng dụng hỗ trợ camera, lưu danh sách hàng trong SQLite và đồng bộ sau khi thiết bị có mạng. Công ty bổ sung máy quét Bluetooth chuyên dụng. SDK chính thức của hãng có API native trên hai OS nhưng plugin React Native đang dùng thiếu callback khi mất kết nối.

Nhóm đặt ra các điều kiện **giả định của bài tập**:

- Quét được trên cả Android và iOS sau khi người dùng cấp lại quyền Bluetooth.
- Ít nhất **99% lượt quét hoàn thành trong 2 giây** trên tập thiết bị và phép thử xác định.
- Không mất bản ghi ngoại tuyến sau cập nhật; đồng bộ phải xử lý được thao tác lặp.
- Có người phụ trách cập nhật SDK mỗi khi phiên bản OS thay đổi.

Ba phương án được thử:

- **A:** Giữ React Native, viết native module bổ sung callback còn thiếu.
- **B:** Chuyển riêng màn hình và điều phối máy quét sang mô-đun native.
- **C:** Viết lại toàn bộ ứng dụng bằng native cho từng OS.

Trong PoC giả định gồm 1.000 lượt quét trên tập thiết bị đã chọn, A có 994 lượt đúng hạn, B có 997, C có 998; cả ba đều bảo toàn dữ liệu trong các kịch bản offline thử nghiệm. Đây chỉ là dữ liệu minh họa, không thay thế thử nghiệm độ tin cậy dài hạn hoặc trên tập thiết bị rộng hơn. Vì cả ba vượt 99% trong thử nghiệm này, nhóm tiếp tục đánh giá tiêu chí tối ưu.

| Tiêu chí | Trọng số | A: Native module | B: Quét native | C: Toàn bộ native |
|---|---:|---:|---:|---:|
| Hỗ trợ SDK/thiết bị | 30% | 4 | 5 | 5 |
| Tốc độ duy trì cả hai OS | 20% | 5 | 3 | 2 |
| Ổn định chức năng offline | 20% | 4 | 4 | 4 |
| Năng lực nhóm | 15% | 5 | 3 | 2 |
| Chi phí/rủi ro chuyển đổi thấp | 15% | 5 | 3 | 1 |
| **Tổng điểm có trọng số (thang 5)** | **100%** | **4,50** | **3,80** | **3,15** |

Các điểm là **giả định để minh họa cách tính**, không phải đánh giá khách quan về React Native hoặc native. Điểm A = (4 × 30 + 5 × 20 + 4 × 20 + 5 × 15 + 5 × 15) / 100 = **4,50**. Theo dữ kiện hiện tại, **chọn A** có cơ sở vì giải quyết thiếu sót của plugin với chi phí chuyển đổi thấp.

Nhưng nếu thử trên một nhóm thiết bị iOS bắt buộc dùng cho thấy A chỉ đạt 96% lượt quét đúng hạn, còn B vượt 99%, và nhóm xác nhận không thể sửa A trong giới hạn dự án, **A bị loại bởi điều kiện bắt buộc** dù điểm có trọng số cao. Khi đó B là phương án đáng ưu tiên; C chỉ nên được mở lại nếu nhiều phần khác của app cũng gặp giới hạn không thể khắc phục và lợi ích chuyển toàn bộ vượt tổng chi phí.

Ví dụ cho thấy hai điểm quan trọng: **thử thay đổi ở phạm vi nhỏ trước**, và **kiểm tra điều kiện bắt buộc trước khi so bảng điểm**.

## 8. Khi chuyển đổi đã được chọn, giảm rủi ro như thế nào?

Việc chuyển framework, tầng lưu trữ hay SDK có thể ảnh hưởng người dùng đã cài app, dữ liệu cũ và bản phát hành trên cửa hàng. Nên thực hiện theo mốc có thể đo và dừng:

1. **Khoanh phạm vi:** xác định mô-đun cần thay, API giữa các phần và các tính năng vẫn hoạt động.
2. **Thử phần khó nhất trước:** SDK native, quyền, tác vụ nền, mạng bất ổn, thời lượng pin và dữ liệu ngoại tuyến.
3. **Bảo toàn tương thích:** kiểm thử migration bằng dữ liệu từ phiên bản đã phát hành; bảo đảm server tiếp tục hỗ trợ client cũ trong giai đoạn chuyển tiếp.
4. **Đo trước/sau trên cùng kịch bản:** latency, crash, pin, tính năng, khả năng tiếp cận và chi phí phát triển.
5. **Phát hành có kiểm soát:** thử nội bộ/beta, triển khai theo nhóm khi kênh hỗ trợ, theo dõi theo build và OS; chuẩn bị hotfix.
6. **Rà lại quyết định:** nếu số đo mới không đáp ứng mục tiêu, dừng mở rộng và điều tra, thay vì tiếp tục chỉ vì đã đầu tư công sức.

Đừng mặc định có thể tự động hạ cấp ứng dụng về bản cũ hoặc khôi phục schema database sau migration. Phương án xử lý sự cố phải dựa trên khả năng thực tế của hệ thống cập nhật, dữ liệu đã biến đổi và dịch vụ phía server.

## 9. Khi nào chưa đủ cơ sở đổi công nghệ?

Những sự kiện dưới đây nên dẫn tới theo dõi hoặc điều tra thông thường, **chưa đủ để kết luận phải thay stack**:

- Một thành viên thích framework mới, hoặc một công nghệ đang thịnh hành.
- Một lỗi chỉ xảy ra ở build debug nhưng chưa có dữ liệu từ release.
- Độ trễ do API, hình ảnh hoặc truy vấn chưa tối ưu, chưa có profile chứng minh giới hạn nền tảng.
- Plugin thiếu một API nhưng có thể viết adapter native nhỏ, dễ bảo trì.
- Yêu cầu chạy nền không phù hợp với giới hạn Android/iOS, dù framework nào cũng phải tuân thủ.
- Một tuần chỉ số kém do sự cố mạng/dịch vụ bên ngoài đã xác định nguyên nhân.

Các tín hiệu này vẫn cần được ghi lại. Nếu lặp đi lặp lại, chúng có thể trở thành bằng chứng cho lần rà soát kiến trúc tiếp theo.

## 10. Checklist ra quyết định

- [ ] Vấn đề và người dùng bị ảnh hưởng đã được mô tả bằng dữ kiện cụ thể.
- [ ] Đã phân biệt điều kiện bắt buộc với tiêu chí tối ưu; ngưỡng và nguồn đo rõ ràng.
- [ ] Đã thử trên Android/iOS, bản OS và thiết bị đại diện, với build release khi phù hợp.
- [ ] Đã phân tích tầng gây lỗi và thử cách sửa nhỏ trong stack hiện tại.
- [ ] Đã cân nhắc phương án bổ sung native hoặc thay một mô-đun, ngoài phương án viết lại.
- [ ] Đã xét hiệu năng, quyền truy cập, tác vụ nền, dữ liệu ngoại tuyến, bảo mật và phát hành.
- [ ] Đã ước lượng tổng chi phí sở hữu và rủi ro trong ít nhất một chu kỳ sản phẩm.
- [ ] Có kế hoạch kiểm thử migration, tương thích với bản cũ và xử lý sự cố.
- [ ] ADR đã ghi quyết định, bằng chứng, người phụ trách và thời điểm rà soát lại.

## 11. Câu hỏi vận dụng

**Câu 1.** Ứng dụng Flutter khởi động chậm trên Android. Vì sao phải đo phần khởi tạo SDK, truy vấn dữ liệu và thử build release trước khi đề xuất chuyển sang Kotlin?

**Câu 2.** Sản phẩm yêu cầu đồng bộ chính xác lúc 02:00 kể cả khi iOS đã đình chỉ ứng dụng. Chỉ viết lại bằng Swift có đáp ứng chắc chắn được không? Nên xem xét lựa chọn nào?

**Câu 3.** Một plugin NFC không được duy trì nhưng toàn bộ phần còn lại của app đa nền tảng ổn định. Hãy nêu ba phương án cần thử trước khi đề xuất viết lại app.

**Câu 4.** Tỷ lệ đồng bộ đang là 98,8% so với mục tiêu 99,5%, đồng thời nhóm vừa thay API server. Bằng chứng nào giúp phân biệt lỗi giao thức với giới hạn framework mobile?

### Gợi ý tự đối chiếu

1. Độ trễ có thể nằm ở khởi tạo, dữ liệu hoặc mạng. Cần đo trên đúng đường chạy release và xác định nguyên nhân trước khi so sánh công nghệ.
2. Không có bảo đảm chung về chạy tác vụ đúng một thời điểm tùy ý khi hệ điều hành đình chỉ app. Cần xem lại yêu cầu, cơ chế đồng bộ khi app hoạt động, lịch tác vụ nền được hỗ trợ và thiết kế phía server.
3. Thay plugin được duy trì; viết adapter/native module dùng SDK chính thức; tách riêng phần NFC sang native. Kiểm thử trên thiết bị thật, quyền, chi phí bảo trì và độ ổn định.
4. Đối chiếu log trước/sau đổi API, mã lỗi server, retry, idempotency, hàng đợi offline, trạng thái mạng và bản OS. Nếu server gây lỗi, đổi framework UI không xử lý đúng nguyên nhân.

## 12. Nguồn tham khảo kỹ thuật

- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture)
- [Android Developers — Background work](https://developer.android.com/develop/background-work)
- [Apple Developer — Background Tasks](https://developer.apple.com/documentation/backgroundtasks)
- [Flutter — Platform-specific code](https://docs.flutter.dev/platform-integration/platform-channels)
- [React Native — Native Platform](https://reactnative.dev/docs/native-platform)

Quy định SDK, phiên bản OS và chính sách phân phối có thể thay đổi; trong dự án thực tế, cần kiểm tra tài liệu hiện hành của nền tảng trước khi chốt giải pháp.

**Kết luận:** chỉ nên mở lại quyết định công nghệ khi có thay đổi ràng buộc, số liệu chất lượng hoặc rủi ro duy trì đủ rõ. Hãy kiểm tra nguyên nhân, xác định điều kiện bắt buộc, thử giải pháp có phạm vi nhỏ nhất đáp ứng mục tiêu, sau đó so sánh chi phí và đo kết quả triển khai.
