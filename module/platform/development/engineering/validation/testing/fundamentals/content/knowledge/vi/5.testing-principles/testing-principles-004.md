# Sự tập trung của khiếm khuyết và cách quan sát các vùng có vấn đề

> **Mục tiêu học tập:** Sau bài này, người học có thể (1) giải thích nguyên tắc **defect clustering – khiếm khuyết có xu hướng tập trung**; (2) phân biệt sự tập trung của khiếm khuyết với tần suất lỗi được quan sát; (3) nhận diện các vùng có rủi ro qua bug report, kết quả kiểm thử, telemetry và thay đổi mã; (4) tính và diễn giải các chỉ số đơn giản mà không bỏ qua sự khác biệt về mức sử dụng và mức độ kiểm tra; (5) thiết kế chiến lược kiểm thử theo rủi ro cho các vùng nghi vấn; và (6) nhận biết các sai lệch thường làm nhóm kết luận nhầm về “điểm nóng” lỗi.

Bài thuộc chương **Nguyên tắc kiểm thử** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Mô-đun hướng tới nền tảng kiểm thử phần mềm: phân biệt *error – defect – failure*, *verification – validation*, cấp độ và loại kiểm thử, thiết kế test case, chuẩn bị dữ liệu và môi trường, chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi, đồng thời đánh giá mức bao phủ theo rủi ro. Trong thực tế, nguồn lực kiểm thử có hạn; nguyên tắc tập trung khiếm khuyết giúp trả lời câu hỏi: **nên quan sát, điều tra và kiểm thử kỹ phần nào của hệ thống trước?**

## 1. Tình huống mở đầu: 40 lỗi có phân bố đều không?

Giả sử một đội đang phát triển nền tảng thương mại điện tử. Trong một khoảng thời gian thống nhất, các lỗi sản phẩm **đã xác nhận và đã loại trùng** được phân theo thành phần chính:

| Thành phần | Số khiếm khuyết ghi nhận |
|---|---:|
| Giỏ hàng/đặt hàng (*Checkout*) | 17 |
| Thanh toán (*Payment*) | 11 |
| Danh mục (*Catalog*) | 5 |
| Tìm kiếm (*Search*) | 4 |
| Tài khoản (*Account*) | 2 |
| Thông báo (*Notification*) | 1 |
| **Tổng** | **40** |

Hai thành phần đầu có **28/40 = 70%** số khiếm khuyết được ghi nhận, dù chỉ là **2/6** thành phần trong cách chia này. Đây là ví dụ một phân bố **không đều**. Nhóm có lý do để kiểm tra sâu các luồng Checkout/Payment, nhưng **chưa đủ bằng chứng** để khẳng định đây là hai thành phần kém chất lượng nhất.

Các câu hỏi cần đặt ngay:

- Hai thành phần này có nhiều mã, nhiều lần thay đổi, nhiều giao dịch hay nhiều test hơn những phần khác không?
- Bug được ghi nhận theo **cùng tiêu chí** hay một nhóm tách một lỗi thành nhiều ticket?
- Các lỗi là **defect khác nhau** hay nhiều sự cố do **cùng một nguyên nhân**?
- Có bao nhiêu lỗi gây thất bại thật cho người dùng, mức nghiêm trọng ra sao?
- Các module ít báo lỗi đã được kiểm thử đầy đủ chưa, hay chưa ai chạm đến chúng?
- Dữ liệu phản ánh đúng phiên bản và khoảng thời gian cần quyết định không?

Đó là tinh thần của nguyên tắc: **nhận ra nơi lỗi có xu hướng xuất hiện nhiều để tập trung điều tra và phòng ngừa; không biến số lượng bug thô thành phán quyết về con người hoặc chất lượng toàn diện.**

## 2. Nguyên tắc defect clustering là gì?

**Defect clustering – sự tập trung của khiếm khuyết** là quan sát thực tiễn rằng trong nhiều hệ thống phần mềm, một tỷ lệ lớn các khiếm khuyết được tìm thấy có thể nằm trong một số tương đối ít thành phần, tính năng, đường đi hoặc vùng giao tiếp.

Nguyên tắc này là **xu hướng cần kiểm tra bằng dữ liệu**, không phải định luật luôn đúng. Nó thường gắn với trực giác kiểu Pareto: đôi khi một phần nhỏ phạm vi chứa phần lớn lỗi. Câu nói “80% lỗi nằm trong 20% module” là **ví dụ dễ nhớ**, không phải tỷ lệ phải xuất hiện ở mọi dự án hay mục tiêu phải ép số liệu cho khớp.

### 2.1. “Vùng” có thể được định nghĩa theo nhiều cách

Không bắt buộc chỉ đếm lỗi theo file hoặc module. Tùy quyết định cần đưa ra, vùng có thể là:

| Cách chia vùng | Ví dụ | Khi nào hữu ích |
|---|---|---|
| **Thành phần kỹ thuật** | Dịch vụ thanh toán, hệ quản trị phiên, cơ sở dữ liệu đơn hàng | Điều tra code, kiến trúc, ownership, integration test. |
| **Hành trình nghiệp vụ** | Tìm hàng → vào giỏ → nhập mã → thanh toán | Đánh giá rủi ro đối với mục tiêu người dùng, E2E và acceptance test. |
| **Điều kiện dữ liệu** | Giá trị biên, trạng thái rỗng, dữ liệu cũ, nhiều tiền tệ | Tìm lỗi quy tắc, parsing, migration hoặc test data. |
| **Trạng thái/tương tác** | Timeout, retry, cạnh tranh đồng thời, chuyển phiên bản | Phát hiện failure hiếm nhưng tác động lớn. |
| **Môi trường/cấu hình** | Trình duyệt, thiết bị, phiên bản hệ điều hành, vùng triển khai | Khoanh vùng tương thích hoặc sai cấu hình. |
| **Điểm tích hợp** | API thanh toán ↔ đơn hàng ↔ tồn kho | Nhận diện nơi hợp đồng và trạng thái giữa các hệ thống dễ lệch. |

Ví dụ, nhiều failure ở **luồng thanh toán** không có nghĩa tất cả defect nằm trong `payment-service`. Có thể nguyên nhân ở giỏ hàng, cơ chế retry của client, callback của đối tác hoặc cách đồng bộ trạng thái.

### 2.2. Các khái niệm không nên đánh đồng

| Thuật ngữ | Đang nói đến điều gì? |
|---|---|
| **Error** | Sai sót của con người khi hiểu yêu cầu, thiết kế, lập trình hoặc vận hành. |
| **Defect/Fault** | Khiếm khuyết trong đặc tả, mã, dữ liệu, cấu hình hoặc sản phẩm công việc có thể dẫn đến hành vi sai. |
| **Failure** | Hành vi không đáp ứng mong đợi khi hệ thống thực thi trong điều kiện xác định. |
| **Incident** | Sự kiện vận hành cần điều tra/ứng phó; có thể do defect, hạ tầng, phụ thuộc hoặc tác nhân ngoài. |
| **Hotspot/điểm nóng** | Vùng được ưu tiên xem xét do tín hiệu tập trung lỗi, thay đổi, tác động hoặc rủi ro; là **giả thuyết làm việc**, không nhất thiết đã chứng minh có nhiều defect. |

Một defect **có thể gây nhiều failure**; một incident **có thể liên quan nhiều defect**. Một bug report cũng có thể không phải defect sản phẩm: có thể do môi trường hoặc test sai. Vì vậy **40 ticket ≠ 40 defect thật ≠ 40 sự cố người dùng**.

## 3. Vì sao khiếm khuyết có thể tập trung?

Một số nguyên nhân có thể xuất hiện đồng thời:

1. **Độ phức tạp cao:** nhiều điều kiện, trạng thái, nhánh xử lý và ngoại lệ khó bao phủ bằng test đơn giản.
2. **Tích hợp dày đặc:** nhiều API, dữ liệu và dịch vụ có thể bất đồng bộ, timeout hoặc khác phiên bản.
3. **Thay đổi thường xuyên (*code churn*):** vùng sửa liên tục có nhiều cơ hội phát sinh hồi quy và xung đột.
4. **Quy tắc nghiệp vụ khó:** ví dụ tính tiền, thuế, làm tròn, khuyến mãi, hoàn tiền, giới hạn quyền.
5. **Nợ kỹ thuật và phụ thuộc chặt:** logic trùng lặp, ownership chưa rõ, thiếu khả năng quan sát và khó test độc lập.
6. **Dữ liệu và trạng thái đa dạng:** nhiều loại khách, vai trò, đơn hàng, mốc thời gian hoặc dữ liệu lịch sử.
7. **Thiếu phản hồi chất lượng:** lỗi cũ không được phân tích nguyên nhân gốc; test hồi quy thiếu hoặc không đáng tin.
8. **Mức sử dụng và mức quan sát cao:** phần dùng nhiều hay bị kiểm nhiều **có khả năng được phát hiện lỗi nhiều hơn**, ngay cả khi tỷ lệ lỗi thực sự không cao hơn.

Điểm cuối đặc biệt quan trọng: **sự tập trung lỗi ghi nhận được là kết quả của cả chất lượng thực lẫn cơ hội phát hiện**.

~~~mermaid
flowchart TD
  A["Độ phức tạp, thay đổi, tích hợp, dữ liệu"] --> C["Khả năng có khiếm khuyết"]
  B["Lượng sử dụng, test effort, quan sát và cách báo cáo"] --> D["Khả năng phát hiện/ghi nhận"]
  C --> E["Số lỗi được báo cáo tại một vùng"]
  D --> E
  E --> F["Giả thuyết vùng có vấn đề"]
  F --> G["Đối chiếu rủi ro, mẫu số và bằng chứng"]
  G --> H["Ưu tiên kiểm thử, phân tích nguyên nhân và cải tiến"]
~~~

**Ví dụ thiên lệch phát hiện:** Checkout có 200 test tự động và được dùng hàng nghìn lần mỗi ngày; trang cấu hình quản trị chỉ có 10 test và ít người dùng. Checkout có nhiều bug report hơn có thể là vì **được quan sát nhiều hơn**. Việc không thấy lỗi ở trang quản trị không chứng minh phần đó an toàn hoặc không có defect.

## 4. Tại sao đếm bug đơn thuần không đủ?

Muốn sử dụng dữ liệu để ra quyết định, ít nhất phải kiểm soát bốn vấn đề.

### 4.1. Định nghĩa đơn vị đếm

Hãy chọn rõ một trong các đơn vị:

- **Defect duy nhất đã xác nhận**: mỗi nguyên nhân/khiếm khuyết được ghi nhận một lần theo quy ước, có thể liên kết nhiều ticket và failure.
- **Bug report/ticket**: số báo cáo nhận được; có thể chứa trùng lặp, không tái hiện hoặc vấn đề test.
- **Failure event**: số lần hệ thống có hành vi sai; một defect có thể tạo nhiều event.
- **Incident**: số sự cố vận hành; một incident có thể bao gồm nhiều failure và hệ thống.
- **Người dùng/phiên bị ảnh hưởng**: đo phạm vi tác động theo định nghĩa thống nhất.

Nếu muốn nói về **defect clustering**, nên bắt đầu từ số **defect sản phẩm đã xác nhận và được khử trùng lặp**. Nếu muốn quyết định ưu tiên sửa sự cố đang gây hại, **tần suất failure và số người bị ảnh hưởng** cũng rất quan trọng.

### 4.2. Định nghĩa khoảng thời gian và phiên bản

So sánh **cùng cửa sổ quan sát** và giải thích sự khác biệt về release:

- 14 ngày gần nhất khác với toàn bộ lịch sử ba năm.
- Một bản major release có nhiều thay đổi không tương đương bản hotfix nhỏ.
- Có defect được tạo từ lâu nhưng chỉ vừa được phát hiện.
- Một ticket mở lại không nên tự động thành một defect mới.

Nên lưu riêng thời điểm **báo lỗi**, **phát hiện**, **tạo thay đổi nghi gây lỗi** (nếu có chứng cứ) và **triển khai bản sửa**. Không suy đoán rằng lỗi thuộc sprint hiện tại chỉ vì ticket được tạo trong sprint đó.

### 4.3. Phân vùng và quy tắc gán nguyên nhân

Một failure ở Checkout có thể có nguyên nhân gốc trong Payment. Có ít nhất hai cột hữu ích:

- **Vùng biểu hiện/ảnh hưởng:** người dùng thấy lỗi ở đâu, hành trình nào bị gián đoạn?
- **Vùng nguyên nhân gốc:** khiếm khuyết nằm ở thành phần nào sau khi điều tra?

Nếu chưa xác định nguyên nhân, ghi **unknown/under investigation**, tránh gán bừa. Phân nhóm theo vùng ảnh hưởng giúp ưu tiên trải nghiệm; phân nhóm theo nguyên nhân giúp đầu tư cải tiến code.

### 4.4. Trọng số tác động

Một lỗi hiển thị nhãn và một lỗi thu trùng tiền không nên có trọng số như nhau trong quyết định phát hành.

| Lỗi | Số lần có thể thấy | Tác động có thể có | Ý nghĩa khi ưu tiên |
|---|---:|---|---|
| Chữ trên nút bị tràn ở một màn hình | Cao | Thường thấp đến vừa, tùy khả năng thao tác | Nên sửa theo trải nghiệm và phạm vi thiết bị hỗ trợ. |
| Đơn hàng bị mất khi retry thanh toán | Thấp hoặc khó tái hiện | Có thể cao về tiền và đối soát | Cần ưu tiên vì hậu quả, không chờ số lượng ticket lớn. |
| Phân quyền sai làm lộ thông tin | Có thể rất hiếm | Nghiêm trọng, có thể thuộc kiểm soát bắt buộc | Kiểm soát dù chưa có báo cáo từ người dùng. |

Điểm nóng chỉ dựa trên **số lỗi** có thể che giấu một defect hiếm nhưng gây hậu quả lớn.

## 5. Đọc dữ liệu mẫu: từ số lỗi đến tần suất thất bại

Ta sử dụng lại ví dụ thương mại điện tử ở phần 1. Số **defect duy nhất** trong 14 ngày:

| Thành phần | Defect đã xác nhận | Tỷ trọng trên 40 | Có thể kết luận |
|---|---:|---:|---|
| Checkout | 17 | 42,5% | Tập trung nhiều defect **được phát hiện**. |
| Payment | 11 | 27,5% | Nên phân tích tiếp nguồn và tác động. |
| Catalog | 5 | 12,5% | Có lỗi, chưa đủ căn cứ xếp rủi ro thấp. |
| Search | 4 | 10,0% | Cần xét lượng thay đổi và lưu lượng. |
| Account | 2 | 5,0% | Ít lỗi được phát hiện, chưa chắc ít lỗi tồn tại. |
| Notification | 1 | 2,5% | Có thể ít rủi ro hoặc ít được kiểm tra. |
| **Tổng** | **40** | **100%** | — |

Tính tỷ trọng hai vùng đầu:

\[
S_{\text{Checkout+Payment}}
=\frac{17+11}{40}\times100\%=70\%
\]

Con số này đủ để **mở một cuộc điều tra có trọng tâm**; nó chưa đo xác suất lỗi với mỗi lượt sử dụng.

### 5.1. Quan sát failure theo mẫu số có ý nghĩa

Giả sử có thêm số **phiên thực hiện một hành trình đã định nghĩa** và **số phiên không hoàn thành do sự cố kỹ thuật được xác minh** trong cùng 14 ngày. Đây là một bảng **giả lập độc lập** với số defect:

| Hành trình | Số phiên hợp lệ | Phiên thất bại do sự cố đã xác minh | Tỷ lệ thất bại quan sát |
|---|---:|---:|---:|
| Đặt hàng | 12.000 | 96 | **0,80%** |
| Thanh toán | 8.000 | 48 | **0,60%** |
| Xem danh mục | 50.000 | 55 | **0,11%** |
| Tìm kiếm | 30.000 | 24 | **0,08%** |
| Quản lý tài khoản | 20.000 | 10 | **0,05%** |
| Nhận thông báo | 15.000 | 15 | **0,10%** |

Ví dụ:

\[
\text{Tỷ lệ failure của Checkout}
=\frac{96}{12\,000}\times100\%=0{,}8\%
\]

Đây là phép đo theo **phiên/hành trình**, không phải “defect density”. Một defect có thể làm 96 phiên thất bại; nhiều defect khác có thể chưa từng bị kích hoạt. Ngoài ra, **không phải mọi lần người dùng bỏ giỏ hàng đều do lỗi kỹ thuật**; định nghĩa failure cần loại trừ các lý do bình thường như thay đổi ý định mua.

Cẩn thận với mẫu số:

- Cùng một người có thể tạo nhiều phiên; đừng diễn giải thành “0,8% khách hàng” nếu chưa đo người dùng duy nhất.
- Phiên có thể bị ghi trùng nếu thiết kế event không rõ; cần xác định session ID hoặc business operation ID.
- Một hành trình có thể phụ thuộc nhiều dịch vụ; không gán nguyên nhân cho thành phần nếu chưa điều tra.
- Nếu telemetry mất sự kiện, tỷ lệ có thể bị lệch; cần xem chất lượng dữ liệu.
- Nếu số phiên rất ít, tỷ lệ dao động mạnh; luôn công bố cả **tử số và mẫu số**.

### 5.2. Số lượng lỗi, tần suất failure và mức độ nghiêm trọng trả lời các câu hỏi khác nhau

| Chỉ số | Trả lời câu hỏi | Không chứng minh |
|---|---|---|
| Số defect duy nhất được xác nhận theo vùng | “Đội đã tìm thấy nhiều khiếm khuyết ở đâu?” | Xác suất tồn tại defect chưa tìm ra hoặc rủi ro hiện tại. |
| Tỷ lệ phiên thất bại | “Tác vụ được quan sát đang gặp sự cố bao nhiêu lần?” | Có bao nhiêu defect khác nhau hoặc nguyên nhân nằm ở đâu. |
| Số người/tài khoản/đơn bị ảnh hưởng | “Quy mô hậu quả thực tế thế nào?” | Mức độ khó sửa hoặc số lượng test cần thêm. |
| Severity và thời gian ảnh hưởng | “Hậu quả nghiêm trọng và kéo dài bao lâu?” | Chỉ số nguyên nhân gốc nếu chưa điều tra. |
| Số lần thay đổi mã, độ phức tạp | “Vùng nào có tín hiệu rủi ro kỹ thuật?” | Vùng đó chắc chắn có defect. |
| Độ bao phủ theo rủi ro | “Những tình huống quan trọng đã được kiểm chứng chưa?” | Phần chưa quan sát không còn lỗi. |

**Cảnh báo:** Lấy **số defect duy nhất / số phiên sử dụng** rồi gọi là “tỷ lệ lỗi” là sai nghĩa: tử số đếm *loại khiếm khuyết*, mẫu số đếm *lượt hành vi*. Chỉ tạo tỷ lệ khi hai đại lượng có định nghĩa phù hợp với nhau.

## 6. Nhận diện điểm nóng bằng nguồn dữ liệu nào?

Không có một nguồn dữ liệu duy nhất đủ đáng tin. Cần kết hợp nhiều tín hiệu độc lập tương đối.

### 6.1. Bug tracker và báo cáo sự cố

Các trường nên có khi ghi defect:

| Trường | Vì sao cần |
|---|---|
| Mã defect, phiên bản, thời điểm phát hiện | Đếm đúng và biết phạm vi phiên bản. |
| Trạng thái xác nhận/loại trùng | Không nhầm report trùng hoặc lỗi test thành defect sản phẩm. |
| Vùng biểu hiện và vùng nguyên nhân gốc | Phân tích tác động và nơi cần sửa khác nhau. |
| Severity, khả năng tái hiện, mức ảnh hưởng | Ưu tiên theo rủi ro, không chỉ theo số lượng. |
| Điều kiện kích hoạt và dữ liệu test | Phát hiện cụm lỗi theo hành vi, môi trường hoặc trạng thái. |
| Loại nguyên nhân gốc sau điều tra | Đề xuất phòng ngừa: yêu cầu, thuật toán, đồng bộ, phân quyền, dữ liệu, cấu hình. |
| Test phát hiện, môi trường, bằng chứng | Đánh giá hiệu quả test và điểm mù quan sát. |
| Liên kết incident, PR sửa, test hồi quy | Theo dõi từ biểu hiện đến khắc phục và phòng ngừa. |

Một vấn đề “Checkout không hoàn tất” có thể là lỗi sản phẩm, lỗi tài khoản test hoặc cổng thử đang ngừng hoạt động. **Triage trước khi đưa vào biểu đồ defect clustering**.

### 6.2. Kết quả kiểm thử qua các cấp độ

- **Unit test:** nhóm failure theo hàm/quy tắc và điều kiện biên; bỏ test fail do assertion/test data trước khi phân loại.
- **Integration/contract test:** chú ý những ranh giới API, migration, mapping và trạng thái bất đồng bộ.
- **System/E2E test:** xem hành trình nào thường thất bại, điều kiện nào kích hoạt và khả năng ảnh hưởng người dùng.
- **Exploratory test:** ghi các vùng tester tìm nhiều lỗi có ý nghĩa, đặc biệt đường đi bất thường chưa có trong test case.
- **Security/performance/reliability test:** theo dõi vùng có rủi ro tác động lớn, kể cả khi không có nhiều lỗi chức năng.

Tần suất test fail **không đồng nghĩa** số defect sản phẩm: một test có thể fail 100 lần bởi cùng một lỗi; nhiều test có thể cùng fail do fixture hoặc môi trường chung. Cần **gom theo nguyên nhân** trước khi tổng hợp.

### 6.3. Telemetry sản xuất

Có thể quan sát:

- Tỷ lệ yêu cầu/tác vụ không hoàn tất theo API, hành trình, phiên bản và thời điểm.
- Lỗi ứng dụng đã phân loại: timeout, conflict bất thường, trạng thái không nhất quán, dữ liệu sai định dạng.
- Log có cấu trúc gắn *correlation ID*, trace qua các dịch vụ, metric theo kết quả nghiệp vụ.
- Thời gian phục hồi và tác động đến khách hàng/đơn hàng.
- Các cụm theo thiết bị, locale, hệ điều hành, vùng mạng, phiên bản client hoặc thời điểm triển khai.

Ví dụ sự kiện telemetry có cấu trúc, **dùng dữ liệu tổng hợp, không ghi thông tin nhạy cảm**:

~~~json
{
  "event": "checkout_finalization_failed",
  "occurredAt": "2026-12-14T03:20:15Z",
  "service": "checkout",
  "release": "2026.12.14-1",
  "operationId": "test-op-1042",
  "correlationId": "trace-test-239",
  "failureCategory": "payment_state_conflict",
  "result": "failed",
  "environment": "staging"
}
~~~

Trong hệ thống thật, `operationId` và `correlationId` phải tuân theo chính sách lưu trữ và quyền truy cập. Không đẩy số thẻ, token, mật khẩu hoặc nội dung cá nhân vào log chỉ để tiện debug.

**Vùng có nhiều HTTP 500** có thể đáng điều tra, nhưng status code riêng lẻ chưa đủ. Ví dụ HTTP 409 có thể là **từ chối hợp lệ** khi khách tranh một suất cuối, hoặc lỗi cạnh tranh cần sửa tùy hợp đồng. Đọc failure theo **quy tắc nghiệp vụ đã xác nhận**.

### 6.4. Thay đổi mã và rủi ro kiến trúc

Trong code review và phân tích lịch sử thay đổi, có thể xem:

- Tần suất file/chức năng bị sửa trong một cửa sổ nhất quán.
- Số thành phần phụ thuộc và mức độ thay đổi hợp đồng.
- Độ phức tạp nhánh xử lý, nhiều trạng thái và ngoại lệ.
- Test quan trọng thiếu hoặc thường xuyên không ổn định.
- Tỷ lệ bug hồi quy sau sửa, thay đổi lặp đi lặp lại cùng vùng.
- Các thành phần vừa thay owner, thay công nghệ hoặc có migration phức tạp.

Các chỉ số này là **tín hiệu gợi ý**, không phải bằng chứng code có defect. Một module thay đổi nhiều vì phát triển tính năng mới có thể có nhiều bug report chỉ vì được đầu tư kiểm thử mạnh. Phải đọc trong bối cảnh sản phẩm.

### 6.5. Hỗ trợ khách hàng và ý kiến người dùng

Ticket hỗ trợ, đánh giá khó khăn sử dụng, báo cáo gián đoạn có thể lộ ra **vùng đau của người dùng** không được test tự động quan sát. Ví dụ người dùng liên tục hỏi “đã thanh toán chưa?” có thể là **vấn đề validation** về trạng thái và ngôn ngữ giao diện, dù API hoạt động đúng đặc tả.

Cần phân loại giữa **defect chức năng**, **vấn đề khả dụng**, **nhu cầu chưa được đáp ứng**, **lỗi vận hành** và **yêu cầu mới**. Không gộp toàn bộ thành “bug” chỉ để tăng dữ liệu.

## 7. Phương pháp từng bước để phát hiện và xác nhận vùng nghi vấn

~~~mermaid
flowchart TD
  A["Chọn mục tiêu và cửa sổ quan sát"] --> B["Chuẩn hóa dữ liệu lỗi, kiểm thử, vận hành"]
  B --> C["Khử trùng lặp, phân loại, đối chiếu phiên bản"]
  C --> D["Nhóm theo vùng biểu hiện và nguyên nhân"]
  D --> E["Tính số lượng, tác động và mẫu số"]
  E --> F["Nêu giả thuyết vùng rủi ro"]
  F --> G["Điều tra thủ công + test tập trung"]
  G --> H{"Bằng chứng xác nhận giả thuyết?"}
  H -- "Có" --> I["Sửa nguyên nhân, tăng kiểm soát và hồi quy"]
  H -- "Chưa" --> J["Điều chỉnh cách đo, bổ sung dữ liệu"]
  I --> K["Theo dõi hiệu quả và rủi ro còn lại"]
  J --> F
  K --> A
~~~

### Bước 1 — Xác định quyết định cần đưa ra

Ví dụ: “Trong tuần này, chọn ba luồng để bổ sung kiểm thử hồi quy trước release” khác với “Tìm nguyên nhân tỷ lệ thanh toán thất bại tăng đột ngột”. Mục tiêu quyết định sẽ chi phối mẫu số, nguồn dữ liệu và phân vùng.

**Đầu ra:** câu hỏi có phạm vi, thời gian, phiên bản, người chịu trách nhiệm và tiêu chí thành công.

### Bước 2 — Chuẩn hóa dữ liệu

Lọc bug report không đủ bằng chứng, phân loại test defect/data/environment, đánh dấu duplicate, phân biệt production với staging. Gắn cùng quy tắc severity; nếu quy ước severity đổi giữa các kỳ, phải chú thích.

**Đầu ra:** bảng nguồn có thể truy vết tới ticket, incident, log và test run.

### Bước 3 — Nhóm theo hai chiều

- **Nơi failure xuất hiện**: hành trình hoặc màn hình nào khách gặp lỗi?
- **Nơi defect hoặc giả thuyết nguyên nhân nằm**: module, quy tắc hoặc điểm tích hợp nào?

Một failure có thể ảnh hưởng nhiều hành trình, nên cần quy tắc đếm rõ: ví dụ **mỗi defect có một vùng nguyên nhân gốc chính**, cùng các nhãn *affected journeys* nhiều giá trị. Khi thống kê theo hành trình ảnh hưởng, tổng các nhãn có thể lớn hơn số defect duy nhất; không được lặng lẽ cộng như cùng một loại số liệu.

### Bước 4 — Tính chỉ số và kiểm tra sai lệch

Có thể dùng:

\[
\text{Tỷ trọng defect theo vùng}
=\frac{\text{Defect duy nhất trong vùng}}{\text{Tổng defect duy nhất}}\times100\%
\]

\[
\text{Tỷ lệ phiên thất bại}
=\frac{\text{Phiên hợp lệ gặp failure theo định nghĩa}}{\text{Tổng phiên hợp lệ}}\times100\%
\]

Bổ sung **số người bị ảnh hưởng**, **severity**, **thời gian ảnh hưởng**, **test effort**, **số thay đổi**, **khả năng quan sát** và **mức không chắc chắn**. Với dữ liệu ít hoặc không đủ mẫu số, nên ghi rõ “chưa đủ dữ liệu”, không tô đậm kết luận từ vài sự kiện.

### Bước 5 — Lập giả thuyết, không tự động kết án thành phần

Ví dụ: “Các failure khi retry thanh toán tăng sau khi thay đổi callback, có thể do thiếu idempotency hoặc đồng bộ trạng thái giữa Checkout và Payment.” Giả thuyết này có thể bị bác bỏ bằng log, contract và test.

**Một giả thuyết tốt có thể kiểm chứng**: nêu điều kiện gây lỗi, hành vi dự kiến, dữ liệu cần và dấu hiệu làm nó sai.

### Bước 6 — Kiểm thử tập trung, tìm nguyên nhân và đánh giá lại

Thiết kế test có chủ đích: normal path, dữ liệu biên, lỗi mạng, timeout, retry, đồng thời, trạng thái lịch sử, migration và quyền truy cập tùy rủi ro. Khi thấy defect, sửa nguyên nhân, thêm hồi quy và quan sát sau triển khai.

**Đầu ra:** quyết định cải tiến với bằng chứng trước/sau, không chỉ một biểu đồ màu đỏ.

## 8. Ví dụ kiểm thử tập trung vào vùng Checkout/Payment

Giả sử dữ liệu lịch sử cho thấy nhiều defect liên quan **thanh toán thử lại** (*retry*). Nghiệp vụ xác nhận quy tắc: **mỗi ý định thanh toán hợp lệ của một đơn hàng chỉ được tạo một khoản thu thành công**. Contract của cổng thanh toán thử hỗ trợ một khóa định danh yêu cầu; cách sử dụng khóa cần theo hợp đồng thực.

### 8.1. Mô hình hành vi cần bảo vệ

~~~mermaid
stateDiagram-v2
  [*] --> Pending
  Pending --> Processing: Gui yeu cau thanh toan
  Processing --> Paid: Xac nhan thu tien thanh cong
  Processing --> PendingReview: Timeout / ket qua chua ro
  PendingReview --> Paid: Doi soat thanh cong
  PendingReview --> Failed: Xac nhan that bai
  Failed --> Processing: Thu lai theo chinh sach
  Paid --> [*]
~~~

Đây là mô hình **minh họa**, không áp đặt rằng mọi cổng thanh toán có đúng các trạng thái này. Điểm cần xác nhận là: khi kết quả **chưa rõ**, hệ thống không được tự động coi là thất bại chắc chắn và tạo khoản thu mới không kiểm soát.

### 8.2. Ma trận test ưu tiên

| Test | Điều kiện/dữ liệu | Bằng chứng cần thu | Rủi ro được bao phủ |
|---|---|---|---|
| **PAY-01** | Một yêu cầu hợp lệ, cổng phản hồi thành công | Đơn chuyển trạng thái đúng; một khoản thu; biên nhận | Đường đi chính. |
| **PAY-02** | Gửi lại cùng ý định sau timeout phản hồi | Trạng thái cuối và số khoản thu thành công; trace | Thu trùng khi retry. |
| **PAY-03** | Hai yêu cầu gần đồng thời cho cùng ý định | Trạng thái đơn và giao dịch; dấu vết locking/transaction | Race condition. |
| **PAY-04** | Callback đến lặp hoặc sai thứ tự theo hợp đồng | Trạng thái không đi ngược sai quy tắc; audit | Trùng/lệch thứ tự sự kiện. |
| **PAY-05** | Một dịch vụ khởi động lại giữa quá trình | Dữ liệu bền vững, khả năng đối soát và phục hồi | Mất trạng thái khi hạ tầng lỗi. |
| **PAY-06** | Người dùng không có quyền xem giao dịch của người khác | Từ chối theo hợp đồng; không lộ dữ liệu | Phân quyền, riêng tư. |
| **PAY-07** | Dữ liệu giá trị biên của số tiền theo quy tắc đã duyệt | Tính đúng, định dạng và làm tròn | Sai tiền theo điều kiện biên. |

Test phải chạy ở **sandbox/dữ liệu thử**, với cơ chế dọn dữ liệu; không dùng giao dịch thật để giả lập thu trùng.

### 8.3. Ví dụ một test case có kết quả quan sát được

**TC-PAY-RETRY-02 — Không tạo khoản thu trùng khi mất phản hồi**

| Trường | Nội dung |
|---|---|
| Mục tiêu | Phát hiện lỗi xử lý lại yêu cầu thanh toán sau timeout. |
| Tiền điều kiện | Đơn thử chưa thanh toán; cổng sandbox; quyền hợp lệ; cơ chế nhận diện cùng ý định đã thống nhất. |
| Dữ liệu | Đơn `ORDER-T-01`; số tiền thử; khóa yêu cầu thử `REQ-T-01`; trace ID riêng. |
| Bước 1 | Gửi một yêu cầu thanh toán hợp lệ, giả lập mất **phản hồi về phía client** nhưng cho phép xử lý server tiếp tục. |
| Bước 2 | Gửi lại yêu cầu theo chính sách retry với cùng định danh ý định khi hợp đồng cho phép. |
| Bước 3 | Tra cứu trạng thái đơn, giao dịch, callback và bản ghi đối soát sandbox. |
| Expected | Tối đa một khoản thu thành công cho cùng ý định; trạng thái đơn nhất quán; client không hiển thị kết luận sai khi kết quả chưa xác định. |
| Bằng chứng | Request/response đã che dữ liệu nhạy cảm, trace ID, log sandbox, trạng thái cuối và kết quả đối soát. |
| Vùng nghi vấn | Client retry, Checkout API, Payment adapter, trạng thái đơn và xử lý callback. |

Nếu test fail, phải phân biệt **defect sản phẩm** với **test setup sai**, ví dụ test vô tình gửi hai khóa khác nhau hoặc mock không giống hợp đồng. Điều tra trước khi cộng thêm một defect vào bảng tập trung lỗi.

### 8.4. Làm gì sau khi phát hiện một cụm lỗi thực?

Giả sử nhiều defect cùng có nguyên nhân **trạng thái giao dịch cập nhật không nguyên tử**. Nếu chỉ vá từng endpoint, cụm lỗi có thể tái xuất hiện. Hành động phòng ngừa có thể là:

1. Review thiết kế chuyển trạng thái và hợp đồng idempotency.
2. Đưa quy tắc nhất quán dữ liệu vào lớp phù hợp, kiểm soát transaction/concurrency.
3. Bổ sung test race/retry/timeout và contract test ở ranh giới tích hợp.
4. Thêm trace và cảnh báo cho trạng thái giao dịch bất thường.
5. Thực hiện regression và đối soát sau release, xem sự cố tương tự có giảm không.

Đây là cách biến “điểm nóng” thành **cải thiện nguyên nhân gốc**, thay vì chỉ chạy nhiều test hơn ở một vùng.

## 9. Ưu tiên kiểm thử theo rủi ro: kết hợp tập trung lỗi với mức tác động

Một vùng có ít bug vẫn cần kiểm thử sâu khi hậu quả lớn, chẳng hạn phân quyền thông tin sức khỏe, mất dữ liệu hoặc tính tiền sai. Ngược lại, vùng có nhiều bug nhỏ nhưng ít người dùng có thể không phải ưu tiên cao nhất tại thời điểm phát hành.

Để lập danh sách kiểm thử, có thể đánh giá mỗi vùng theo:

- **Khả năng failure** từ dữ liệu đã chuẩn hóa, mức thay đổi, độ phức tạp và bất định.
- **Tác động** tới người dùng, doanh thu, dữ liệu, vận hành và nghĩa vụ bắt buộc.
- **Mức đã được kiểm soát** bằng test, review, monitoring, rollback, hỗ trợ.
- **Khoảng trống bằng chứng**: chưa có test đáng tin, môi trường không đại diện, thiếu dữ liệu production.
- **Chi phí và hiệu quả** của hoạt động bổ sung dự kiến.

Ví dụ thang 1–3 để thảo luận (đây là **số giả định**, không phải phép đo xác suất):

| Vùng/rủi ro | Khả năng 1–3 | Tác động 1–3 | Điểm sơ bộ | Quyết định dự kiến |
|---|---:|---:|---:|---|
| Thanh toán bị thu trùng khi retry | 2 | 3 | **6** | Ưu tiên test đồng thời/timeout, đối soát và kiểm soát idempotency. |
| Đơn hàng mất trạng thái sau callback | 2 | 3 | **6** | Ưu tiên contract, transaction, recovery và observability. |
| Tìm kiếm thiếu một dạng ký tự đặc biệt | 3 | 2 | **6** | Kiểm tra mức ảnh hưởng và tần suất; test các lớp input/locale. |
| Nhãn hiển thị lệch ở một giao diện phụ | 3 | 1 | **3** | Sửa theo mức ảnh hưởng, hỗ trợ thiết bị và kế hoạch phát hành. |
| Lộ dữ liệu giữa hai tài khoản | 1 | 3 | **3** | Vẫn cần kiểm soát theo yêu cầu bảo mật/riêng tư, dù điểm sơ bộ thấp. |

**Điểm số không phải phán quyết tự động**. Severity lớn, nghĩa vụ bắt buộc, hậu quả không thể đảo ngược và thiếu khả năng khôi phục có thể làm thay đổi ưu tiên. Dữ liệu lịch sử chỉ phản ánh **lỗi đã được phát hiện**, nên cần kết hợp kinh nghiệm miền nghiệp vụ và kiểm thử khám phá vùng chưa biết.

## 10. Quan sát bằng biểu đồ và số liệu như thế nào?

### 10.1. Biểu đồ Pareto để thấy phân bố, không ép kết luận

Sắp xếp các vùng theo số defect giảm dần, tính **phần trăm tích lũy**:

| Vùng (giảm dần) | Defect | Cộng dồn | Tỷ lệ cộng dồn |
|---|---:|---:|---:|
| Checkout | 17 | 17 | 42,5% |
| Payment | 11 | 28 | 70,0% |
| Catalog | 5 | 33 | 82,5% |
| Search | 4 | 37 | 92,5% |
| Account | 2 | 39 | 97,5% |
| Notification | 1 | 40 | 100,0% |

Một biểu đồ Pareto gồm cột số defect và đường phần trăm tích lũy sẽ làm rõ nhóm tập trung. Trong ví dụ **ba trên sáu vùng** chiếm 82,5%. Không nên nói “đúng quy luật 80/20” vì ba vùng là **50%**, không phải 20%.

Khi số vùng quá ít hoặc cách chia tùy ý, đồ thị có thể bị ảnh hưởng lớn bởi việc gom hoặc tách module. Dùng cùng quy tắc phân vùng để so sánh qua các kỳ.

### 10.2. Biểu đồ theo thời gian và theo phiên bản

Một bức tranh tại một thời điểm có thể che giấu xu hướng. Nên quan sát:

- Số defect mới xác nhận theo tuần và theo vùng.
- Các incident tác động lớn theo thời điểm triển khai.
- Tỷ lệ phiên thất bại trong các cửa sổ trước/sau thay đổi, có chú thích traffic.
- Đường xu hướng test fail do **sản phẩm** so với test fail do **fixture/hạ tầng**.
- Số lỗi tái diễn sau sửa và thời gian hồi phục.

**Chú ý:** giảm bug report sau khi giảm kiểm thử hoặc tắt cảnh báo **không phải bằng chứng chất lượng cải thiện**. Cần biết cơ hội phát hiện có thay đổi không.

### 10.3. Bản đồ nhiệt (*heatmap*) theo hai chiều

Khi dữ liệu đủ, có thể lập ma trận **hành trình × điều kiện**:

| Hành trình / Điều kiện | Đường đi chính | Giá trị biên | Mất kết nối | Retry/đồng thời | Phân quyền |
|---|---|---|---|---|---|
| Đặt hàng | Có bằng chứng | Có bằng chứng | Thiếu test | Thiếu test | Đã kiểm |
| Thanh toán | Có bằng chứng | Có bằng chứng | Nhiều failure | Nhiều failure | Đã kiểm |
| Tài khoản | Có bằng chứng | Thiếu test | Chưa đánh giá | Không áp dụng theo phạm vi | Thiếu test |
| Tìm kiếm | Có bằng chứng | Có failure đã xác minh | Có bằng chứng | Chưa xác định áp dụng | Chưa đánh giá |

Bảng trên mô tả **trạng thái thông tin**, không phải dữ liệu số cần tô màu. Heatmap tốt phải phân biệt **“0 lỗi sau khi đã kiểm”** với **“chưa kiểm hoặc không có telemetry”**. Ô trống không được hiểu là màu xanh an toàn.

## 11. Đo hiệu quả sau khi can thiệp vùng điểm nóng

Giả sử nhóm đã sửa nguyên nhân gốc và bổ sung test cho Checkout/Payment. Cần trả lời: **rủi ro thực sự giảm hay chỉ số lượng bug report giảm?**

Một số kiểm tra phù hợp:

1. **Đối chiếu cùng định nghĩa failure:** tỷ lệ phiên thanh toán thất bại trước/sau theo từng phiên bản, có tử số và mẫu số.
2. **Tách các nguyên nhân:** retry, timeout, dữ liệu không nhất quán, lỗi đối tác; xem cụm mục tiêu có giảm không.
3. **So độ nghiêm trọng và tác động:** số người/đơn ảnh hưởng và thời gian khôi phục có giảm không.
4. **Kiểm test mới còn phát hiện được defect:** regression có oracle độc lập, dữ liệu biên và mô phỏng lỗi hợp lý.
5. **Kiểm biến nhiễu:** lưu lượng, chiến dịch, thay đổi đối tác, cấu hình, khách hàng, môi trường và định nghĩa báo cáo.
6. **Ghi rủi ro còn lại:** trường hợp chưa kiểm, kết quả test blocked, điều kiện production không tái hiện được trong sandbox.

Ví dụ hai tuần trước có **96/12.000** phiên Checkout thất bại (0,8%), hai tuần sau là **40/16.000** phiên (0,25%). Đây là **cải thiện số liệu quan sát trong kịch bản giả định**; nó chưa tự chứng minh mọi cải thiện là do test hoặc bản sửa, vì lưu lượng, cơ cấu khách và cách ghi có thể thay đổi. Phân tích nguyên nhân và theo dõi qua nhiều cửa sổ sẽ tăng độ tin cậy.

## 12. Ngộ nhận khi áp dụng nguyên tắc tập trung khiếm khuyết

| Ngộ nhận | Hệ quả | Cách hiểu đúng |
|---|---|---|
| “Luôn đúng 80/20.” | Ép số liệu để tìm tỷ lệ mong muốn. | Đây là một **xu hướng quan sát**, tỷ lệ thực thay đổi theo hệ thống và cách chia vùng. |
| “Module nhiều bug nhất chắc chắn có chất lượng tệ nhất.” | Bỏ qua độ lớn, mức thay đổi, mức sử dụng và cường độ test. | Cần xét exposure, severity, phát hiện và bối cảnh. |
| “Module không có bug là an toàn.” | Không kiểm vùng chưa được quan sát hoặc ít người dùng. | 0 bug ghi nhận không chứng minh 0 defect tồn tại. |
| “Nhiều test fail nghĩa là nhiều bug.” | Một lỗi test data hoặc hạ tầng tạo hàng trăm thất bại giả. | Triage và nhóm theo nguyên nhân sản phẩm. |
| “Mọi defect cùng mức nghiêm trọng.” | Ưu tiên sửa nhãn nhỏ thay vì mất tiền/dữ liệu. | Xem tác động, khả năng gặp và nghĩa vụ bắt buộc. |
| “Tìm được điểm nóng thì chỉ kiểm điểm nóng.” | Bỏ sót rủi ro mới, luồng ít gặp nhưng nghiêm trọng. | Dành dung lượng kiểm thử cho rủi ro trọng yếu và vùng chưa biết. |
| “Sửa nhiều ticket là xử lý được điểm nóng.” | Cùng lỗi thiết kế lặp lại sau mỗi bản vá. | Tìm nguyên nhân hệ thống, phòng ngừa và test hồi quy. |
| “Bug report tăng sau khi thêm test là chất lượng xấu đi.” | Nhầm tăng năng lực phát hiện với tăng lỗi thực. | Theo dõi mức kiểm thử, bug escape, impact và xu hướng theo cohort. |
| “Không còn báo lỗi nghĩa là can thiệp hiệu quả.” | Che failure do thiếu telemetry hoặc thay đổi cách báo cáo. | Xác nhận điều kiện quan sát và tiêu chí đo không đổi. |
| “Dựa vào tỷ lệ lỗi là đủ quyết định release.” | Thiếu rủi ro bảo mật, an toàn hoặc dữ liệu. | Phối hợp tiêu chí chấp nhận, risk coverage và quyền chấp nhận rủi ro. |

### Liên hệ với các nguyên tắc kiểm thử khác

- **Exhaustive testing is impossible:** không thể kiểm mọi tổ hợp; tập trung rủi ro giúp phân bổ nguồn lực.
- **Early testing:** khi một vùng có xu hướng lỗi cao, review yêu cầu/thiết kế sớm có thể giảm công sửa sau này.
- **Pesticide paradox:** chạy lặp mãi một bộ test giống nhau sẽ bỏ sót các dạng lỗi khác; cần cập nhật test theo hiểu biết mới, đặc biệt ở điểm nóng.
- **Testing is context dependent:** vùng rủi ro của hệ thống tài chính khác ứng dụng nội dung; áp dụng theo tác động thực tế.
- **Absence-of-errors fallacy:** ít bug hoặc nhiều test pass không bảo đảm sản phẩm đáp ứng đúng nhu cầu người dùng.

Chúng bổ trợ cho nguyên tắc tập trung khiếm khuyết, không thay thế việc phân tích yêu cầu, verification, validation và đánh giá rủi ro.

## 13. Tình huống thực hành: chọn vùng điều tra trong một sprint

### Bối cảnh

Một nhóm có ngân sách **12 giờ kiểm thử chuyên sâu** trước phát hành. Hệ thống có bốn luồng. Dữ liệu dưới đây là **giả định trong 14 ngày**, số defect đã được xác nhận và khử trùng lặp:

| Luồng | Defect đã xác nhận | Phiên hợp lệ | Phiên thất bại do sự cố xác minh | Tác động cao đã biết |
|---|---:|---:|---:|---|
| Đặt hàng | 12 | 10.000 | 80 | Có, lỗi mất đơn. |
| Thanh toán | 7 | 6.000 | 36 | Có, nguy cơ thu trùng. |
| Tìm kiếm | 4 | 40.000 | 40 | Chủ yếu lỗi kết quả tìm kiếm, cần phân loại thêm. |
| Đổi ảnh đại diện | 2 | 4.000 | 12 | Chưa thấy mất dữ liệu, nhưng chưa kiểm kỹ quyền truy cập. |

### Nhiệm vụ

1. Tính tỷ trọng defect của hai luồng Đặt hàng và Thanh toán trên tổng defect.
2. Tính tỷ lệ phiên thất bại của bốn luồng; ghi **tử số và mẫu số**.
3. Chọn hoạt động kiểm thử cho tối đa 12 giờ và giải thích bằng cả mức tác động lẫn khoảng trống bằng chứng.
4. Nêu ít nhất **ba nguy cơ sai lệch** khi dùng bảng trên để kết luận điểm nóng.
5. Thiết kế một test case cho rủi ro thu trùng khi thanh toán và một hoạt động để **khám phá rủi ro còn ẩn** ở luồng ít báo lỗi.
6. Sau khi sửa, cần dữ liệu gì để kiểm chứng cải thiện không chỉ do giảm test hoặc tắt cảnh báo?

### Gợi ý đáp án

**Câu 1:** Tổng defect = 12 + 7 + 4 + 2 = **25**. Hai luồng đầu có 19/25 = **76%** số defect xác nhận. Tỷ lệ này không chứng minh đúng một quy luật 80/20; hai luồng là **50%** vùng trong bảng.

**Câu 2:**

| Luồng | Cách tính | Tỷ lệ |
|---|---|---:|
| Đặt hàng | 80/10.000 | **0,80%** |
| Thanh toán | 36/6.000 | **0,60%** |
| Tìm kiếm | 40/40.000 | **0,10%** |
| Đổi ảnh đại diện | 12/4.000 | **0,30%** |

**Câu 3 – một phương án tham khảo:**

| Hoạt động | Giờ dự kiến | Lý do |
|---|---:|---|
| Thiết kế/chạy test trạng thái đặt hàng khi timeout và retry | 4 | Mất đơn là rủi ro tác động cao; có nhiều defect đã xác nhận. |
| Integration/concurrency test thanh toán và đối soát sandbox | 4 | Phòng thu trùng và bất đồng trạng thái; cần kiểm hậu điều kiện. |
| Exploratory test phân quyền và đầu vào ảnh đại diện | 2 | Ít bug có thể do ít được kiểm; quyền truy cập có thể ảnh hưởng riêng tư. |
| Review dữ liệu test, regression và báo cáo rủi ro còn lại | 2 | Giảm false positive, xác nhận cải tiến và ghi phần chưa bao phủ. |
| **Tổng** | **12** | |

Đây là **lựa chọn giả định**, không phải lịch bắt buộc. Nếu tìm kiếm là nguồn doanh thu lớn hoặc ảnh đại diện có rủi ro xử lý file nguy hiểm, ưu tiên có thể thay đổi. Một số ràng buộc bảo mật phải được kiểm soát bất kể chi phí dự kiến.

**Câu 4 – ví dụ thiên lệch:**

- Mỗi luồng có lượng phiên và độ sâu kiểm thử khác nhau.
- Cùng một defect có thể tạo nhiều failure; dữ liệu có thể bị duplicate hoặc phân loại sai.
- Số phiên không phản ánh duy nhất người dùng hoặc giá trị giao dịch.
- Một luồng ít lỗi có thể thiếu telemetry.
- Defect thuộc Payment có thể biểu hiện ở Checkout, làm sai cách phân nhóm.
- Một phiên có thể chịu nhiều loại failure, cần định nghĩa cách đếm.

**Câu 5:** Dùng sandbox, tạo đơn và cùng mã nhận diện ý định thanh toán; mô phỏng mất phản hồi, gửi lại yêu cầu theo contract; kiểm **tối đa một khoản thu thành công**, trạng thái cuối, log và đối soát. Với vùng ảnh đại diện, thử người dùng A truy cập dữ liệu/ảnh của B hoặc upload đầu vào không hợp lệ trong phạm vi được phép; kiểm quyền và phản hồi an toàn.

**Câu 6:** Duy trì cùng định nghĩa failure, ghi lưu lượng/phiên bản/telemetry, kết quả regression, số sự cố có tác động cao, tính ổn định test và sự phân loại nguyên nhân. So sánh qua nhiều cửa sổ, xem có thay đổi traffic hoặc mức quan sát.

### Câu hỏi tự kiểm tra

1. Nguyên tắc defect clustering nói điều gì? “80/20” có phải định luật không?
2. Vì sao nhiều bug report hơn không nhất thiết nghĩa là module có xác suất defect cao hơn?
3. Khác nhau giữa **defect duy nhất**, **failure event** và **incident** là gì?
4. Muốn tính tỷ lệ thất bại của một hành trình, cần tử số và mẫu số gì?
5. Vì sao phải phân biệt **vùng biểu hiện** với **vùng nguyên nhân gốc**?
6. Một module không có ticket lỗi có chắc an toàn không? Cần thu thêm bằng chứng gì?
7. Sau khi phát hiện điểm nóng, ngoài tăng số test nên làm gì để giảm rủi ro lâu dài?
8. Vì sao số bug giảm ngay sau một đợt release chưa đủ chứng minh chất lượng tăng?
9. Nêu hai rủi ro có thể buộc ưu tiên kiểm thử dù lịch sử có rất ít lỗi.
10. Làm sao phân biệt test fail do sản phẩm với test fail do dữ liệu hoặc môi trường trong thống kê?

**Định hướng trả lời:** (1) Lỗi được phát hiện thường phân bố không đều; 80/20 chỉ là trực giác minh họa. (2) Do mức sử dụng, thay đổi và cường độ kiểm thử khác nhau. (3) Defect là khiếm khuyết, failure là lần hành vi sai, incident là sự kiện cần xử lý. (4) Số phiên thực hiện tác vụ thất bại do nguyên nhân đã định nghĩa / tổng phiên hợp lệ cùng cửa sổ. (5) Failure có thể xuất hiện ở một nơi và do nơi khác gây ra. (6) Không; cần thêm kiểm thử, review, telemetry và đánh giá rủi ro. (7) Phân tích nguyên nhân, review thiết kế, cải thiện kiểm soát và test hồi quy. (8) Có thể do giảm phát hiện, ít traffic hoặc thay cách báo cáo. (9) Lộ dữ liệu, thu trùng tiền, mất dữ liệu hay an toàn. (10) Triage oracle, input, fixture, môi trường và tái hiện độc lập.

## 14. Checklist khi dùng dữ liệu lỗi để ưu tiên kiểm thử

- [ ] Đã xác định **quyết định** cần hỗ trợ, cửa sổ quan sát và phiên bản?
- [ ] Đã phân biệt defect, report/ticket, failure event, incident và tác động người dùng?
- [ ] Đã khử duplicate, phân loại test/data/environment issue và đánh dấu nguyên nhân chưa rõ?
- [ ] Đã thống nhất **cách chia vùng** và tách nơi biểu hiện khỏi nơi nguyên nhân?
- [ ] Đã xem mức sử dụng, thay đổi mã, khối lượng kiểm thử và chất lượng telemetry?
- [ ] Mỗi tỷ lệ có tử số, mẫu số, thời gian đo và định nghĩa hợp lệ?
- [ ] Đã đánh giá severity, số người/đơn bị ảnh hưởng và nghĩa vụ bắt buộc?
- [ ] Đã lưu bằng chứng test, log/trace, incident và bug report có thể truy vết?
- [ ] Các “điểm nóng” đã được xem như giả thuyết để **kiểm chứng**?
- [ ] Đã phân bổ kiểm thử cho cả vùng ít lỗi nhưng rủi ro cao hoặc chưa được quan sát?
- [ ] Sau khi sửa, đã bổ sung regression, giám sát và đánh giá nguyên nhân gốc?
- [ ] Đã xác định cách đo hiệu quả trước/sau và những biến gây nhiễu?
- [ ] Đã ghi những rủi ro còn lại và giới hạn của dữ liệu khi quyết định phát hành?

---

**Ghi nhớ:** **Khiếm khuyết có thể tập trung ở một số vùng, nhưng dữ liệu lỗi luôn phụ thuộc khả năng phát hiện.** Đếm defect đã xác nhận để tìm cụm, đo failure theo mẫu số hợp lý để hiểu tác động, dùng severity và bối cảnh để đánh giá rủi ro, rồi kiểm tra giả thuyết bằng test có mục đích. Nguyên tắc này giúp tập trung công sức vào nơi có khả năng tạo giá trị cao, đồng thời vẫn giữ sự chú ý đối với các vùng chưa có bằng chứng và những rủi ro hiếm nhưng nghiêm trọng.
