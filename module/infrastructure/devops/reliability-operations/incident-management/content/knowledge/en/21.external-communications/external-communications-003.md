# Viết cập nhật tập trung vào ảnh hưởng đối với người dùng

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

1. Giải thích **cập nhật sự cố theo tác động người dùng** (*user-impact-first incident update*) và vì sao bản tin bên ngoài không nên mở đầu bằng chi tiết hạ tầng, tên máy chủ hoặc giả thuyết kỹ thuật.
2. Chuyển bằng chứng từ Incident Commander (IC), Operations, Investigation, Customer Support và hệ thống quan sát thành **mô tả dễ hiểu về hành trình bị gián đoạn**, vùng/nhóm bị ảnh hưởng, mức độ chắc chắn và diễn biến.
3. Viết bản cập nhật có đủ **điều gì xảy ra – ai có thể chịu ảnh hưởng – trạng thái xử lý – người dùng nên làm gì – điều còn chưa biết – mốc thông tin tiếp theo**, không biến giả thuyết thành sự thật.
4. Phân biệt **request error rate**, tỷ lệ giao dịch không thành công, số người dùng duy nhất, số tenant và phản ánh từ hỗ trợ khách hàng; chỉ dùng số liệu có mẫu số, cửa sổ và phạm vi được xác minh.
5. Soạn thông điệp theo từng giai đoạn: **ban đầu, đang điều tra, đang giảm ảnh hưởng, đã cải thiện nhưng còn xác minh, phục hồi từng phần, khôi phục và tái phát**.
6. Đưa ra hướng dẫn thao tác **có ích và an toàn** trong các trường hợp đăng nhập lỗi, thanh toán timeout, callback trễ và dữ liệu chưa đối soát; biết khi nào **không** đưa hướng dẫn retry.
7. Biên tập bản tin dễ đọc, tránh biệt ngữ, nói rõ mức bất định, sử dụng giờ/múi giờ chính xác, phù hợp người dùng có nhu cầu tiếp cận và nhóm nhận ở nhiều vùng.
8. Kiểm tra approval, nội dung đã phát, mốc cập nhật, điều kiện sửa sai và bằng chứng phục hồi; dùng checklist, tình huống mô phỏng và bài tập để luyện kỹ năng.

Bài thuộc chương **Truyền thông bên ngoài** của module **DEVOPS_INCIDENT_MANAGEMENT**. Mục tiêu chung của module là xây dựng năng lực quản lý sự cố từ phát hiện, phân cấp mức ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu và xác nhận khôi phục; truyền thông khẩn cấp, viết postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Trọng tâm bài này là **nội dung thông báo nhìn từ trải nghiệm của người dùng**, không phải cách thiết lập danh sách người nhận hoặc ma trận phê duyệt chi tiết.

> **Nguyên tắc:** Người đọc cần biết **dịch vụ nào họ đang dùng bị ảnh hưởng thế nào và họ nên kỳ vọng điều gì tiếp theo**. Một bản tin hữu ích không cần nêu root cause chưa xác minh, nhưng phải tránh khẳng định quá mức về mức ảnh hưởng, khả năng thao tác an toàn hoặc thời điểm khôi phục.

Các mã incident, số liệu và thời điểm trong bài là **ví dụ giả định để học**; không phải bằng chứng sự cố thực tế, nghĩa vụ pháp lý hay ngưỡng severity/cadence áp dụng cho mọi tổ chức. Quy trình công bố, quyền duyệt và nghĩa vụ thông báo thực tế cần tuân thủ chính sách, hợp đồng và quy định liên quan.

---

## 1. Người dùng hỏi điều gì khi dịch vụ gặp sự cố?

Một người dùng mua hàng không thường hỏi “connection pool có bị saturation không?”. Họ hỏi:

- Tôi có **thanh toán/đặt hàng thành công** không?
- Tôi có cần **thử lại** hoặc sẽ bị tính tiền hai lần?
- Có phải **tài khoản của tôi có vấn đề** không?
- Hành động đã thực hiện có **được lưu lại** hay không?
- Tình trạng này chỉ xảy ra với tôi, hay với một phần dịch vụ?
- Có **cách khác để tiếp tục** công việc không?
- Khi nào tôi sẽ được **biết thêm**? Tôi cần liên hệ ở đâu?
- Nếu tình trạng đã cải thiện, tôi có thể tin rằng **toàn bộ quy trình** hoạt động lại không?

Một bản tin bên ngoài cần trả lời các câu hỏi như vậy **trong giới hạn bằng chứng hiện có**. Các kỹ sư vẫn cần chi tiết về route, queue, database hoặc rollout để khắc phục; nhưng những thông tin đó là **đầu vào**, không nhất thiết là **ngôn ngữ đầu ra**.

### 1.1. Truyền thông không chỉ là thông báo “có incident”

Một thông điệp có thể:

- Giúp người dùng nhận diện **triệu chứng**: trang thanh toán báo lỗi, đăng nhập chậm, báo cáo chưa cập nhật.
- Giảm hành động gây hại: không thao tác retry nhiều lần khi trạng thái giao dịch chưa chắc chắn.
- Hướng người dùng tới **kênh hỗ trợ và cách kiểm tra được duyệt**.
- Giảm lo lắng do thiếu thông tin bằng **mốc cập nhật tiếp theo đáng tin**.
- Giúp bộ phận hỗ trợ/đối tác đưa ra hướng dẫn nhất quán.
- Duy trì niềm tin khi đội ngũ **thừa nhận điều chưa biết** và cập nhật có chứng cứ.

Đồng thời, thông điệp sai có thể làm sự cố nặng hơn. Ví dụ “Tất cả thanh toán timeout đều thất bại, hãy thử lại” có thể gây lặp giao dịch nếu backend đã ghi nhận một phần yêu cầu.

### 1.2. Năm câu hỏi cần trả lời trong phần đầu

| Câu hỏi của người đọc | Thành phần thông điệp | Ví dụ đúng phạm vi |
| --- | --- | --- |
| **Điều gì không hoạt động?** | Hành trình/chức năng | “Một số yêu cầu hoàn tất thanh toán gặp lỗi.” |
| **Ai ở đâu có thể gặp?** | Scope người dùng/vùng/nền tảng | “Tình trạng đang được ghi nhận tại một phần luồng Checkout ở APAC.” |
| **Đang xử lý đến đâu?** | Trạng thái có chứng cứ | “Đội ngũ đang giảm ảnh hưởng và kiểm tra giao dịch.” |
| **Tôi nên làm gì?** | Hướng dẫn an toàn đã được duyệt | “Kiểm tra trạng thái đơn trong tài khoản hoặc liên hệ hỗ trợ nếu chưa rõ kết quả.” |
| **Khi nào biết thêm?** | Kênh + lần cập nhật tiếp | “Chúng tôi sẽ cập nhật tình hình tiếp theo lúc 10:30 ICT.” |

Không phải mọi bản phải có đủ năm câu ở độ dài như nhau. Một banner ngắn có thể liên kết tới trang trạng thái đầy đủ; một thư gửi đối tác cần thêm thông tin tích hợp và đầu mối.

### 1.3. Tập trung vào người dùng khác với hạ thấp sự nghiêm trọng

Một sự cố vừa nghiêm trọng vừa chỉ có tác động **chưa xác định chính xác**. Hãy viết “chúng tôi đang xác minh phạm vi” thay vì tự khẳng định “chỉ ảnh hưởng rất ít khách hàng”. Ngược lại, không gọi “toàn bộ hệ thống ngừng hoạt động” chỉ vì một thành phần phụ bị lỗi nếu hành trình của phần lớn người dùng vẫn hoạt động.

**Trung thực về tác động và bất định** quan trọng hơn tạo cảm giác chắc chắn.

## 2. Biến dữ kiện kỹ thuật thành bức tranh trải nghiệm

Đội điều phối cần lập cầu nối giữa **triệu chứng hạ tầng** và **hành trình nghiệp vụ**.

### 2.1. Bản đồ kỹ thuật → khả năng thực hiện của người dùng

| Tín hiệu kỹ thuật | Hành trình cần kiểm tra | Cách diễn đạt cho người dùng nếu xác minh được |
| --- | --- | --- |
| Gateway 5xx tăng ở `POST /checkout` | Đặt hàng/thanh toán từ web hoặc mobile | “Một số lượt hoàn tất thanh toán đang thất bại.” |
| Auth token validation timeout | Đăng nhập, làm mới phiên, truy cập tài khoản | “Một số người dùng có thể gặp lỗi khi đăng nhập.” |
| Callback queue lag tăng | Trạng thái đơn/tích hợp đối tác nhận chậm | “Một số cập nhật trạng thái đơn hàng có thể đến trễ.” |
| Replication lag ở một read replica | Xem báo cáo, tra cứu số liệu gần thời gian thực | “Thông tin trong một số báo cáo có thể cập nhật chậm.” |
| Search cluster latency tăng | Tìm kiếm, lọc kết quả | “Kết quả tìm kiếm có thể tải chậm hoặc không đầy đủ.” |
| Region-specific API errors | Hành trình qua vùng/route đó | “Một phần người dùng tại khu vực được chỉ định đang gặp gián đoạn.” |
| Background export job delayed | Tạo và nhận tệp export | “Tác vụ xuất dữ liệu có thể hoàn tất muộn hơn bình thường.” |
| CDN image fetch errors | Tải ảnh/nội dung trên giao diện | “Một số hình ảnh có thể không hiển thị.” |

Đây là **ánh xạ ứng viên**, không phải kết luận tự động. Ví dụ Auth token timeout có thể chỉ ảnh hưởng một loại client hoặc luồng làm mới phiên. Chỉ đưa phạm vi rộng vào thông báo khi evidence đủ hỗ trợ.

### 2.2. Định nghĩa hành trình trước khi định lượng

Với Checkout, luồng có thể gồm:

```text
Người dùng nhấn "Thanh toán"
    -> Ứng dụng gửi yêu cầu
    -> Checkout API xác nhận dữ liệu
    -> Payments ghi nhận giao dịch
    -> Trả trạng thái thành công/thất bại
    -> Đơn hàng và callback cập nhật
    -> Người dùng nhìn thấy kết quả cuối
```

HTTP 200 ở một API **không tự chứng minh** toàn bộ hành trình đã hoàn tất. Một request timeout có thể xảy ra **sau khi backend đã commit**, tạo khác biệt giữa “giao diện báo lỗi” và “giao dịch thực tế”.

Khi viết, chọn **điểm trong hành trình mà người đọc trải nghiệm** và rủi ro của thông tin sai. Không bắt đầu bằng chi tiết connection pool khi người dùng cần quyết định có thao tác lại hay không.

### 2.3. Sơ đồ chuyển đổi dữ kiện thành thông tin bên ngoài

```mermaid
flowchart TD
    A["Observability, synthetic, CS, business events"] --> B["Workstream owners xác minh scope, window và confidence"]
    B --> C["Incident Commander: impact/state chính thức, ưu tiên"]
    C --> D["Communications Lead tạo impact brief"]
    D --> E["Writer chuyển kỹ thuật thành trải nghiệm người dùng"]
    E --> F{"Claim, hành động, audience có đủ bằng chứng và quyền?"}
    F -- "Chưa" --> G["Bỏ claim, đánh dấu UNKNOWN hoặc hỏi đúng owner"]
    G --> E
    F -- "Có" --> H["Review/approval theo policy"]
    H --> I{"Có event mới làm nội dung stale?"}
    I -- "Có" --> D
    I -- "Không" --> J["Phát đúng bản, kênh và nhóm đã duyệt"]
    J --> K["Theo dõi delivery, phản hồi, scope và mốc cập nhật"]
    K --> D
```

IC điều phối trạng thái và thông tin có thẩm quyền nhưng **không mặc nhiên có quyền công bố mọi nội dung**, đặc biệt về dữ liệu cá nhân, an ninh hay hợp đồng. Người soạn, người kiểm chứng và người có quyền phê duyệt là những vai trò cần được xác định theo quy trình thực tế.

## 3. Phân biệt tác động đã xác nhận, có thể xảy ra và chưa biết

Câu “người dùng bị lỗi” cần có phạm vi và độ tin cậy, nhất là khi phát cho một đối tượng rộng.

### 3.1. Năm nhãn hữu ích

| Nhãn nội bộ | Nghĩa | Ngôn ngữ bên ngoài có thể sử dụng |
| --- | --- | --- |
| **CONFIRMED** | Đã quan sát và kiểm chứng trong phạm vi/cửa sổ cụ thể | “Chúng tôi ghi nhận lỗi khi một số người dùng …” |
| **ESTIMATED** | Ước lượng theo phương pháp xác định, có giới hạn | “Theo dữ liệu hiện có, khoảng …; con số có thể được cập nhật.” |
| **POTENTIAL** | Nhóm/luồng thuộc vùng có nguy cơ nhưng chưa xác minh đủ | “Một số yêu cầu có thể chịu ảnh hưởng …” |
| **UNKNOWN** | Không có đủ bằng chứng để kết luận | “Chúng tôi đang tiếp tục xác định phạm vi ảnh hưởng.” |
| **CONFLICTING** | Các nguồn mâu thuẫn hoặc đo các tầng khác nhau | “Một số chỉ số cải thiện, nhưng quá trình xác minh trải nghiệm vẫn tiếp tục.” |

Không cần hiển thị các nhãn kỹ thuật nguyên văn cho người dùng. Chúng giúp người soạn chọn **động từ và mức chắc chắn** phù hợp.

### 3.2. “Không quan sát thấy” khác “không bị ảnh hưởng”

Nếu monitoring EU không ghi nhận lỗi trong một mẫu nhỏ, không nên phát “EU hoàn toàn không bị ảnh hưởng”. Có thể nói nội bộ: “Chưa thấy lỗi cùng dạng trong phạm vi quan sát EU; đang đánh giá độ bao phủ”. Với kênh bên ngoài, chỉ công bố điều thật sự hữu ích, tránh mở rộng phủ định.

### 3.3. Khi bằng chứng mâu thuẫn

Ví dụ:

- Gateway Checkout 5xx đã giảm từ 18% xuống 4% **theo request metrics**.
- Synthetic Checkout tại Singapore vẫn thất bại 2/5 lần trong mẫu gần nhất.
- Payments backlog chưa đối soát.

Kết luận phù hợp: **một phần chỉ số kỹ thuật đang cải thiện, hành trình Checkout chưa được xác nhận khôi phục toàn bộ**.

Không lấy trung bình ba loại số liệu hoặc chọn chart xanh nhất để viết “đã ổn”.

## 4. Định lượng tác động mà không gây hiểu nhầm

Con số khiến bản tin cụ thể hơn nhưng cũng dễ gây mất niềm tin nếu sai đơn vị.

### 4.1. Những mẫu số phải tách

| Chỉ số | Đơn vị thực tế | Không thể suy trực tiếp |
| --- | --- | --- |
| Error rate của API | Request hoặc attempt | Tỷ lệ người dùng duy nhất bị ảnh hưởng. |
| Số login attempts lỗi | Lượt đăng nhập | Số tài khoản khác nhau gặp lỗi. |
| Số giao dịch timeout | Lượt gọi API | Số giao dịch thất bại cuối cùng. |
| Số đơn bị xử lý chậm | Order IDs theo điều kiện lọc | Số merchant hoặc người mua duy nhất. |
| Tenant có ít nhất một request lỗi | Tenant IDs | Mọi người dùng trong tenant đều bị ảnh hưởng. |
| CS ticket count | Yêu cầu hỗ trợ | Quy mô toàn bộ user base. |
| Synthetic success rate | Lượt test với cấu hình cụ thể | Tỷ lệ thành công của khách hàng thật. |
| Queue lag | Độ tuổi/chậm trễ của message | Số người chưa được phục vụ hoặc mất dữ liệu. |

Ví dụ nguồn quan sát có **18% request Checkout lỗi** trong một cửa sổ. Không được viết “18% khách hàng không thể thanh toán” nếu chưa xác định unique users, retries, traffic mix và scope.

### 4.2. Khi nào nên nêu phần trăm?

Chỉ cân nhắc nếu:

- Đơn vị và mẫu số **đúng với điều người đọc cần hiểu**.
- Phạm vi và cửa sổ đo đã xác nhận.
- Con số có đủ độ tin cậy, không phải một mẫu quá nhỏ.
- Không tiết lộ dữ liệu hoặc thông tin khách hàng khác.
- Người có quyền công bố đã duyệt mức chi tiết đó.
- Con số không khiến người dùng hiểu lầm rằng những request thành công **không có vấn đề dữ liệu**.

Nếu chưa đáp ứng, dùng ngôn ngữ như “một số người dùng”, “một phần yêu cầu”, “tại một số khu vực” với **ngữ cảnh cụ thể đã xác minh**, thay vì bịa tỷ lệ.

### 4.3. Từ kỹ thuật sang câu có ích

```text
DỮ KIỆN NỘI BỘ:
Gateway route A ở APAC có 18% POST /checkout trả 5xx,
trong cửa sổ 02:10–02:15 UTC; số unique buyers chưa xác minh.

CÂU BÊN NGOÀI ĐỀ XUẤT:
"Chúng tôi đang ghi nhận gián đoạn ảnh hưởng đến một số lượt
hoàn tất thanh toán tại khu vực APAC."

CHƯA ĐƯỢC NÓI:
"18% người mua đã bị lỗi" hoặc "mọi thanh toán qua APAC đều thất bại".
```

Tùy kênh, có thể nêu chi tiết “Checkout” hoặc tên chức năng mà người đọc nhìn thấy. Một merchant API partner có thể cần endpoint tương ứng, nhưng trang dành cho người mua không cần mã HTTP.

## 5. Công thức viết thông điệp “Impact – Status – Guidance – Next”

Một cấu trúc gọn giúp viết nhanh nhưng đủ thông tin có ích.

### 5.1. Bốn thành phần cốt lõi

**IMPACT:** Ai có thể gặp chuyện gì, khi sử dụng chức năng nào, ở đâu hoặc trong khoảng nào?

**STATUS:** Đội ngũ đã xác minh điều gì và đang ở trạng thái điều tra, giảm ảnh hưởng, xác minh hay khôi phục?

**GUIDANCE:** Người nhận có nên thực hiện hành động nào không? Hướng dẫn đó đã được kiểm chứng **an toàn, áp dụng đúng người** chưa?

**NEXT:** Khi nào/kênh nào có bản cập nhật tiếp theo hoặc người nhận liên hệ hỗ trợ ra sao?

Một thành phần phụ là **UNCERTAINTY**: những gì chưa biết nhưng liên quan tới quyết định của người dùng.

### 5.2. Mẫu khung nội dung

```text
[TEMPLATE — CHƯA PHÊ DUYỆT]
Chúng tôi đang ghi nhận <triệu chứng người dùng gặp> khi <chức năng>
tại <phạm vi được xác minh> kể từ khoảng <mốc đã được kiểm chứng nếu có>.
Đội ngũ đang <hành động/trạng thái đã xác nhận>, đồng thời
<điều quan trọng đang kiểm tra>.
<Nếu có, hướng dẫn an toàn đã được duyệt cho đúng nhóm nhận>.
Chúng tôi sẽ cập nhật tiếp vào <thời điểm + múi giờ> tại <kênh>.
```

Mẫu trên là cấu trúc biên tập, **không phải thông báo đã được phê duyệt**. Nếu chưa có bằng chứng thời điểm bắt đầu, có thể nêu “chúng tôi ghi nhận từ…” thay vì “sự cố bắt đầu lúc…”.

### 5.3. Giọng điệu

Nên:

- **Rõ và cụ thể:** “đăng nhập”, “hoàn tất đơn hàng”, “tải báo cáo”.
- **Có trách nhiệm:** “chúng tôi đang kiểm tra”, “chúng tôi sẽ cập nhật”.
- **Cân đối bất định:** “chưa xác nhận tất cả giao dịch”, “phạm vi đang được xác minh”.
- **Tôn trọng thời gian:** không lặp lời xin lỗi dài thay cho thông tin mới.
- **Không gây hoảng loạn:** tránh “tất cả dữ liệu có thể mất” nếu chưa có evidence.
- **Không tự quảng bá:** incident update không phải lúc để khoe công nghệ hay tính năng.

Có thể bày tỏ lời xin lỗi ngắn phù hợp ngữ cảnh, nhưng không dùng những câu như “chúng tôi biết chính xác cảm giác của bạn” thay cho sự thật đang được xác minh.

## 6. Các trạng thái nội dung trong vòng đời sự cố

Không phải mọi lần cập nhật đều là “đang điều tra”. Khi trạng thái thật thay đổi, nội dung phải đổi **theo việc người dùng trải nghiệm**.

### 6.1. Ban đầu: ghi nhận ảnh hưởng

Mục tiêu: xác nhận đội ngũ đã biết hiện tượng và hướng theo dõi, không cần root cause hoàn chỉnh.

```text
[INITIAL UPDATE — BẢN NHÁP]
Chúng tôi đang điều tra tình trạng một số người dùng tại APAC
gặp lỗi khi hoàn tất thanh toán. Chúng tôi đang xác định phạm vi
ảnh hưởng và kiểm tra trạng thái các giao dịch có kết quả chưa rõ.
Chúng tôi sẽ cập nhật tại trang trạng thái vào 09:40 ICT.
```

**Không suy:** “Sự cố chỉ ảnh hưởng APAC” nếu đội mới có bằng chứng APAC và chưa đủ quan sát ở vùng khác.

### 6.2. Đang điều tra: nêu điều đã biết thêm

Mục tiêu: thay “chúng tôi vẫn điều tra” bằng **delta có ý nghĩa** nếu có, nhưng không biến progress kỹ thuật thành lời hứa.

```text
[INVESTIGATING UPDATE — BẢN NHÁP]
Chúng tôi đã xác nhận gián đoạn chủ yếu xảy ra trong quá trình
hoàn tất thanh toán tại một phần hệ thống APAC. Nhóm đang kiểm tra
vì sao một số yêu cầu không trả về kết quả rõ ràng cho người dùng.
Chưa có thời điểm khôi phục được xác nhận; bản cập nhật tiếp theo
sẽ được đăng vào 09:55 ICT.
```

Nếu chưa có phát hiện mới đáng kể, có thể cập nhật **tình trạng không đổi, điều đang làm và mốc tiếp**. Không bịa tiến triển để bản tin “đỡ trùng”.

### 6.3. Đang giảm ảnh hưởng: nói điều đã làm thực tế

Mục tiêu: phân biệt **đang chuẩn bị**, **đã được phê duyệt**, **đã triển khai** và **đã có bằng chứng cải thiện**.

```text
[MITIGATION UPDATE — BẢN NHÁP]
Đội ngũ đã triển khai một biện pháp nhằm giảm lỗi khi hoàn tất
thanh toán tại APAC. Một số chỉ số đang cải thiện, nhưng chúng tôi
vẫn kiểm tra trải nghiệm thanh toán và tình trạng các giao dịch
chưa có kết quả rõ ràng. Chúng tôi sẽ cập nhật tiếp vào 10:10 ICT.
```

**Không nói “đã giảm lỗi”** nếu action mới chỉ được duyệt, chưa triển khai hoặc metric chưa xác minh. Với kênh khách hàng phổ thông, không cần nói “traffic shift 20% sang pool B”.

### 6.4. Cải thiện nhưng còn xác minh: tránh công bố sớm

Đây là thời điểm dễ sai: dashboard đã xanh hơn, nhưng một số nhóm vẫn gặp lỗi hoặc queue còn backlog.

```text
[VERIFYING UPDATE — BẢN NHÁP]
Khả năng hoàn tất thanh toán đã cải thiện trong các phép kiểm tra
gần đây tại một phần APAC. Chúng tôi vẫn đang xác minh một số trường
hợp có kết quả giao dịch chưa rõ và theo dõi tính ổn định của dịch vụ.
Hiện chúng tôi chưa xác nhận toàn bộ chức năng đã phục hồi.
Bản cập nhật tiếp theo: 10:25 ICT.
```

Cách diễn đạt này giữ **tính trung thực** mà vẫn cho người đọc biết có tiến triển.

### 6.5. Khôi phục: chỉ khi có điều kiện rõ

Thông báo khôi phục cần dựa trên **hành trình, dữ liệu liên quan và cửa sổ ổn định theo runbook**, người có quyền đã xác nhận.

```text
[RECOVERY UPDATE — BẢN NHÁP]
Chúng tôi đã xác minh chức năng hoàn tất thanh toán tại APAC
hoạt động trở lại trong phạm vi kiểm tra hiện tại. Các yêu cầu
phát sinh trong thời gian gián đoạn đang được đối soát theo quy trình.
Nếu bạn vẫn gặp vấn đề với một đơn hàng cụ thể, vui lòng liên hệ
<kênh hỗ trợ được duyệt> để kiểm tra trạng thái.
```

Mẫu này phải sửa tùy bằng chứng. Nếu **backlog hoặc tính toàn vẹn dữ liệu còn mở**, không dùng “toàn bộ giao dịch đã hoàn tất bình thường”. Có thể dùng **phục hồi một phần** theo segment và tiếp tục thông tin đối soát riêng.

### 6.6. Tái phát hoặc mở rộng phạm vi

Nếu một sự cố đang được xác minh bỗng lỗi trở lại, cập nhật phải nêu **tình trạng hiện hành**, không tiếp tục gửi bản theo trạng thái cũ.

```text
[RECURRENCE UPDATE — BẢN NHÁP]
Sau giai đoạn cải thiện trước đó, chúng tôi tiếp tục ghi nhận
lỗi khi một số người dùng hoàn tất thanh toán tại APAC.
Nhóm đang đánh giá lại biện pháp xử lý và sẽ cập nhật tiếp
vào <mốc đã công bố>. Những giao dịch có kết quả chưa rõ
vẫn được kiểm tra theo quy trình hỗ trợ.
```

Nếu mức ảnh hưởng mới khác trước, thêm scope và thời gian có bằng chứng, không chỉ viết “sự cố vẫn tiếp diễn” khiến người đọc không hiểu tái phát có ý nghĩa gì.

## 7. Viết về điều chưa chắc chắn mà không làm mất niềm tin

Trong Incident Management, **biết mình chưa biết gì** là thông tin cần thiết.

### 7.1. Năm cách diễn đạt bất định có ích

| Tình huống | Câu phù hợp | Câu nên tránh |
| --- | --- | --- |
| Chưa biết root cause | “Chúng tôi đang điều tra nguyên nhân.” | “Nguyên nhân chắc chắn do bản cập nhật mới” khi chưa xác minh. |
| Chưa biết số người dùng | “Phạm vi người dùng chịu ảnh hưởng đang được xác định.” | “Chỉ vài khách hàng gặp lỗi” khi telemetry thiếu. |
| Chưa biết trạng thái transaction | “Chúng tôi đang kiểm tra các giao dịch có kết quả chưa rõ.” | “Tất cả yêu cầu timeout đều thất bại.” |
| Chưa biết thời điểm hồi phục | “Hiện chưa có ETA đáng tin cậy; chúng tôi sẽ cập nhật vào…” | “Dịch vụ sẽ trở lại sau 15 phút” theo cảm tính. |
| Metrics đã cải thiện, synthetic chưa đạt | “Một số chỉ số cải thiện, chúng tôi tiếp tục kiểm tra toàn bộ hành trình.” | “Hệ thống đã ổn định hoàn toàn.” |

### 7.2. Bất định cần gắn với việc đang làm

Câu “chúng tôi chưa biết” trở nên hữu ích hơn khi nêu **điều gì đang kiểm tra và lần cập nhật tiếp**:

```text
Chúng tôi chưa thể xác nhận trạng thái cuối cùng của tất cả
giao dịch gặp timeout. Nhóm đang đối soát các yêu cầu liên quan;
chúng tôi sẽ cung cấp thông tin cập nhật tại <kênh> vào <thời điểm>.
```

Không nên tiết lộ chi tiết log hoặc điều tra hạn chế quyền chỉ để chứng minh đội đang làm việc.

### 7.3. Không giả vờ có ETA

**ETA khôi phục** chỉ nên công bố khi có căn cứ, mức tin cậy và quyền phê duyệt theo policy. Một thay đổi đang triển khai “dự kiến kết thúc 10:00” không có nghĩa người dùng có thể sử dụng dịch vụ lúc 10:00.

Tách:

- **Next update time:** thời điểm tiếp theo sẽ thông tin, có owner cam kết.
- **Mitigation checkpoint:** mốc đội kỹ thuật đánh giá một hành động.
- **Recovery ETA:** dự đoán khi điều kiện khôi phục đạt, chỉ công bố nếu đủ căn cứ và được duyệt.

Nếu không có ETA, **đừng thay bằng ngày giờ tùy ý**. Hãy giữ lời hứa về bản tin tiếp.

## 8. Hướng dẫn người dùng hành động an toàn

Một bản tin chỉ nói tình trạng có thể đủ trong vài incident. Nhưng nếu người nhận có nguy cơ **tự gây hậu quả** vì hiểu sai kết quả, cần cân nhắc hướng dẫn đã được kiểm chứng.

### 8.1. Khi nào hướng dẫn thao tác là phần trọng yếu?

- Thanh toán timeout, người dùng không biết có bị trừ tiền.
- Tạo đơn thành công phía backend nhưng giao diện báo lỗi.
- Upload/export có thể còn chạy và retry tạo tệp trùng.
- Đối tác API/webhook có cơ chế replay hoặc backfill.
- Đăng nhập lỗi, người dùng thử đổi mật khẩu liên tục khi không cần.
- Dữ liệu báo cáo stale khiến doanh nghiệp đưa ra quyết định từ số cũ.
- Tính năng một phần vẫn hoạt động qua lối thay thế đã được kiểm tra.

Hướng dẫn **phải an toàn cho đúng nhóm, phiên bản, vùng và trạng thái**, không viết theo trực giác.

### 8.2. Ma trận hướng dẫn an toàn tham khảo

| Tình huống | Điều cần kiểm chứng trước | Nội dung có thể cân nhắc sau khi duyệt |
| --- | --- | --- |
| **Checkout timeout** | Có thể backend đã commit không? Nguồn kiểm tra trạng thái đơn có chính xác không? | Hướng dẫn tra trạng thái đơn/giao dịch qua kênh chính thức trước khi thử lại. |
| **API retry** | Có idempotency key, retry semantics và cơ chế tránh duplicate không? | Nhắc đối tác áp dụng quy tắc retry đã thỏa thuận, không chạy replay thủ công khi chưa đủ điều kiện. |
| **Login thất bại** | Có phải do xác thực hệ thống, không phải credential của người dùng? | Dùng kênh status/hỗ trợ; tránh tự đưa lời khuyên đổi mật khẩu nếu không có căn cứ. |
| **Báo cáo chậm** | Dữ liệu đang bị trễ hay sai? Có timestamp hiển thị đáng tin không? | Nêu báo cáo có thể chưa phản ánh dữ liệu mới nhất; hướng dẫn kiểm tra cập nhật sau. |
| **Webhook backlog** | Event được bảo toàn? Xác định event nào delayed/duplicated? | Đối tác theo dõi queue/status và phối hợp đối soát qua kênh kỹ thuật. |
| **Upload/export timeout** | Job server còn chạy? Retry có tạo tác vụ trùng? | Kiểm tra lịch sử tác vụ trước khi tạo lại nếu chức năng này đã được xác minh an toàn. |

Không tự phát hướng dẫn “retry”, “xóa cache”, “đăng xuất”, “khởi động lại ứng dụng” như câu mặc định. Một thao tác tưởng vô hại có thể làm người dùng mất trạng thái chưa lưu hoặc gây tải lên hệ thống.

### 8.3. Tách hướng dẫn “người dùng có thể làm” và “đội ngũ đang làm”

```text
[PHÂN BIỆT]
Đội ngũ đang làm:
"Chúng tôi đang đối soát các giao dịch có kết quả chưa rõ."

Người dùng có thể làm (chỉ khi đã được duyệt):
"Vui lòng kiểm tra trạng thái đơn hàng trong tài khoản trước khi
thực hiện một thanh toán mới; nếu trạng thái chưa rõ, liên hệ hỗ trợ
qua <kênh> và cung cấp mã đơn theo cách được bảo vệ."

Không viết:
"Nhóm kỹ thuật đã rollback DB nên bạn hãy thử thanh toán liên tục."
```

Không yêu cầu người dùng gửi thông tin thẻ, mật khẩu, token hoặc dữ liệu nhạy cảm trên kênh công khai.

## 9. Điều chỉnh độ chi tiết theo người đọc và kênh

**Cùng một tình trạng**, nhưng người dùng cuối, quản trị viên tenant, merchant và đối tác API cần biết những điều khác nhau.

### 9.1. Nội dung ưu tiên theo đối tượng

| Người đọc | Quan tâm | Nên ưu tiên |
| --- | --- | --- |
| **Người dùng cuối** | Tôi có thực hiện được việc cần làm không? | Triệu chứng dễ nhận, kênh hỗ trợ, hướng dẫn an toàn, mốc tiếp. |
| **Admin doanh nghiệp/tenant** | Nhân viên của tôi bị ảnh hưởng ra sao? Có workaround? | Sản phẩm/vùng/tenant đã xác minh, thay đổi thực tế, bước hỗ trợ nội bộ. |
| **Merchant** | Đơn hàng/giao dịch có cần đối soát? | Trạng thái nghiệp vụ, backlog, hành động tránh ghi trùng, đầu mối xử lý. |
| **Đối tác API/webhook** | Endpoint/callback nào chậm? Có nên retry/replay? | Interface/scope phiên bản, semantics đã duyệt, nguồn dữ liệu và kênh technical liaison. |
| **Người đăng ký status page** | Dịch vụ/component đang vận hành thế nào? | Scope dịch vụ, trạng thái tiến độ, thay đổi đáng kể và lần update tiếp. |
| **Đối tác có hợp đồng riêng** | Nghĩa vụ hỗ trợ và khả năng giảm thiệt hại | Thông tin phù hợp hợp đồng, đầu mối/nhịp riêng đã duyệt. |

Để quyết định **ai phải nhận**, dùng audience plan và nghĩa vụ theo policy. Bài này tập trung **biên tập đúng nhu cầu** cho nhóm đã được lựa chọn, không tự dùng một bản rộng để thay thông báo riêng bắt buộc.

### 9.2. Nội dung nhiều lớp theo kênh

Một banner ngắn có thể nói:

```text
Một số yêu cầu thanh toán tại APAC đang gặp gián đoạn.
Chúng tôi đang xử lý. Xem cập nhật và hướng dẫn tại <status-link>.
```

Trang trạng thái chi tiết hơn:

```text
Checkout tại APAC đang bị ảnh hưởng một phần.
Chúng tôi đang kiểm tra các giao dịch chưa có kết quả rõ ràng
và tiếp tục giảm tác động. Chưa có ETA khôi phục xác nhận.
Bản cập nhật tiếp theo: <timestamp có múi giờ>.
```

Email merchant có thể thêm thông tin cần đối soát **nhưng phải thuộc dữ liệu và phạm vi được phép chia sẻ cho merchant đó**. Không paste mã tenant khác, log riêng, internal incident chat hoặc danh sách liên hệ rộng.

### 9.3. Độ dài theo việc người dùng cần làm

Một status page update ngắn thường hiệu quả nếu chỉ có tình trạng và next update. Một thông báo kỹ thuật cho đối tác phải đủ rõ tránh retry sai, có link tới hướng dẫn được duyệt. **Ngắn không đồng nghĩa thiếu**; dài không đồng nghĩa chính xác.

## 10. Ngôn ngữ dễ hiểu, khả năng tiếp cận và bản địa hóa

Một bản tin chuẩn cần dễ đọc **trong điều kiện người dùng đang căng thẳng, đọc trên điện thoại hoặc sử dụng công nghệ hỗ trợ**.

### 10.1. Biên tập plain language

- Đặt **vấn đề người dùng thấy** ở câu đầu.
- Dùng câu ngắn, chủ ngữ rõ, động từ cụ thể.
- Giải thích tên tính năng đúng với giao diện sản phẩm.
- Tránh biệt ngữ `5xx`, `failover`, `idempotency` trên kênh đại chúng trừ khi cần và có giải thích.
- Hạn chế “sự cố được xử lý thành công” không nói gì về trải nghiệm thực.
- Không lạm dụng chữ in hoa toàn bộ, emoji khẩn cấp hoặc dấu chấm than.
- Không dùng cấu trúc phủ định kép như “chưa không thể xác nhận”.
- Đặt mốc mới nhất và đường dẫn chính thức ở nơi dễ tìm.
- Nếu phải nêu mức bất định, chỉ nói **điều cụ thể chưa rõ**, không giấu sau những từ mơ hồ.

### 10.2. Khả năng tiếp cận

- Không truyền trạng thái **chỉ bằng màu** (ví dụ “màu xanh là tốt”).
- Dùng tiêu đề mô tả: “Gián đoạn đăng nhập tại EU”, không chỉ “Cập nhật”.
- Nếu dùng ảnh biểu đồ, cung cấp **mô tả bằng chữ** cho thông tin thiết yếu.
- Đừng đặt toàn bộ thông tin trong ảnh không có văn bản thay thế.
- Dùng đoạn ngắn và cấu trúc phù hợp màn hình nhỏ/trình đọc màn hình.
- Link có tên rõ “Trang trạng thái Checkout” thay vì “bấm vào đây”.
- Với thông điệp có hành động khẩn, chỉ rõ **việc cần làm**, **vì sao**, **kênh hỗ trợ**.

### 10.3. Bản dịch không được làm thay đổi mức chắc chắn

Ví dụ tiếng Việt “một số người dùng có thể gặp lỗi” nếu dịch thành “all users are unable to pay” sẽ tăng scope vô căn cứ. Với thông báo đa ngôn ngữ, cần:

- Bản nguồn có version và scope.
- Người rà dịch hiểu ngữ cảnh kỹ thuật/nghiệp vụ.
- Đối chiếu phủ định, xác suất, vùng, ngày/giờ, hành động.
- Phê duyệt ngôn ngữ/kênh theo policy khi cần.
- Khi thay nội dung sau duyệt, kiểm tra các bản dịch có cần cập nhật đồng bộ không.

Không tự cho rằng bản tiếng Anh **được phép phát** chỉ vì bản tiếng Việt đã được duyệt cho một nhóm khách hàng khác.

### 10.4. Múi giờ: nói lúc nào theo mốc nào?

Mốc như `2026-04-16T02:30:00Z` là **09:30 ICT ngày 16/04/2026** tại Việt Nam, nhưng **19:30 PDT ngày 15/04/2026** ở Los Angeles. Nếu thông báo gửi nhiều vùng, dùng mốc UTC chuẩn và hiển thị múi giờ địa phương phù hợp, không viết “09:30 sáng” thiếu ngày hoặc vùng.

**Giờ cập nhật tiếp theo không phải ETA khôi phục.**

## 11. Bắt đầu từ SITREP, nhưng không sao chép SITREP cho khách hàng

SITREP kỹ thuật có thể chứa nhiều chi tiết nội bộ: giả thuyết, operator, job ID, thiếu quyền phê duyệt, logs và quyết định NO-GO. Thông báo bên ngoài phải **rút trích điều ảnh hưởng đến người nhận**.

### 11.1. Ví dụ chuyển một SITREP nội bộ

```text
[INTERNAL SITREP] INC-20260416-0042 | as_of 02:28Z
Severity/state: SEV-2 / MITIGATING theo incident record.
Impact: Checkout APAC route A 5xx ~18% request trong 02:20–02:25Z.
Synthetic: 2/5 checkout test Singapore fail.
Risk: Một số client timeout backend đã commit; chưa đối soát toàn bộ.
Mitigation: MIT-07 traffic shift APPROVED trong scope, đang EXECUTING.
Unknown: Root cause, unique user count, cuối cùng của giao dịch chưa rõ.
Comms: Next external update 02:40Z, owner @comms-a.
Internal: D-05 callback replay NO-GO.
```

Một bản nháp phù hợp hơn:

```text
[DRAFT — EXTERNAL, PENDING APPROVAL]
Chúng tôi đang xử lý gián đoạn ảnh hưởng một số yêu cầu
hoàn tất thanh toán tại APAC. Đội ngũ đang triển khai biện pháp
giảm ảnh hưởng và kiểm tra trạng thái các giao dịch có kết quả
chưa rõ. Chúng tôi sẽ cập nhật tiếp lúc 02:40 UTC
(09:40 ICT) tại <trang trạng thái chính thức>.
```

Bản ngoài **không cần** nói “D-05 replay NO-GO” hoặc nêu tên kỹ sư. Nếu người nhận cần lời khuyên giao dịch, đó là claim cần review riêng.

### 11.2. Bảng chuyển đổi claim

| Claim nội bộ | Câu hỏi kiểm chứng | Cách dùng bên ngoài |
| --- | --- | --- |
| “5xx 18% route A” | Mẫu số, cửa sổ, hành trình là gì? | Mô tả triệu chứng checkout; chỉ nêu phần trăm nếu được duyệt và có giá trị. |
| “Traffic shift APPROVED” | Đã thực thi chưa? | Không nói “đã khắc phục” khi mới được duyệt. |
| “Job EXECUTING” | Người dùng đã thấy cải thiện chưa? | “Đang triển khai biện pháp giảm ảnh hưởng” nếu đúng. |
| “Một số timeout đã commit” | Có thể hướng dẫn an toàn gì? | “Đang kiểm tra giao dịch chưa rõ”; hướng dẫn retry phải được duyệt. |
| “Root cause unknown” | Cần nói nguyên nhân không? | “Đang điều tra nguyên nhân”, không bịa vendor/deployment. |
| “Next SITREP 02:35Z” | Có phải lịch external update? | Không tự dùng; lấy lịch Comms đã cam kết. |
| “Synthetic một vùng chưa đạt” | Phạm vi này có liên quan tới người nhận? | Tránh tuyên bố hồi phục toàn bộ; diễn đạt scope đúng. |
| “Operator rollback plan ready” | Approval, execution và effect ra sao? | Chỉ nói trạng thái thực tế hữu ích cho người dùng. |

### 11.3. Claim ledger gọn cho bản cập nhật

```text
[EXTERNAL CLAIM REVIEW] MSG-EXT-07 v3 | 02:32Z
Claim 1: "Một số yêu cầu Checkout APAC có lỗi"
  CONFIRMED_IN_SCOPE — <synthetic> <gateway metrics>.
Claim 2: "Đã triển khai biện pháp giảm ảnh hưởng"
  PENDING — MIT-07 đang EXECUTING, chưa hoàn tất.
Claim 3: "Một số giao dịch có kết quả chưa rõ"
  CONFIRMED_IN_SAMPLE — <DB checks>, không quy mô toàn bộ.
Claim 4: "Có thể retry ngay"
  BLOCKED — Payments chưa xác minh an toàn.
Claim 5: "Next update 02:40Z"
  CONFIRMED_SCHEDULE — Comms owner đã ACK.
Decision: REVISE draft, technical/business verification rồi xin approval.
```

Reviewer xác nhận **có thể nói đến đâu**, không chỉ “đọc thấy ổn”. Người duyệt cuối xác định bản nào, đối tượng nào và kênh nào được phát.

## 12. Nhịp cập nhật: có thông tin mới hoặc vẫn giữ lời hứa

Khi người dùng đang gặp lỗi, im lặng kéo dài có thể dẫn đến suy đoán và ticket trùng. Nhưng gửi liên tục mỗi phút mà không có thông tin hữu ích cũng gây nhiễu.

### 12.1. Hai kiểu cập nhật bổ trợ

**Scheduled update:** bản tin theo mốc đã công bố hoặc policy. Nếu không có thay đổi lớn, vẫn có thể nêu tình trạng còn mở và lần cập nhật tiếp.

**Event-driven update:** bản ngay khi sự kiện thay đổi quan trọng xảy ra, như mở rộng tác động, rủi ro dữ liệu mới, mitigation có tác dụng rõ, tái phát, chuyển pha recovery hoặc hướng dẫn cũ không còn an toàn.

Không giả định event update **tự hủy** mốc định kỳ đã hứa; Comms phải quản lý và công bố điều chỉnh lịch nếu policy cho phép.

### 12.2. Khung tiến độ có và không có thay đổi

```text
[CÓ DELTA — DRAFT]
Chúng tôi đã triển khai một biện pháp nhằm giảm lỗi đăng nhập
tại EU; các phép kiểm tra ban đầu cho thấy tỷ lệ thành công cải thiện.
Nhóm vẫn kiểm tra trải nghiệm của một số loại client.
Bản cập nhật tiếp theo: <mốc có timezone>.

[CHƯA CÓ DELTA ĐÁNG KỂ — DRAFT]
Tình trạng gián đoạn đăng nhập tại EU vẫn đang được xử lý.
Nhóm đang tiếp tục kiểm tra các trường hợp ảnh hưởng và đánh giá
biện pháp giảm lỗi; hiện chưa có thay đổi được xác minh để công bố.
Chúng tôi sẽ cập nhật tiếp: <mốc có timezone>.
```

Nếu không có số liệu mới vì monitoring hỏng, đừng gọi đó là “không có thay đổi”; nội bộ phải ghi rõ **chưa có quan sát đủ mới** và có owner khắc phục.

### 12.3. Cadence tùy tác động, không áp một con số cứng

Mức nghiêm trọng, số người dùng, rủi ro dữ liệu, hợp đồng, nhịp thay đổi và khả năng phê duyệt đều ảnh hưởng lịch. **Không áp “mỗi 15 phút” làm chuẩn cho mọi hệ thống**. Quan trọng là người nhận được mốc tiếp đáng tin, Comms có owner/backup và thông điệp không stale khi phát.

### 12.4. Khi lỡ mốc cập nhật

Nếu một bản đang chờ phê duyệt tại mốc đã hứa:

- Báo Comms Lead, kích hoạt backup/escalation theo policy.
- Không phát bản chưa duyệt chỉ để đúng giờ.
- Nếu có đường thông báo thay đổi lịch được cho phép, dùng nó và nêu mốc mới **có căn cứ**.
- Ghi timestamp thực tế, lý do chậm và nguồn quyền phát.
- Sau incident, xem lại nguyên nhân ở quy trình, không chỉ trách người viết.

## 13. Tránh các rủi ro truyền thông khi thông tin liên quan dữ liệu

Một số cập nhật không chỉ nói về availability mà có thể chạm **tính toàn vẹn, riêng tư hoặc an ninh**.

### 13.1. Lời khẳng định không nên tự phát

- “Không mất dữ liệu” khi chưa có đối soát đầy đủ.
- “Không có ảnh hưởng bảo mật” khi chỉ chưa thấy alert.
- “Dữ liệu người dùng đã bị lộ” từ tín hiệu chưa được Security/Privacy xác minh.
- “Mọi giao dịch thành công/thất bại” khi có timeout không rõ trạng thái.
- “Đối tác X là nguyên nhân” nếu chỉ có nghi vấn dependency.
- “Chúng tôi sẽ bồi thường …” khi chưa có quyền theo hợp đồng.
- “Tài khoản của bạn an toàn tuyệt đối” vượt khả năng kiểm chứng.

### 13.2. Tách hai đường nội dung khi cần

Một sự cố Login EU có thể có:

- **Availability update:** lỗi đăng nhập đang được điều tra, các luồng và vùng được xác nhận, lần cập nhật tiếp.
- **Security/Privacy communication:** kênh riêng nếu có trigger liên quan an ninh/dữ liệu; facts, audience, nghĩa vụ và quyền phê duyệt chuyên biệt.

Hai bản có thể dùng cùng incident ID, nhưng **không cùng quyền hoặc mức chi tiết**. Không lấy một giả thuyết Security để trang trạng thái tự viết “vi phạm dữ liệu”.

### 13.3. Bảo vệ dữ liệu trong câu chữ và kênh

Không đưa vào bản công khai:

- Email/điện thoại/thông tin tài khoản của khách hàng khác.
- Token, secret, transaction payload, correlation ID nhạy cảm.
- Log nội bộ hoặc link nguồn không được cấp quyền cho người nhận.
- Tên tenant khác hoặc tranh chấp hợp đồng chưa được phép công bố.
- Chỉ dẫn thao tác workaround có thể khiến người dùng tự bypass kiểm soát an toàn.

Nếu người dùng cần hỗ trợ trường hợp cụ thể, dẫn tới kênh **có xác thực và bảo vệ dữ liệu**, không yêu cầu họ đăng công khai số thẻ hoặc mật khẩu.

## 14. Khi phục hồi không đồng thời: thông báo theo từng hành trình

“API đã xanh” không chứng minh tất cả người dùng đã có trải nghiệm bình thường.

### 14.1. Kiểm tra trước khi dùng “đã khôi phục”

| Thành phần | Câu hỏi cần kiểm chứng | Nếu chưa đạt |
| --- | --- | --- |
| **User journey** | Đăng nhập/Checkout/Search/Export end-to-end hoạt động trong phạm vi nhận tin? | Viết “đang tiếp tục xác minh” hoặc phục hồi một phần. |
| **Scope vùng/client** | Tất cả region, tenant hoặc version liên quan đã đạt? | Nêu vùng/phân đoạn đã cải thiện, tránh nói toàn bộ. |
| **Data integrity** | Giao dịch, order state, replication, idempotency đã đối soát đủ chưa? | Không cam kết dữ liệu không sai/lặp/mất. |
| **Backlog/deferred work** | Queue, webhook, notifications còn chậm? | Nêu trạng thái chậm và đối tác còn bị ảnh hưởng nếu liên quan. |
| **Stability** | Tính ổn định theo runbook, có trigger tái phát? | Tiếp tục monitoring và cập nhật. |
| **Authority** | Ai có quyền xác nhận recovered/resolved và phê duyệt tin? | Không dùng thành công của một job để tự công bố. |

### 14.2. Phục hồi theo phân đoạn

Ví dụ Checkout trên web đã đạt nhưng mobile v5.x vẫn lỗi:

```text
[PARTIAL RECOVERY — DRAFT]
Khả năng hoàn tất thanh toán trên web tại APAC đã cải thiện
và đạt các phép kiểm tra hiện tại. Chúng tôi tiếp tục xử lý
tình trạng một số yêu cầu từ ứng dụng di động chưa hoàn tất
như mong đợi và đang đối soát giao dịch liên quan.
Chúng tôi sẽ cập nhật tiếp lúc <mốc đã duyệt>.
```

Không viết “Checkout đã khôi phục” nếu mobile và callback còn mở. Người dùng nhóm đã phục hồi có thể nhận thông tin riêng theo audience plan, nhưng bản public phải tránh mâu thuẫn.

### 14.3. Thông báo resolved không phải postmortem

Thông báo resolved nên tập trung **dịch vụ đã phục hồi tới đâu, việc người dùng nên làm nếu còn gặp lỗi, phần backlog còn theo dõi**, không nhất thiết chứa nguyên nhân cuối cùng. Postmortem có thể được chuẩn bị sau, theo chính sách công bố và bằng chứng đã điều tra.

## 15. Khi một bản tin có thông tin sai hoặc trở nên lỗi thời

Giữ lịch sử thông báo là một phần của tính minh bạch.

### 15.1. Bản lỗi thời khác bản sai ngay từ đầu

- **Stale:** bản đúng ở thời điểm `as_of` trước, nhưng tình hình mới thay đổi.
- **Incorrect:** bản đã phát có khẳng định không đúng với dữ kiện được xác minh, hoặc người nhận bị dẫn tới hành động nguy hiểm.
- **Overbroad:** câu nói mở rộng ảnh hưởng hoặc phạm vi phục hồi quá mức evidence.
- **Wrong audience:** nội dung đúng nhưng được gửi tới người không có quyền hoặc không liên quan.
- **Wrong channel/version:** bản cũ, chưa duyệt hoặc dịch sai được phát.

Những loại này cần biện pháp khác nhau: update mới, correction, thu hồi nếu kênh hỗ trợ, đánh giá Privacy/Security và liên hệ lại nhóm nhận.

### 15.2. Quy trình đính chính

1. Ghi rõ **message ID/version, kênh, audience, sent_at** và claim cần sửa.
2. Đánh giá **hậu quả**: người dùng có thể hành động theo lời khuyên sai không?
3. Báo Comms Lead, IC, reviewer và Legal/Security theo nội dung.
4. Soạn bản đính chính **cụ thể, không đổ lỗi, không xóa lịch sử**.
5. Kiểm chứng facts mới và xin approval đúng phiên bản/kênh.
6. Gửi tới đúng người có thể đã nhận bản sai; theo dõi delivery.
7. Ghi timeline và action item cải tiến source/review/versioning.

### 15.3. Mẫu đính chính

```text
[CORRECTION DRAFT — CHƯA PHÊ DUYỆT]
Trong cập nhật trước lúc <thời điểm và múi giờ>, chúng tôi đã
mô tả <nội dung cần đính chính>. Sau khi kiểm tra thêm,
thông tin được xác nhận tại <as_of> là <nội dung đúng và phạm vi>.
Nếu bạn đã thực hiện <hành động liên quan>, vui lòng tham khảo
<hướng dẫn an toàn được duyệt> hoặc liên hệ <kênh hỗ trợ xác thực>.
Chúng tôi sẽ cập nhật thêm vào <mốc tiếp theo>.
```

Nếu hướng dẫn cũ có nguy cơ gây trùng giao dịch hoặc ảnh hưởng dữ liệu, cần **phản ứng khẩn theo chính sách**, không chỉ chờ bản cập nhật định kỳ.

## 16. Một tình huống xuyên suốt: Checkout APAC từ phát hiện đến khôi phục

Tình huống sau hoàn toàn **giả định**. Sản phẩm thương mại điện tử có Gateway, Checkout API, Payments Service, Transaction DB và Callback Queue. Một số yêu cầu thanh toán tại APAC timeout; dữ liệu ban đầu chưa chứng minh được mọi giao dịch cuối cùng thành công hay thất bại.

### 16.1. Các nguồn dữ kiện kỹ thuật và nghiệp vụ

| Thời điểm ICT | Dữ kiện được ghi nhận | Kết luận truyền thông được phép cân nhắc |
| --- | --- | --- |
| **09:10** | Gateway 5xx tăng trên Checkout APAC, synthetic thất bại | Có gián đoạn Checkout theo phạm vi đo; không biết unique users. |
| **09:15** | Support nhận phản ánh người mua không thấy kết quả đơn | Triệu chứng người dùng phù hợp; cần kiểm tra status đơn. |
| **09:20** | DB thấy một số client timeout đã commit | Không được nói mọi giao dịch thất bại hoặc khuyên retry vô điều kiện. |
| **09:25** | IC ghi incident state INVESTIGATING, Comms owner ACK | Có thể chuẩn bị thông báo đầu; root cause chưa cần chốt. |
| **09:35** | Ops chuẩn bị traffic shift theo approval; chưa thực thi | Không viết “biện pháp đã triển khai”. |
| **09:42** | Change job hoàn tất; Gateway 5xx giảm nhưng synthetic Singapore còn lỗi | Có thể nói “một số chỉ số cải thiện”; chưa recovered. |
| **09:55** | DB đối soát thêm mẫu, callback queue còn backlog | Trạng thái giao dịch có kết quả chưa rõ vẫn cần theo dõi. |
| **10:15** | Web Checkout synthetic đạt, mobile một phiên bản còn thất bại | Có phục hồi từng phần theo client; không nói toàn bộ đã ổn. |
| **10:45** | End-to-end liên quan và kiểm tra dữ liệu đạt tiêu chí runbook giả định | Có thể đề xuất recovery notice theo scope đã xác minh, sau approval. |
| **11:05** | Một nhóm Merchant callback chậm dù web Checkout ổn | Cần cập nhật riêng theo ảnh hưởng downstream, không lẫn với recovery web. |

Giờ và giá trị chỉ để luyện **cách diễn đạt theo bằng chứng**, không phải chuẩn về nhịp thông báo hoặc tiêu chí recovery.

### 16.2. Bản thông báo sai có thể gây hại thế nào?

Người soạn nhận câu nội bộ “Checkout 18% 5xx, DB thấy timeout committed”, nhưng gửi:

```text
[KHÔNG NÊN GỬI]
Hệ thống thanh toán đang lỗi toàn bộ, tất cả giao dịch thất bại.
Vui lòng thử thanh toán lại nhiều lần. Chúng tôi sẽ sửa xong lúc 10:00.
```

Sai ở bốn điểm:

1. “Toàn bộ” vượt scope route/vùng và dữ liệu hiện có.
2. “Tất cả giao dịch thất bại” trái khả năng commit.
3. Retry liên tục có nguy cơ giao dịch trùng.
4. “Sửa xong lúc 10:00” không có bằng chứng ETA.

Bản thay thế:

```text
[INITIAL NOTICE — BẢN NHÁP]
Chúng tôi đang ghi nhận gián đoạn ảnh hưởng một số yêu cầu
hoàn tất thanh toán tại APAC. Nhóm đang kiểm tra tình trạng
những giao dịch không trả về kết quả rõ ràng và triển khai
các biện pháp giảm ảnh hưởng.
Chúng tôi sẽ cập nhật tình hình tiếp theo vào 09:40 ICT
trên <kênh trạng thái được phê duyệt>.
```

Nếu cần thêm hướng dẫn người dùng, phải được Payments/Comms xác minh an toàn. Không tự đưa lời khuyên retry vào bản này.

### 16.3. Timeline các phiên bản thông báo

| Giờ ICT | Phiên bản/nhịp | Thông tin khác biệt có ích cho người dùng | Những gì chưa được phép kết luận |
| --- | --- | --- | --- |
| **09:25** | Draft initial v1 | Ghi nhận Checkout APAC lỗi, kiểm tra giao dịch không rõ | Root cause, số người dùng, ETA. |
| **09:30** | Initial v2 được duyệt/phát | Phạm vi đã xác minh + next update 09:40 | Không khuyên retry, không gọi “toàn bộ”. |
| **09:40** | Progress v3 | Đang triển khai biện pháp theo thực trạng mới nhất | Không nói action thành công nếu chưa xong. |
| **09:50** | Mitigation v4 | Một số chỉ số cải thiện sau thay đổi đã thực thi | Chưa nói recovered khi synthetic còn lỗi. |
| **10:10** | Verification v5 | Checkout web cải thiện; vẫn kiểm tra transaction/backlog | Chưa công bố dữ liệu an toàn tuyệt đối. |
| **10:25** | Partial recovery v6 | Web đạt trong phạm vi; mobile còn bị ảnh hưởng | Không đóng toàn bộ incident. |
| **10:50** | Recovery v7 | Chỉ khi user journey/data/stability được xác minh và duyệt | Không tự coi callback partner đã được xử lý xong. |

Từng bản phát phải **đúng thời điểm thực** và có quyết định/approval cho phạm vi/kênh liên quan; bảng chỉ minh họa nội dung, không giả định các bản chắc chắn được phát đúng giờ.

### 16.4. Trích đoạn vòng rà dữ kiện

```text
09:29 [EXTERNAL UPDATE REVIEW] MSG-CHECKOUT-01 v2
Scope: Checkout APAC có lỗi một phần theo synthetic/Gateway.
Data: Timeout có thể đã commit; KHÔNG hướng dẫn retry tự phát.
Content: Nêu impact, đang xử lý, next update 09:40 ICT.
Approver: <authorized external-comms approver>.
Decision: APPROVED cho status page APAC, version v2.
Publisher: @status-operator (ACK), kiểm tra freshness trước gửi.

09:41 [TECHNICAL DELTA] MIT-07
Change được phê duyệt đang EXECUTING; chưa đo được before/after.
Comms: Không nói "đã cải thiện" chỉ vì change bắt đầu.

09:48 [VERIFICATION DELTA]
Gateway 5xx giảm trong metric mới; synthetic Checkout Singapore vẫn lỗi.
Comms: Có thể nêu tiến triển có giới hạn, giữ trạng thái VERIFYING.

10:15 [USER JOURNEY DELTA]
Web Checkout synthetic đạt theo tiêu chí mẫu; mobile v5.x còn lỗi.
Comms: Thông báo phục hồi từng phần theo phạm vi, không "all resolved".
```

**Điểm học:** Người viết **không cần đọc hết log** nhưng phải có claim ledger với nguồn, `as_of`, người kiểm chứng và cảnh báo khi dữ kiện mới làm bản draft stale.

### 16.5. Mẫu cập nhật sau mitigation

```text
[MITIGATION PROGRESS — DRAFT]
Chúng tôi đã triển khai một biện pháp để giảm gián đoạn
khi hoàn tất thanh toán tại APAC. Các phép đo ban đầu cho thấy
một số yêu cầu đã hoạt động tốt hơn, nhưng chúng tôi vẫn đang
kiểm tra trải nghiệm Checkout và trạng thái những giao dịch
có kết quả chưa rõ. Bản cập nhật tiếp theo: 10:10 ICT.
```

**Từ ngữ “các phép đo ban đầu”** không nên biến thành “đã khôi phục hoàn toàn”. Nếu lúc phát dữ kiện thay đổi, quay lại vòng kiểm chứng.

### 16.6. Khi Merchant hỏi “giao dịch của khách tôi có bị trừ tiền hai lần không?”

Không trả lời chung “không có chuyện đó” khi đối soát chưa xong. Một bản dành cho merchant có thể nói:

```text
[MERCHANT RESPONSE — DRAFT]
Chúng tôi đang kiểm tra những yêu cầu thanh toán có kết quả
chưa rõ trong thời gian gián đoạn. Vì một số yêu cầu timeout
có thể đã được hệ thống ghi nhận, vui lòng sử dụng quy trình
kiểm tra trạng thái đơn/giao dịch đã được xác nhận an toàn qua
<kênh hoặc tài liệu hỗ trợ được phê duyệt>.
Nếu cần đối soát từng giao dịch, liên hệ <kênh hỗ trợ xác thực>
theo cách thức bảo mật được cung cấp.
```

Nội dung hành động phải được Payments/Data Owner/Partner Owner đánh giá đúng ngữ cảnh hợp đồng và API semantics trước khi phát. Không yêu cầu merchant chia sẻ PII/secret qua email nhóm.

### 16.7. Tách recovery của người dùng cuối và đối tác

Sau khi web Checkout hoạt động lại, Callback Queue vẫn có event trễ cho Partner P1. Có thể cần:

- **Status Checkout web:** chức năng cho người dùng đã được xác minh trong phạm vi liên quan.
- **Partner notice:** callback có thể trễ; cách phối hợp đối soát và an toàn replay theo quy trình.
- **Incident record:** chưa đóng những workstream dữ liệu/backlog còn rủi ro.

Không dùng chung một câu “đã khôi phục toàn bộ” cho ba thực tại khác nhau.

## 17. Tình huống đối trọng: đăng nhập EU bị lỗi nhưng tài khoản không nhất thiết có vấn đề

Giả sử hệ thống Auth ở EU ghi nhận tăng login timeout sau một thay đổi. Một số người dùng không vào được ứng dụng; số tài khoản bị ảnh hưởng chưa xác nhận. Đội kỹ thuật phát hiện lỗi trong token validation nhưng chưa xác minh nguyên nhân.

### 17.1. Thông điệp kỹ thuật không nên bê nguyên ra ngoài

```text
[INTERNAL]
auth-gateway 401/5xx spike after release, token verifier p99 rising,
suspect cache rollout; rolling restart pending. EU only observed.
```

Nếu người dùng nhìn thấy:

```text
[KHÔNG NÊN]
Lỗi JWT cache sau rollout khiến hệ thống Auth không ổn định.
Mọi tài khoản EU nên reset mật khẩu.
```

thì câu đã gán root cause và hướng dẫn reset mật khẩu **không có căn cứ**. Bản phù hợp hơn:

```text
[AUTH INITIAL UPDATE — BẢN NHÁP]
Chúng tôi đang điều tra tình trạng một số người dùng tại EU
gặp lỗi hoặc chậm trễ khi đăng nhập. Nhóm đang kiểm tra
khả năng xác thực và các hành trình đăng nhập liên quan.
Hiện chưa có thông tin xác nhận cần thay đổi mật khẩu.
Chúng tôi sẽ cập nhật tiếp vào <mốc có múi giờ>.
```

Câu “chưa có thông tin xác nhận cần thay đổi mật khẩu” cũng cần được người có trách nhiệm kiểm tra; nếu có sự kiện Security thì dùng đường đánh giá chuyên biệt, không tự khẳng định tài khoản an toàn hay bị xâm nhập.

### 17.2. Một chuỗi tiến độ hữu ích

- **Initial:** xác nhận một số người dùng không đăng nhập được.
- **Investigating:** nêu đã xác định vùng/loại client nếu có bằng chứng.
- **Mitigating:** một biện pháp đang được triển khai, nhưng chưa chắc đã hiệu quả.
- **Verifying:** số lần đăng nhập thành công đang cải thiện, vẫn kiểm tra luồng làm mới phiên.
- **Recovered:** chỉ khi authentication flows và stability criteria được người có quyền xác nhận.
- **If recurrence:** cập nhật lại trạng thái, tránh để status page xanh trong khi người dùng còn lỗi.

### 17.3. Câu hỏi người dùng cần giải đáp

1. Người dùng có thể **truy cập tài khoản** không?
2. Có sự khác biệt giữa login mới và phiên đã đăng nhập không?
3. Có cần thực hiện bước nào hay **nên tránh thao tác thay đổi** không?
4. Nếu cần hỗ trợ, kênh nào có xác thực và có thể tiếp nhận khi login đang lỗi?
5. Khi nào có tình trạng tiếp theo?

Không cần nêu tên cụm cache, chi tiết token hay số máy trong bản đại chúng để trả lời các câu trên.

## 18. Những tình huống đặc biệt khi viết thông báo

### 18.1. Không biết chính xác người dùng nào bị ảnh hưởng

Dùng mô tả **phạm vi đã biết và phần đang xác minh**. Không viết “toàn bộ khách hàng” hoặc “chỉ vài khách” từ dữ kiện chưa đủ. Nếu tác động đang rộng và policy cho phép, có thể phát status chung có kiểm soát, đồng thời cải thiện impact mapping.

### 18.2. Hệ thống chỉ lỗi với một phiên bản ứng dụng

Nếu mobile v5.x có lỗi nhưng web bình thường, nêu phiên bản/phạm vi đã xác minh khi điều đó giúp người nhận. Không buộc toàn bộ người dùng “cập nhật ứng dụng” nếu bản update chưa được kiểm tra hoặc không phải workaround được duyệt.

### 18.3. Người dùng thấy “thành công” nhưng dữ liệu cập nhật chậm

Tách **thao tác đã được hệ thống chấp nhận** khỏi **dữ liệu hiển thị còn trễ**. Ví dụ “Đơn đã được ghi nhận nhưng cập nhật trạng thái có thể đến trễ” chỉ nên nói khi có evidence và mức chắc chắn về nghiệp vụ.

### 18.4. Một đối tác phụ thuộc báo ETA

Vendor ETA có thể giúp lập kế hoạch nội bộ, nhưng không tự trở thành **lời hứa với khách hàng**. Comms phải đánh giá độ tin cậy, tác động tới dịch vụ của mình và quyền công bố trước khi nêu.

### 18.5. Tình trạng đang tốt lên nhưng CS nhận nhiều ticket

Số ticket có thể trễ hoặc tập trung vào nhóm người dùng chưa được metric phản ánh. Không bác bỏ phản ánh vì dashboard xanh; yêu cầu đối chiếu cửa sổ, user journey, vùng và backlog.

### 18.6. Dữ liệu đòi hỏi kênh bảo mật

Nếu khách hàng cần đối soát một giao dịch cụ thể, dẫn tới kênh xác thực. Không đăng transaction IDs hoặc dữ liệu nhạy cảm trong bản public status hay thread mạng xã hội.

### 18.7. Hướng dẫn thay đổi trong lúc sự cố diễn biến

Ví dụ trước đó đã khuyên người dùng chờ, sau đó có workaround được xác minh. Đăng **bản update mới có approval** và nêu rõ hành động thay đổi, không âm thầm sửa tin cũ.

### 18.8. Mốc thông báo rơi vào chuyển ca

Comms Lead mới cần bàn giao **bản đã phát, draft, approval, scope, đối tượng và lịch** có ACK. Không để 09:30 ICT của một ca thành 09:30 giờ địa phương của người nhận ca khác.

### 18.9. Người dùng yêu cầu nguyên nhân cuối cùng hoặc báo cáo sự cố

Không bịa RCA trong thời gian ứng phó. Có thể thông báo **sẽ chia sẻ thêm khi điều tra hoàn tất nếu policy cho phép**, nhưng không hứa một mốc postmortem không có owner/cam kết. Truyền thông trong incident tập trung khả năng sử dụng hiện tại.

### 18.10. Sự cố tác động nhiều sản phẩm cùng lúc

Một bản tin có thể nhóm các hành trình liên quan, nhưng cần tránh câu “mọi dịch vụ lỗi” khi thực tế chỉ Checkout và callback. Nếu hai incident độc lập, giữ ID, phạm vi và trạng thái riêng để không làm người đọc hiểu lẫn.

### 18.11. Lỗi ảnh hưởng nhóm có nhu cầu tiếp cận đặc biệt

Kiểm tra thông báo có đến được người không dùng màn hình, người dùng hỗ trợ đọc màn hình, hoặc người dùng không thể login. Có thể cần kênh công khai/đường hỗ trợ thay thế đã được duyệt; không chỉ đặt banner sau login cho incident login outage.

### 18.12. Người dùng hỏi có được bồi thường hay hoàn tiền

Đó là claim hợp đồng/tài chính cần quyền riêng. Trả lời theo quy trình Customer Success/Legal/Finance, không dùng status update để hứa refund/SLA credit khi chưa có quyết định.

## 19. Mô hình dữ liệu cho một bản user-impact update

Mục tiêu là giúp người soạn và người duyệt **không lẫn giữa nguồn, claim, bản phát và lịch**. YAML dưới đây là **ví dụ vận hành**, không phải metadata bài học hoặc schema bắt buộc của một hệ thống.

```yaml
incident_id: INC-20260416-0042
message_id: EXT-UPDATE-07
message_version: 4
status: DRAFT_PENDING_REVIEW
source:
  sitrep_version: 8
  as_of: "2026-04-16T02:42:00Z"
  incident_record_url: "<incident>"
  technical_evidence_url: "<metrics-synthetic>"
  business_evidence_url: "<reconciliation-summary>"
audience:
  segment: checkout-apac-users
  audience_plan_version: 2
  selected_channels:
    - approved_status_page
  privacy_review_required: false
customer_impact:
  journey: checkout_completion
  observed_symptom: "Một số yêu cầu hoàn tất thanh toán không thành công"
  affected_scope: "Một phần luồng Checkout tại APAC"
  certainty: confirmed_in_observed_scope
  first_observed_at: "2026-04-16T02:10:00Z"
  unknowns:
    - "Số người dùng duy nhất"
    - "Trạng thái cuối của mọi request timeout"
mitigation:
  state: VERIFYING
  observed_improvement: "Gateway 5xx đã giảm trong mẫu sau traffic shift"
  recovery_confirmed: false
guidance:
  customer_action: "Dùng kênh hỗ trợ xác thực khi trạng thái đơn chưa rõ"
  business_reviewer: payments-owner
  guidance_approved: false
  prohibited_claims:
    - "Mọi timeout là giao dịch thất bại"
    - "Đã phục hồi hoàn toàn"
    - "Có thể retry không giới hạn"
communications:
  owner: comms-lead
  writer: writer-a
  technical_reviewer: gateway-sme
  approval_state: PENDING
  approver_role: authorized_external_comms
  next_update_at: "2026-04-16T03:00:00Z"
  publisher: status-operator
  sent_at: null
  delivery_state: NOT_SENT
audit:
  claim_ledger_url: "<claims>"
  message_history_url: "<versions>"
  approval_record_url: "<approval>"
```

Vì `status: DRAFT_PENDING_REVIEW` và `sent_at: null`, ví dụ **chưa cho phép coi thông điệp là đã phát**. `guidance_approved: false` nghĩa là lời hướng dẫn chưa thể sử dụng như một mệnh lệnh cho người dùng.

### 19.1. Cần gì để tạo mới bản cập nhật?

- `source.sitrep_version` đúng bản hiện hành, có `as_of`.
- User journey, scope và confidence rõ.
- Những claim mới có người/nguồn kiểm chứng.
- Audience/version/kênh và nhu cầu pháp lý/chuyên biệt nếu liên quan.
- Owner, reviewer và approver theo policy.
- Thông điệp có mốc tiếp và không chứa hướng dẫn chưa duyệt.
- Bản ghi phiên bản, quyền phát và kế hoạch kiểm tra delivery.

### 19.2. Cần gì để phát bản đã duyệt?

- Approval tham chiếu **đúng message version, audience, channel, language**.
- Trước khi gửi không có sự kiện mới khiến nội dung stale.
- Publisher có quyền và biết phiên bản đích.
- Không có job phát tương tự đang chạy không rõ trạng thái.
- Có cách ghi `sent_at`, provider ID, trạng thái delivery và ngoại lệ.
- Lịch cập nhật tiếp theo có owner nhận trách nhiệm.

Công cụ có thể hỗ trợ tạo draft, cảnh báo claim thiếu nguồn, nhắc lịch và phát bản đã duyệt, nhưng **không nên tự suy root cause, quyết định nghĩa vụ pháp lý hoặc bấm Publish ngoài quyền**.

## 20. Những phản mẫu thường gặp

| Phản mẫu | Vì sao gây hại? | Thay bằng |
| --- | --- | --- |
| Mở đầu “DB primary failover…” | Người dùng không biết mình bị gì | Mở đầu bằng chức năng/hành trình bị ảnh hưởng. |
| Lấy tỷ lệ request lỗi làm tỷ lệ người dùng lỗi | Sai mẫu số, gây hiểu lầm quy mô | Nêu đúng đơn vị hoặc dùng phạm vi định tính trung thực. |
| “Chỉ APAC” khi chưa đủ telemetry vùng khác | Kết luận phủ định quá rộng | “Hiện đã ghi nhận tại APAC; phạm vi đang được đánh giá.” |
| Dùng root cause giả thuyết như kết luận | Có thể sai và gây lỗi thông tin đối tác | Tách CONFIRMED/HYPOTHESIS, bỏ nguyên nhân chưa chứng minh. |
| Viết “đã sửa xong” khi job thành công | Quên end-to-end, backlog và dữ liệu | Phân biệt triển khai mitigation, cải thiện và recovered. |
| Tự khuyên retry thanh toán | Có thể gây giao dịch trùng | Yêu cầu Payments/Business xác nhận an toàn, hoặc không đưa advice. |
| Hứa ETA từ deadline SITREP | Đặt kỳ vọng sai | Nêu giờ cập nhật tiếp theo, chỉ có ETA khi có căn cứ. |
| Chỉ nói “chúng tôi đang điều tra” suốt nhiều bản | Không giúp người nhận biết thay đổi | Nêu scope, delta thực tế, blocker hữu ích và mốc tiếp. |
| Gửi quá nhiều chi tiết hạ tầng | Gây khó hiểu hoặc lộ nội bộ | Chỉ giữ điều người đọc cần để quyết định/hỗ trợ. |
| Copy log hoặc IDs nhạy cảm vào thông báo | Lộ dữ liệu của người dùng/đối tác khác | Dùng thông tin tổng hợp và kênh bảo mật để hỗ trợ trường hợp cá biệt. |
| Tất cả bản tin có một giọng điệu và độ chi tiết | Merchant và end user có nhu cầu khác | Tùy nội dung cho audience/kênh đã duyệt. |
| Không đặt `as_of`/múi giờ | Người nhận nhầm trạng thái/giờ | Ghi timestamp nguồn, mốc cập nhật có timezone. |
| Copy bản đã duyệt mà không kiểm tra sự kiện mới | Stale/wrong scope | Freshness gate ngay trước Publish. |
| Sửa status cũ mà không ghi đính chính | Mất lịch sử và gây tranh cãi | Version mới, correction có approval, log sự kiện. |
| Im lặng vì chưa biết nguyên nhân | Người dùng thiếu thông tin để hành động | Impact-first update đã kiểm chứng theo policy. |
| Tuyên bố resolved cùng lúc cho mọi vùng | Tác động có thể phục hồi không đồng thời | Xác minh theo user journey/segment và thông báo phạm vi. |

## 21. Đo chất lượng cập nhật theo tác động người dùng

Không chỉ đếm số bản tin đã phát. Một bản cập nhật tốt phải **đúng, có ích, kịp thời và giảm nguy cơ người đọc hiểu sai**.

| Chỉ số / câu hỏi | Điều phản ánh | Giới hạn đánh giá |
| --- | --- | --- |
| Tỷ lệ bản đầu có mô tả user journey và scope | Mức độ impact-first | Một câu đúng cấu trúc vẫn có thể quá mơ hồ. |
| Tỷ lệ claim có nguồn/cửa sổ/độ chắc chắn | Tính kiểm chứng | Có nguồn không đảm bảo nguồn đủ coverage. |
| Số claim bị sửa vì đổi request thành users | Khả năng dùng đúng mẫu số | Tập trung cải tiến nguồn dữ liệu và review. |
| Tỷ lệ bản có mốc cập nhật tiếp theo có timezone | Khả năng giữ kỳ vọng rõ | Không đánh đồng next update với recovery ETA. |
| Thời gian từ event ảnh hưởng mới tới Comms nhận biết | Phối hợp sự kiện khẩn | Phân biệt occurred/observed/published. |
| Tỷ lệ cập nhật theo lịch đã hứa | Tính liên tục thông tin | Gửi đúng giờ nhưng stale vẫn có vấn đề. |
| Số hướng dẫn thao tác bị chặn vì thiếu kiểm chứng an toàn | Chất lượng guardrail và review | Một NO-GO đúng có thể là kết quả tích cực. |
| Tỷ lệ recovery notice có end-to-end/data verification | Khả năng tránh tuyên bố sớm | Runbook và bằng chứng phải phù hợp dịch vụ. |
| Số correction do overclaim hoặc wrong audience | Chất lượng claim và quyền phát | Phân biệt correction do tình hình mới với thông tin ban đầu sai. |
| Phản hồi “Tôi nên làm gì?” lặp lại từ CS/khách hàng | Độ rõ hướng dẫn và kênh hỗ trợ | Không phải mọi câu hỏi có thể giải quyết bằng một status update. |
| Chất lượng bản dịch/khả năng tiếp cận | Phạm vi người nhận hiểu đúng | Không chỉ đo số ngôn ngữ hoặc độ dài. |

### 21.1. Postmortem không đổ lỗi về thông báo

Sau incident, thay vì hỏi “Ai viết câu đó sai?”, hãy xem:

- Nguồn fact nào thiếu hoặc có mẫu số mơ hồ?
- SITREP có phân biệt job execution và customer recovery không?
- Có kênh báo event mới tới Comms trước khi phát bản stale không?
- Reviewer có thể kiểm tra claim theo link và `as_of` hay phải tìm trong chat?
- Vì sao hướng dẫn retry được đề xuất khi transaction integrity chưa rõ?
- Ai sở hữu lịch update, mốc và backup khi thay ca?
- Công cụ có giúp chặn bản đã duyệt nhưng message version thay đổi không?
- Bản tiếng khác có được kiểm chứng nghĩa chính xác và đối tượng không?
- Người dùng phải gọi CS nhiều lần vì thông báo thiếu điều gì?
- Runbook có mẫu trạng thái/partial recovery/user guidance đủ an toàn không?

Từ câu trả lời, tạo action items có owner, tiêu chí nghiệm thu và mốc theo dõi: ví dụ chuẩn hóa metric “request vs user”, thêm trường `as_of`, kiểm tra version trong Publish, diễn tập correction hoặc bổ sung hướng dẫn giao dịch có nguy cơ trùng.

## 22. Checklist soạn cập nhật trước khi phát

**Đúng người đọc:**

- [ ] Biết ai được nhận theo audience plan/contract/policy và họ đang cố làm việc gì.
- [ ] Câu đầu mô tả **triệu chứng hoặc hành trình người dùng**, không chỉ hạ tầng.
- [ ] Có scope sản phẩm, vùng, client hoặc phân đoạn theo evidence.
- [ ] Không để một tin public làm lộ tenant/PII/transaction của người khác.
- [ ] Kênh phù hợp kể cả khi chính ứng dụng/login đang lỗi.

**Đúng sự thật:**

- [ ] Mỗi claim có nguồn, `as_of`, phạm vi và người kiểm chứng.
- [ ] Không nhầm request, attempt, unique user, transaction, tenant hay CS ticket.
- [ ] Phân biệt CONFIRMED, ESTIMATED, POTENTIAL, UNKNOWN và HYPOTHESIS.
- [ ] Không nêu root cause, vendor fault, data breach hoặc “không mất dữ liệu” khi thiếu bằng chứng/quyền.
- [ ] Không coi job thành công hoặc một chart xanh là recovered.
- [ ] Dữ kiện kỹ thuật mới nhất không làm nội dung cũ stale.

**Đúng hướng dẫn và kỳ vọng:**

- [ ] Nếu hướng dẫn thao tác, chủ nghiệp vụ/kỹ thuật xác nhận an toàn.
- [ ] Không khuyên retry thanh toán hoặc replay API khi idempotency chưa rõ.
- [ ] Có mốc cập nhật tiếp theo đáng tin và múi giờ/ngày rõ ràng.
- [ ] Không biến mốc thông báo thành ETA khôi phục.
- [ ] Nếu chưa có thay đổi, bản tin nói đúng trạng thái chưa đổi và điều tiếp tục kiểm tra.
- [ ] Có kênh hỗ trợ xác thực cho trường hợp cần dữ liệu cá biệt.

**Đúng quyền và quy trình:**

- [ ] Comms Lead, reviewer, approver và publisher có owner/ACK.
- [ ] Audience, message version, channel và ngôn ngữ đúng approval.
- [ ] Tin không chứa placeholder, internal-only text, log, secret hoặc link hạn chế quyền.
- [ ] Có send gate kiểm tra thông tin mới ngay trước phát.
- [ ] Có bản ghi gửi, delivery exception và owner theo lịch tiếp.
- [ ] Nếu phải sửa, correction có version, approval và lịch sử không bị xóa.
- [ ] Recovery/closure notice chỉ phát trong phạm vi đã được xác nhận.

## 23. Bài tập thực hành và gợi ý đáp án

### Bài tập A — Chuyển dữ kiện API thành thông điệp người dùng

Trong 5 phút, `POST /checkout` APAC ghi nhận khoảng 18% request lỗi; synthetic Singapore thất bại, chưa xác định unique users. Người soạn dự định gửi “18% khách hàng APAC không thanh toán được”.

**Yêu cầu:** Viết hai câu impact-first cho trang trạng thái và nêu hai điều chưa thể kết luận.

*Gợi ý đáp án:* “Chúng tôi đang ghi nhận gián đoạn ảnh hưởng một số yêu cầu hoàn tất thanh toán tại APAC. Nhóm đang xác định phạm vi và triển khai biện pháp giảm ảnh hưởng.” Chưa kết luận 18% unique users hoặc mọi merchant/region trong APAC đều chịu lỗi. Bổ sung mốc cập nhật và approval trước phát.

### Bài tập B — Client timeout nhưng backend có thể đã commit

Một người dùng nói “giao diện báo lỗi, tôi có nên nhấn Thanh toán lần nữa?”. Trong mẫu DB, có request timeout nhưng đã ghi nhận giao dịch; trạng thái từng đơn chưa đối soát đủ.

**Yêu cầu:** Soạn câu trả lời an toàn, chỉ rõ reviewer cần thiết và thông tin nào không nên yêu cầu qua kênh công khai.

*Gợi ý đáp án:* Tránh khẳng định giao dịch thất bại và không tự khuyên retry. Chỉ dẫn cách kiểm tra trạng thái đơn/giao dịch qua chức năng hoặc kênh hỗ trợ đã được Payments/Comms duyệt; nếu chưa có hướng dẫn an toàn, nêu đang xác minh và kênh liên hệ xác thực. Không yêu cầu số thẻ, mật khẩu, token hoặc thông tin cá nhân trong bình luận công khai.

### Bài tập C — Mitigation thực thi thành công nhưng chưa recovery

Ops đã hoàn tất traffic shift; Gateway 5xx từ 18% xuống 4%, nhưng synthetic mobile còn lỗi và callback queue vẫn backlog. Writer ghi “Thanh toán hoạt động bình thường trở lại”.

**Yêu cầu:** Viết bản progress update và chỉ ra ba điều kiện recovery còn thiếu.

*Gợi ý đáp án:* “Một biện pháp giảm ảnh hưởng đã hoàn tất, và một số chỉ số đang cải thiện. Chúng tôi vẫn kiểm tra Checkout trên các nền tảng cùng trạng thái các giao dịch/callback liên quan.” Điều còn thiếu: end-to-end mobile, transaction integrity/backlog và cửa sổ ổn định theo runbook. Không tự đóng incident.

### Bài tập D — Có lịch cập nhật nhưng chưa có thay đổi

Status page hứa cập nhật 10:00. Đến 10:00, Investigation chưa có nguyên nhân; mitigation vẫn đang được đánh giá nhưng chưa đủ quyền thực hiện.

**Yêu cầu:** Viết bản “no material change” hữu ích mà không bịa tiến triển hoặc lộ chuyện approval nội bộ.

*Gợi ý đáp án:* Nêu chức năng/vùng còn bị ảnh hưởng, đội đang tiếp tục điều tra và đánh giá biện pháp an toàn, chưa có thay đổi đã xác minh để công bố; đưa mốc tiếp và kênh. Không nói “đã triển khai” khi chưa thực thi, không bịa ETA. Cần nội dung được duyệt theo policy.

### Bài tập E — Dữ liệu mâu thuẫn giữa hai vùng

Dashboard global request error gần 0% vì EU traffic lớn, nhưng synthetic APAC vẫn thất bại; một người đề nghị thông báo “dịch vụ đã khôi phục 99,9%”.

**Yêu cầu:** Giải thích vì sao câu đó sai và đề xuất cách nêu scope.

*Gợi ý đáp án:* Global average che region bị ảnh hưởng; request success không đồng nghĩa user journey đạt. Ghi APAC vẫn bị gián đoạn theo synthetic, các tín hiệu khác có thể cải thiện nhưng chưa đủ recovery. Không lấy 99,9% request success làm phần trăm người dùng phục hồi.

### Bài tập F — Đăng nhập lỗi và lời khuyên thay mật khẩu

Login EU timeout tăng; root cause chưa rõ. CS muốn khuyên mọi người đổi mật khẩu hoặc đăng xuất tất cả thiết bị.

**Yêu cầu:** Viết thông báo ban đầu và giải thích cách xử lý lời khuyên.

*Gợi ý đáp án:* “Chúng tôi đang điều tra tình trạng một số người dùng tại EU gặp lỗi khi đăng nhập, và sẽ cập nhật vào…” Không khuyên đổi mật khẩu/đăng xuất nếu chưa có evidence và Security/Auth Owner xác minh cần thiết và an toàn. Nếu xuất hiện tín hiệu an ninh, kích hoạt quy trình chuyên biệt.

### Bài tập G — Đã duyệt nhưng bản tin trở nên stale

Lúc 09:30, thông báo v2 nói “ảnh hưởng một phần Checkout APAC” được duyệt. Lúc 09:32, Ops phát hiện một nhóm EU cũng lỗi; Publisher chuẩn bị gửi v2 lúc 09:33.

**Yêu cầu:** Đề xuất bước trước Publish và cách ghi lịch sử.

*Gợi ý đáp án:* HOLD v2, xác minh scope EU/nguồn/độ chắc chắn, kiểm tra audience và nội dung, tạo bản mới nếu claim/scope thay đổi, xin approval theo policy. Lưu v2 và quyết định cũ, đánh dấu superseded/approval review; không tự sửa ngược lịch sử từ 09:30.

### Bài tập H — Soạn ba bản tin cho ba kênh

Dữ kiện chung: callback API của Partner P1 trễ, Merchant A/B gặp trạng thái đơn cập nhật chậm; người mua cuối vẫn có thể tạo đơn. Root cause chưa xác minh.

**Yêu cầu:** Soạn một banner cho người mua, một status update merchant và một notice kỹ thuật cho Partner P1. Giữ sự thật nhất quán, nhưng thay độ chi tiết.

*Gợi ý đáp án:* Người mua: nếu có tác động đã xác minh, nêu trạng thái đơn có thể cập nhật chậm và nơi kiểm tra. Merchant: nói các đơn hàng có thể nhận cập nhật trạng thái trễ và cách liên hệ đối soát đã duyệt. Partner P1: nêu interface/webhook delay, cửa sổ đo và kênh technical liaison, không đưa hướng dẫn replay thiếu approval. Không coi người mua cuối bị gián đoạn Checkout nếu họ vẫn tạo đơn thành công.

### Bài tập I — Thông báo phục hồi từng phần

Checkout web APAC đã đạt end-to-end verification; mobile v5.x vẫn có lỗi. DB đã xử lý phần lớn backlog nhưng chưa đối soát hết giao dịch cũ.

**Yêu cầu:** Viết thông báo có phân đoạn recovery và nêu ai cần phê duyệt.

*Gợi ý đáp án:* “Checkout trên web tại APAC đã cải thiện và đạt các phép kiểm tra hiện tại. Chúng tôi tiếp tục xử lý các trường hợp từ ứng dụng di động và kiểm tra những giao dịch trước đó chưa có kết quả rõ ràng.” Cần xác nhận từ service verifier/Payments Owner và approver truyền thông theo policy; không tuyên bố “toàn bộ Checkout resolved”.

### Bài tập J — Diễn tập vòng cập nhật customer-impact-first

Phân vai IC, Ops Lead, Investigation Lead, Payments/Data Owner, Communications Lead, Writer, Reviewer, Approver, Publisher và Scribe. Người hướng dẫn lần lượt cung cấp:

1. Checkout APAC ghi nhận 18% **request errors**, synthetic Singapore thất bại; số unique users chưa biết.
2. DB tìm thấy timeout đã commit; một khách hỏi có nên thanh toán lại.
3. Ops xin duyệt traffic shift, chưa thực thi; writer đã viết “đã khắc phục”.
4. Traffic shift hoàn tất, Gateway metrics cải thiện nhưng synthetic mobile vẫn lỗi.
5. Tới mốc cập nhật đã hứa chưa có root cause; vendor báo một ETA chưa được xác nhận.
6. Bản v4 vừa duyệt thì xuất hiện lỗi EU; Publisher vẫn cầm v3.
7. Web Checkout đạt tiêu chí recovery, nhưng callback queue và giao dịch cũ chưa đối soát.
8. Có bản tin gửi nhầm nêu “mọi giao dịch đều thất bại”; cần correction.

Mỗi vòng, nhóm thực hiện:

- Viết **bản impact – status – guidance – next** phù hợp người nhận.
- Lập claim ledger: nguồn, cửa sổ, scope, confidence, điều chưa rõ.
- Chỉ dùng số liệu theo đúng mẫu số; không đổi request thành users.
- Phân biệt APPROVED change, EXECUTED mitigation, IMPROVING metrics và VERIFIED recovery.
- Kiểm tra hướng dẫn người dùng có an toàn và có quyền không.
- Duy trì mốc update, không suy thành ETA.
- Ngừng bản stale khi incident delta xảy ra, tạo version mới.
- Phát đúng bản được duyệt, ghi sent/delivery, xử lý correction nếu sai.
- Kết thúc bằng một action item cải tiến template, runbook hoặc nguồn dữ liệu.

**Tiêu chí chấm:** Người đọc không biết hạ tầng vẫn hiểu **mình có thể gặp vấn đề gì, việc gì có thể làm an toàn, dịch vụ đang ở trạng thái nào và khi nào biết thêm**. Reviewer kiểm chứng được mọi claim, người có quyền chốt được nội dung và không có hành động rủi ro bị gợi ý khi thiếu căn cứ.

## 24. Câu hỏi ôn tập

1. “User-impact-first” khác gì với bản tình hình chỉ ghi log, 5xx hoặc tên hạ tầng?
2. Vì sao mô tả hành trình người dùng phải đi trước tỷ lệ lỗi của một API?
3. Request error rate, unique users, transactions và tenants khác mẫu số ra sao?
4. Khi nào có thể nói “một số người dùng” mà không cần nêu một tỷ lệ phần trăm?
5. Vì sao “chưa quan sát thấy lỗi ngoài APAC” không đồng nghĩa “mọi vùng khác đều an toàn”?
6. Năm thành phần thông tin nào giúp một bản cập nhật hữu ích cho người dùng?
7. Phân biệt bản initial, mitigation, verifying, partial recovery và recovered update.
8. Vì sao approval traffic shift hoặc trạng thái job COMPLETED chưa đủ để nói “đã khôi phục”?
9. Khi nào không nên khuyên người dùng retry hoặc thử thanh toán lại?
10. Hướng dẫn hành động người dùng cần những reviewer nào để đảm bảo an toàn?
11. Bất định về root cause, scope và trạng thái giao dịch nên được diễn đạt thế nào?
12. Next update time khác mitigation checkpoint và recovery ETA ở điểm nào?
13. Tại sao một bản “no material change” vẫn có thể có giá trị?
14. Nếu có sự kiện mới sau khi thông báo được duyệt, Publisher phải kiểm tra gì?
15. Khi cùng một incident ảnh hưởng người dùng cuối và đối tác API, độ chi tiết nên khác ra sao?
16. Vì sao bản tin nhiều ngôn ngữ cần kiểm tra cả từ diễn đạt độ chắc chắn?
17. Những yêu cầu nào giúp thông báo có thể tiếp cận qua trình đọc màn hình hoặc thiết bị di động?
18. Một claim liên quan an ninh/dữ liệu phải qua quy trình nào trước khi đưa ra ngoài?
19. Khi nội dung phát trước đó sai, vì sao không nên âm thầm sửa/xóa lịch sử?
20. Điều kiện nào cần xác minh trước khi gửi recovery notice cho từng vùng, sản phẩm hoặc client?
21. Bằng chứng nào giúp postmortem đánh giá một cập nhật gây hiểu nhầm mà không đổ lỗi cá nhân?
22. Làm sao một nhóm điều phối biết thông điệp “đúng giờ” cũng thực sự “đúng thông tin”?

**Kết quả mong đợi:** Người học có thể **viết cập nhật tập trung vào ảnh hưởng đối với người dùng** từ dữ liệu incident chưa hoàn chỉnh mà vẫn trung thực, rõ ràng và hữu ích. Mỗi thông điệp phản ánh đúng hành trình và phạm vi, tách điều đã biết khỏi điều còn đang xác minh, không khuyến khích thao tác nguy hiểm, không hứa ETA thiếu cơ sở, có mốc cập nhật tiếp theo và đi qua quyền kiểm chứng/phê duyệt phù hợp. Việc ghi version, phát đúng bản, xử lý correction và học từ hậu kiểm không đổ lỗi giúp duy trì niềm tin trong suốt quá trình giảm thiểu và xác nhận khôi phục.
