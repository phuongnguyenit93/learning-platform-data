# Đánh giá số người dùng, khách hàng, khu vực và dịch vụ bị ảnh hưởng

Khi một cảnh báo xuất hiện, câu “checkout lỗi 10%” vẫn chưa đủ để Incident Commander (IC) đánh giá mức nghiêm trọng. Cần biết **10% của ai**, thuộc **hành trình nào**, trong **khoảng thời gian nào**, ở **những khu vực nào**, có bao nhiêu **khách hàng/tổ chức** bị tác động và những **dịch vụ phụ thuộc** nào đã phát sinh hậu quả thật. Một dịch vụ hạ tầng gặp lỗi không đồng nghĩa tất cả người dùng của mọi dịch vụ gọi nó đều bị ảnh hưởng; ngược lại, tỷ lệ lỗi toàn cầu nhỏ có thể che một nhóm khách hàng bị gián đoạn hoàn toàn.

Bài thuộc chương **Phân cấp và ưu tiên** trong module **DEVOPS_INCIDENT_MANAGEMENT**, phục vụ năng lực phát hiện, phân cấp, điều phối Incident Command, điều tra và giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi và cải tiến runbook. Trọng tâm là phương pháp **định lượng và xác nhận phạm vi ảnh hưởng (blast radius)** từ bốn góc nhìn: người dùng, khách hàng/tổ chức, khu vực và dịch vụ.

> **Nguyên tắc:** Đếm **đối tượng thực sự chịu hậu quả**, gắn với **hành trình nghiệp vụ** và **bằng chứng quan sát được**; tách rõ “đã xác nhận bị ảnh hưởng”, “có khả năng bị ảnh hưởng” và “đã xác minh không ảnh hưởng”. Đừng suy ra số người dùng chỉ từ số request lỗi hoặc số pod không khỏe.

Các ví dụ mã `SEV1–SEV4` và các con số trong bài chỉ để hướng dẫn cách đánh giá, **không phải ngưỡng severity chuẩn cho mọi tổ chức**. Quy tắc chính thức phải phù hợp với sản phẩm, hợp đồng, loại dữ liệu, SLO và quyền quyết định đã ban hành.

## 1. Phạm vi ảnh hưởng không phải một con số duy nhất

### 1.1. Bốn góc nhìn và câu hỏi tương ứng

| Chiều tác động | Đơn vị thường dùng | Cần trả lời | Ví dụ về sai lệch khi đo |
|---|---|---|---|
| **Người dùng** | Người dùng duy nhất, phiên, hành trình, thao tác hợp lệ | Bao nhiêu người không thể hoàn thành tác vụ, bị chậm hoặc nhận kết quả sai? | 5 lần retry của một người bị đếm là 5 người |
| **Khách hàng/tổ chức** | Tài khoản trả phí, doanh nghiệp, tenant, đối tác | Bao nhiêu khách hàng bị tác động, nhóm nào chịu ảnh hưởng toàn phần, có nghĩa vụ đặc thù nào? | 1 tenant được tính như 1 người dù tenant có hàng nghìn người dùng |
| **Khu vực** | Vùng người dùng, quốc gia, khu vực nghiệp vụ, vùng hạ tầng | Tác động tập trung ở đâu, vùng đó bị ảnh hưởng bao nhiêu phần trăm và có thể chuyển vùng không? | Dùng vị trí data center thay cho vị trí người dùng |
| **Dịch vụ** | Dịch vụ, API, hành trình phụ thuộc, thành phần hạ tầng | Dịch vụ nào trực tiếp lỗi, dịch vụ nào thực sự gây hại người dùng và dịch vụ nào mới có nguy cơ? | Đánh dấu mọi dịch vụ trong sơ đồ phụ thuộc là “down” |

Một sự cố có thể làm tăng error rate của 12 service nhưng chỉ làm gián đoạn **một** hành trình hiển thị cho khách hàng; cũng có thể chỉ có **một** database bị lỗi nhưng chặn hoàn toàn nhiều hành trình cốt lõi. Vì vậy, cần báo cáo **cả bốn chiều**, tránh lấy số lượng service làm thước đo thay cho trải nghiệm người dùng.

### 1.2. Phân biệt các tập “bị ảnh hưởng”

| Tập | Định nghĩa vận hành | Ví dụ |
|---|---|---|
| **Đã xác nhận bị ảnh hưởng (confirmed affected)** | Có bằng chứng người dùng/khách hàng/hành trình thật đã thất bại, chậm quá ngưỡng hoặc nhận kết quả sai | 850 người dùng duy nhất có ít nhất một lượt checkout thất bại do hệ thống |
| **Có khả năng bị ảnh hưởng (potentially affected)** | Có thể gặp hậu quả vì thuộc vùng lỗi, dùng phiên bản lỗi hoặc dữ liệu đi qua đường xử lý rủi ro nhưng chưa xác minh từng đối tượng | 4.000 người dùng của một phiên bản ứng dụng có feature flag lỗi |
| **Đã xác minh không bị ảnh hưởng (verified unaffected)** | Có phép kiểm tra phù hợp để loại trừ tác động trong phạm vi rõ ràng | Luồng thanh toán web ở vùng B đã qua synthetic và business metrics ổn định |
| **Chưa biết (unknown)** | Không có quan sát hoặc độ bao phủ chưa đủ để kết luận | Ứng dụng offline không gửi telemetry; một region mất log |

Không lấy tập **có thể bị ảnh hưởng** làm tập **đã xác nhận**; cũng không báo cáo `unknown = 0`. Khi truyền thông, có thể viết: “Đã xác nhận 850 người dùng gặp lỗi; tối đa 4.000 người trong phạm vi cần kiểm tra”. Phải ghi rõ điều kiện và phương pháp ước tính “tối đa”.

### 1.3. Severity gắn với hậu quả, priority gắn với hành động

Số đối tượng bị ảnh hưởng là đầu vào quan trọng của **severity**, nhưng phải kết hợp với **loại hậu quả** (mất khả dụng, độ trễ, sai/lộ/mất dữ liệu), **mức quan trọng của hành trình**, **thời lượng** và **khả năng khôi phục**. Một tenant chứa dữ liệu thiết yếu bị ghi sai có thể cần escalation rất cao dù chỉ có vài người dùng.

**Priority** thể hiện tính khẩn cấp của hành động: một lỗi đang tác động 0,2% người dùng nhưng sắp tự mở rollout lên 100% có thể cần **dừng rollout ngay**, dù severity hiện tại vẫn mô tả phạm vi đã quan sát. IC nên lưu hai quyết định và lý do riêng.

## 2. Đo người dùng bị ảnh hưởng: chọn đúng mẫu số

### 2.1. Chọn đơn vị theo câu hỏi đang trả lời

Giả sử một khách hàng bấm “Thanh toán” ba lần vì hai lần đầu timeout, lần cuối thành công. Các thước đo khác nhau:

- **Request lỗi:** có thể có hai hay nhiều request lỗi, tùy retry nội bộ.
- **Checkout attempt thất bại:** có thể là hai lần thử thất bại, nếu mỗi lần thử được định nghĩa thành một đơn vị riêng.
- **Người dùng gặp lỗi ít nhất một lần:** **một** người.
- **Người dùng không hoàn tất thanh toán:** có thể là **không**, nếu cuối cùng vẫn hoàn thành trong thời hạn chấp nhận được.
- **Người dùng bị chậm/bất tiện:** vẫn là **một** người, vì phải thử lại và chờ đợi.

Vì thế nên tách ít nhất ba chỉ số:

1. **Affected users:** số định danh người dùng duy nhất gặp ít nhất một hậu quả được định nghĩa trong cửa sổ.
2. **Blocked users:** số người không hoàn tất được hành trình trong thời hạn hữu ích, theo tiêu chí đã thống nhất.
3. **Affected journey attempts:** số lượt thực hiện hành trình đủ điều kiện gặp thất bại, chậm quá ngưỡng hoặc sai kết quả.

Trong sản phẩm không có đăng nhập, có thể dùng phiên, session ID hoặc định danh ẩn danh được cho phép, nhưng phải ghi giới hạn: một người dùng nhiều thiết bị có thể bị đếm nhiều lần, và nhiều người dùng cùng thiết bị có thể bị gộp. **Không khẳng định độ chính xác theo người duy nhất khi chỉ đo theo phiên**.

### 2.2. Công thức với điều kiện rõ ràng

Với hành trình `J`, cửa sổ `T` và tập người dùng đủ điều kiện `U(J,T)`:

```text
Số người dùng bị ảnh hưởng =
  COUNT(DISTINCT user_id)
  trên các user có >= 1 sự kiện hậu quả hợp lệ trong J, T

Tỷ lệ người dùng bị ảnh hưởng (%) =
  100 × số người dùng duy nhất bị ảnh hưởng
      / số người dùng duy nhất có cơ hội thực hiện J trong T

Tỷ lệ lượt thử bị ảnh hưởng (%) =
  100 × số journey attempts bị ảnh hưởng
      / tổng số journey attempts đủ điều kiện trong T
```

Hai tỷ lệ không thể dùng thay nhau. Một người dùng tạo 50 lần retry có thể đóng góp **một** vào tử số người dùng nhưng **nhiều** vào tử số lượt thử. Đồng thời mẫu số “có cơ hội thực hiện hành trình” cần được định nghĩa thực tế: thường là người đã bắt đầu/đủ điều kiện thực hiện `J` trong cửa sổ, không phải toàn bộ tài khoản từng đăng ký từ trước.

**Không dùng tổng MAU, tổng tài khoản hay tổng request toàn trang làm mẫu số mặc định** cho lỗi của một hành trình ngắn hạn. Nếu đợt lỗi ngăn người dùng mở ứng dụng trước khi telemetry được gửi, tập người dùng đủ điều kiện có thể bị đo thiếu; cần synthetic, log ở edge hoặc phản ánh hỗ trợ để bổ sung.

### 2.3. Chọn cửa sổ thời gian và đường cơ sở

Một tỷ lệ trong 5 phút giúp phát hiện sớm; 30 phút cho thấy tác động liên tục; thống kê 24 giờ có thể làm mờ outage ngắn nhưng nghiêm trọng. Với mỗi phép đo, lưu:

- Thời điểm bắt đầu thực tế được ước lượng và **cửa sổ quan sát** của chỉ số.
- Nhóm được tính vào mẫu số, điều kiện loại trừ (bot, test, lỗi nhập liệu hợp lệ), độ trễ ingestion và thời điểm cập nhật cuối.
- So sánh với **baseline tương ứng** theo giờ/ngày/vùng khi hành trình có tỷ lệ thất bại tự nhiên.
- Tình trạng dữ liệu thiếu: sự cố có làm mất log hoặc telemetry của chính nhóm bị ảnh hưởng không?
- Độ tin cậy: đo trực tiếp, ước tính từ mẫu hay dựa trên phản ánh.

Nếu 1.000 lượt thanh toán thất bại, cần tách **lỗi do hệ thống** khỏi thanh toán bị từ chối hợp lệ theo nghiệp vụ. Không tính mọi từ chối hợp lệ thành lỗi sản xuất.

### 2.4. Khi không quan sát được người dùng bị chặn từ đầu

Một trang đăng nhập không tải nổi có thể khiến người dùng chưa sinh `journey_id`. Nếu chỉ đếm phiên đã vào API, hệ thống sẽ báo sai tỷ lệ ảnh hưởng. Cần ghép bằng chứng từ **synthetic journey**, số lần truy cập edge/CDN, RUM đã lưu, telemetry của ứng dụng, hỗ trợ khách hàng và đường cơ sở lượt vào thường thấy. Kết luận nên nêu khoảng ước tính và phần chưa xác minh, ví dụ:

> “Xác nhận 620 phiên đăng nhập thất bại tại edge; ước tính thêm 150–400 phiên không tới được API dựa trên mức traffic nền. Số người dùng duy nhất chưa xác định do thiếu định danh tại edge.”

Khoảng ước tính phải có phương pháp và nguồn; không tùy ý làm đẹp bằng số chính xác giả.

## 3. Đánh giá khách hàng/tổ chức/tenant chịu ảnh hưởng

### 3.1. Làm rõ từ “khách hàng”

Trong hệ thống B2C, “khách hàng” có thể chính là một người dùng cuối. Trong B2B/SaaS, **một khách hàng** thường là tổ chức hoặc **tenant**, có từ vài đến hàng nghìn người dùng, nhiều vùng hoạt động và nhiều hợp đồng dịch vụ. Trong hệ thống tích hợp, “khách hàng” còn có thể là đối tác API.

Runbook nên định nghĩa một **customer identifier ổn định** phù hợp mô hình kinh doanh. Đừng cộng số người dùng và số tổ chức vào một chỉ số vì đơn vị khác nhau.

| Chỉ số khách hàng | Mục đích | Ví dụ |
|---|---|---|
| **Số tenant bị ảnh hưởng** | Phạm vi tổ chức đã gặp hậu quả | 18/500 tenant có ít nhất một giao dịch thất bại do sự cố |
| **Tỷ lệ người dùng bị ảnh hưởng bên trong tenant** | Phát hiện một khách hàng bị outage toàn phần | 100% người dùng có cơ hội đăng nhập của tenant A không đăng nhập được |
| **Tỷ lệ giao dịch bị ảnh hưởng bên trong tenant** | Hiểu tác động với khách hàng có giao dịch lớn | 72% đơn hàng của tenant B lỗi, dù tỷ lệ toàn cầu chỉ 1,1% |
| **Khách hàng trọng yếu hoặc nghĩa vụ riêng** | Xác định hậu quả theo hợp đồng, hạn nghiệp vụ, loại dữ liệu | Một đối tác phải hoàn thành đối soát trước giờ đóng sổ |
| **Mức tập trung doanh thu/giao dịch** | Bổ sung bối cảnh kinh doanh khi có dữ liệu được phép sử dụng | 3 tenant bị ảnh hưởng chiếm tỷ trọng giao dịch lớn |

Nhãn “khách hàng quan trọng” phải có **tiêu chí định nghĩa trước** theo chính sách nghiệp vụ, không dựa trên địa vị người gửi cảnh báo. Tính trọng yếu của hành trình và nghĩa vụ có thể khiến severity cao dù số tenant nhỏ, nhưng IC vẫn cần bằng chứng.

### 3.2. Hai lát cắt cho mỗi tenant

Để tránh sai lệch, trong triage nên ghi cả:

- **Tác động tuyệt đối:** 120 người dùng duy nhất của tenant A gặp lỗi.
- **Tác động tương đối trong tenant:** 120/130 người dùng đủ điều kiện của tenant A bị ảnh hưởng, tức khoảng 92,3%.

So sánh với tenant B có 300/20.000 người dùng bị ảnh hưởng (1,5%). Tenant B nhiều người bị lỗi hơn về số tuyệt đối, nhưng tenant A gần như mất toàn bộ hành trình. Hai trường hợp cần đánh giá theo cùng bộ tiêu chí có xét nghĩa vụ và hậu quả.

### 3.3. Gộp các tenant đúng cách

Một tổ chức có thể có nhiều tenant hoặc một tenant có nhiều môi trường; cấu trúc cây khách hàng cần được định nghĩa trước. Nếu đếm “số khách hàng pháp nhân” thì phải quy các tenant về cùng tổ chức theo phép ánh xạ có hiệu lực tại thời điểm sự cố. Nếu không có ánh xạ đáng tin, báo cáo trung thực là **tenant bị ảnh hưởng**, chưa gọi đó là số tổ chức độc lập.

Trong dữ liệu đa tenant, không đưa danh sách khách hàng, số hợp đồng hoặc thông tin nhạy cảm lên kênh incident công khai. Dùng tổng hợp hoặc mã tham chiếu được kiểm soát quyền.

## 4. Đánh giá khu vực: địa lý của ai và hệ thống nào?

### 4.1. Phân biệt ít nhất bốn loại “khu vực”

| Loại khu vực | Ý nghĩa | Khi nào dùng |
|---|---|---|
| **Vùng của người dùng** | Địa lý/nhóm thị trường mà người dùng hoạt động, theo dữ liệu được phép và có độ tin cậy phù hợp | Truyền thông tác động thực tế và hỗ trợ khách hàng |
| **Vùng triển khai hạ tầng (cloud region/AZ)** | Nơi compute, database hoặc mạng phục vụ đang lỗi | Điều tra nguyên nhân, failover và khống chế |
| **Vùng định tuyến/edge** | Điểm CDN/POP/load balancer đã nhận request | Phân tích đường đi, nhưng không nhất thiết là nơi người dùng sống |
| **Vùng nghiệp vụ/hợp đồng** | Nhóm thị trường, đơn vị vận hành hoặc lãnh thổ theo cam kết | Xác định tác động doanh nghiệp và nghĩa vụ thông báo |

Ví dụ người dùng ở Singapore truy cập qua POP tại Tokyo rồi đến cơ sở dữ liệu ở Sydney. Sự cố cloud region Sydney không có nghĩa chỉ người dùng Australia chịu ảnh hưởng. Ngược lại, tỷ lệ lỗi tại POP Tokyo có thể ảnh hưởng nhiều quốc gia. Mỗi biểu đồ cần nêu **thuộc tính phân vùng nào** đang được sử dụng.

Nếu không thể xác định vị trí người dùng đáng tin hoặc hợp lệ, dùng nhóm `unknown_region`. Không suy địa chỉ cá nhân từ thông tin không cần thiết cho triage.

### 4.2. Luôn báo cáo tỷ lệ trong vùng và tỷ lệ toàn cầu

Một chỉ số toàn cầu ổn có thể che vùng bị lỗi gần như hoàn toàn. Ví dụ:

| Vùng phục vụ người dùng | Checkout attempts đủ điều kiện | Lượt lỗi do hệ thống | Tỷ lệ lỗi trong vùng |
|---|---:|---:|---:|
| Đông | 8.000 | 2.400 | 30,0% |
| Tây | 12.000 | 240 | 2,0% |
| Trung tâm | 5.000 | 50 | 1,0% |
| **Tổng** | **25.000** | **2.690** | **10,76%** |

Trong khi tỷ lệ toàn cầu `2.690 / 25.000 = 10,76%`, riêng vùng Đông có **30%** lượt thử thất bại. Nếu vùng Đông có một tenant chiếm phần lớn giao dịch, cần phân tiếp theo tenant. Đừng dùng **trung bình đơn giản** của 30%, 2% và 1% (= 11%) để suy tỷ lệ toàn cầu: phải lấy tổng tử số/tổng mẫu số có cùng định nghĩa. Kết quả trung bình đơn giản ở đây tình cờ gần, nhưng không phải phép tính đúng.

Khi đưa số liệu lên dashboard, nên hiển thị cả **tử số, mẫu số, tỷ lệ, số lượng mẫu và thời gian cập nhật**. Một vùng có 1/1 lượt lỗi trong 5 phút là 100%, nhưng bằng chứng yếu hơn vùng có 2.400/8.000 lượt lỗi; cần xem thêm số tuyệt đối, telemetry và tác động tới khách hàng.

### 4.3. Đếm người dùng duy nhất qua nhiều vùng

Người dùng có thể di chuyển, bị điều hướng sang vùng dự phòng hoặc đăng nhập qua nhiều thiết bị; một tenant cũng có thể hoạt động tại nhiều vùng. **Không cộng các số DISTINCT của từng vùng để suy số DISTINCT toàn cầu.**

Trong ví dụ trên, giả sử số người dùng bị ảnh hưởng đã xác nhận theo vùng lần lượt là 900, 150 và 40. Tổng các lát cắt là `900 + 150 + 40 = 1.090` lượt đếm theo vùng. Nếu kiểm tra theo ID cho thấy **40 người được tính đúng hai lần ở hai vùng**, không có trường hợp được tính ba lần, thì số người duy nhất toàn cục là `1.090 - 40 = 1.050`. Nếu có giao nhau ba vùng, phải dùng phép **hợp tập hợp** với ID hoặc phương pháp tính cardinality hợp lệ; không đơn giản trừ số trùng một lần.

Tương tự, nếu có 35, 12 và 3 tenant bị ảnh hưởng theo ba vùng, tổng là 50 lượt đếm theo vùng; 5 tenant xuất hiện đúng hai vùng, không có trường hợp ở ba vùng thì số tenant độc lập là **45**, không phải 50.

**Quy tắc:** số liệu theo vùng hữu ích cho phát hiện và điều phối; **số duy nhất toàn cục phải tính trực tiếp trên tập hợp có định danh hoặc phép ước lượng có sai số nêu rõ**.

### 4.4. Vùng chuyển tiếp và tình huống failover

Trong quá trình chuyển vùng, số request tại vùng gốc có thể giảm về 0 và tỷ lệ lỗi nhìn tốt hơn chỉ vì traffic đã được chuyển đi. Cần kiểm tra **tác vụ người dùng có thật sự hoàn thành tại vùng đích không**, hệ thống đích có đủ năng lực không, dữ liệu có đồng bộ đúng không và liệu một nhóm đang bị bỏ rơi do routing.

Nếu dùng CDN cache hoặc hàng đợi, trạng thái vùng backend phục hồi chưa chứng minh người dùng nhận lại nội dung chính xác. Với ảnh hưởng xuyên biên giới hoặc liên quan thông tin nhạy cảm, phối hợp theo quy trình về dữ liệu và hợp đồng; không suy ra nghĩa vụ cụ thể chỉ từ mã vùng.

## 5. Đánh giá dịch vụ bị ảnh hưởng: từ đồ thị phụ thuộc đến hành trình

### 5.1. Phân biệt “dịch vụ lỗi” và “dịch vụ gây tác động”

Với Incident Command, bảng trạng thái dịch vụ nên có ít nhất ba nhãn:

- **Lỗi trực tiếp (directly impaired):** có bằng chứng service không đáp ứng tiêu chí kỹ thuật hoặc nghiệp vụ của chính nó.
- **Đã chịu tác động dây chuyền (confirmed downstream impact):** service/hành trình khác đã có bằng chứng thất bại hoặc suy giảm do phụ thuộc.
- **Có nguy cơ chịu tác động (at risk):** phụ thuộc vào thành phần lỗi nhưng chưa có bằng chứng tác động vì có cache, đường dự phòng, giới hạn traffic hoặc cơ chế giảm thiểu.

Ví dụ một bộ xử lý thanh toán bị timeout có thể làm checkout thất bại, nhưng trang danh mục vẫn phục vụ nhờ cache và không bị ảnh hưởng. Không đưa trang danh mục vào danh sách “down” chỉ vì cùng dùng một cơ sở hạ tầng ở tầng sâu.

### 5.2. Vẽ đồ thị phụ thuộc và điểm rẽ

```mermaid
flowchart LR
    U["Người mua hàng"] --> W["Web/Mobile"]
    W --> C["Checkout API"]
    W --> S["Tìm kiếm/danh mục"]
    C --> O["Order Service"]
    C --> P["Payment Orchestrator"]
    C --> I["Inventory Service"]
    P --> G["Cổng thanh toán bên ngoài"]
    O --> D["Cơ sở dữ liệu đơn hàng"]
    I --> Q["Cơ sở dữ liệu tồn kho"]
    G -. "Timeout có thể lan về checkout" .-> C
```

Đồ thị chỉ là ví dụ phụ thuộc. Từ đây, người điều tra xác minh:

1. **Cạnh nào đang hoạt động?** Có circuit breaker, caching, fallback hoặc retry nào thay đổi đường đi?
2. **Dịch vụ nào hỏng thật?** Không chỉ “có kết nối” mà request/tác vụ thực tế có thất bại?
3. **Hành trình nào dùng đường hỏng?** Thanh toán có thể lỗi nhưng xem danh mục vẫn khỏe.
4. **Có tác động dữ liệu không?** Checkout retry có tạo đơn trùng, hoặc timeout xảy ra sau khi bên thanh toán đã trừ tiền?
5. **Lưu lượng và phạm vi nào đi qua đường đó?** Chỉ canary, tenant đặc biệt hay toàn bộ vùng?

Một service có nhiều người gọi chưa chắc có blast radius lớn nếu fallback xử lý được phần lớn traffic. Ngược lại, một dependency nhỏ nằm trên **đường tới hạn** của đăng nhập hoặc thanh toán có thể có hậu quả lớn.

### 5.3. Ước lượng blast radius khi chưa có telemetry đủ

Giả sử payment orchestrator lỗi ở 60% request đi qua một endpoint, nhưng chỉ 35% checkout attempts sử dụng endpoint đó. Nếu **giả định** lưu lượng phân bố tương đối đồng đều và mỗi attempt đi qua endpoint tối đa một lần, có thể ước lượng ban đầu:

```text
Tỷ lệ checkout attempts có nguy cơ lỗi
≈ tỷ lệ checkout dùng dependency × tỷ lệ lỗi dependency
≈ 35% × 60% = 21%
```

**21% là ước lượng có điều kiện, không phải tác động đã xác nhận.** Retry, fallback, khách hàng phân tổ không đồng đều, request bị loại khỏi mẫu và thất bại chỉ ở bước phụ có thể làm tỷ lệ thực tế khác nhiều. Sau khi có journey outcome, ưu tiên số liệu trực tiếp thay cho phép nhân giả định.

Không cộng `60% + 35%`; không nhân nhiều phần trăm tùy tiện nếu các sự kiện phụ thuộc nhau. Nếu dependency chung phục vụ nhiều hành trình, phải khử trùng tập người dùng/hành trình để không đếm lặp giữa các service.

### 5.4. Bảng dịch vụ có căn cứ cho IC

| Thành phần | Quan sát kỹ thuật | Trạng thái tác động | Bằng chứng người dùng |
|---|---|---|---|
| Payment Orchestrator | Timeout tăng trong vùng Đông | Lỗi trực tiếp | 2.400/8.000 checkout attempts thất bại trong vùng |
| Checkout API | Nhiều request nhận lỗi từ payment dependency | Đã chịu tác động dây chuyền | Journey checkout lỗi khi hoàn tất giao dịch |
| Order Service | API ổn, có rủi ro đơn pending | Có nguy cơ; cần kiểm tra dữ liệu | Chưa xác nhận đơn trùng, backlog đang đối soát |
| Search Service | Truy vấn và synthetic ổn định | Chưa thấy tác động | Người dùng vẫn tìm kiếm thành công |
| Notification Service | Queue có độ trễ tăng nhẹ | Đang xác minh | Chưa có bằng chứng thông báo trễ vượt hạn nghiệp vụ |

Trường “trạng thái” cần cập nhật theo bằng chứng: `at risk` có thể chuyển sang `confirmed impacted` khi phát hiện giao dịch pending, hoặc sang `verified unaffected` sau phép kiểm tra đủ tin cậy.

## 6. Ví dụ tổng hợp: đối chiếu bốn chiều trong một incident

Giả sử một phiên bản payment orchestrator mới gây lỗi checkout trong 10 phút. Dữ liệu minh họa đã khử retry ở cấp journey attempts; các số người dùng/tenant được tính theo ID xuyên vùng:

| Chỉ số | Kết quả | Cách diễn giải |
|---|---:|---|
| Checkout attempts đủ điều kiện | 25.000 | Mẫu số cho tỷ lệ lượt thử |
| Checkout attempts thất bại do hệ thống | 2.690 | **10,76%** lượt thử bị ảnh hưởng |
| Người dùng duy nhất có checkout đủ điều kiện | 11.000 | Mẫu số cho tỷ lệ người dùng |
| Người dùng duy nhất gặp ít nhất một lỗi | 1.050 | **Khoảng 9,55%** người dùng đủ điều kiện |
| Tenant có giao dịch checkout trong cửa sổ | 250 | Mẫu số tổ chức hoạt động trong hành trình |
| Tenant xác nhận có ít nhất một lỗi | 45 | **18%** tenant hoạt động có ảnh hưởng |
| Tỷ lệ lỗi cao nhất theo vùng | 30% ở vùng Đông | Không được làm mờ bằng trung bình toàn cục |
| Dịch vụ lỗi trực tiếp | Payment Orchestrator | Có timeout tại dependency |
| Hành trình đã xác nhận tác động | Checkout | Người dùng không hoàn tất thanh toán |
| Dịch vụ có thể chịu hậu quả tiếp | Order/Notification | Cần kiểm tra đơn pending, trùng và thông báo trễ |

Phép tính `1.050 / 11.000 × 100% ≈ 9,55%` khác `2.690 / 25.000 × 100% = 10,76%` vì một người có thể có nhiều attempts. Việc 45 tenant bị ảnh hưởng không chứng minh tất cả người dùng của 45 tenant đều thất bại. Với mỗi tenant trọng yếu cần đo riêng tỷ lệ trong tổ chức.

Có thể tổng hợp cho IC:

> **09:20 ICT — Đang ứng cứu lỗi checkout**
>
> **Đã xác nhận:** 2.690/25.000 lượt thử checkout thất bại trong 10 phút (10,76%), ảnh hưởng 1.050/11.000 người dùng duy nhất có thao tác đủ điều kiện (khoảng 9,55%) và 45/250 tenant hoạt động (18%). Vùng Đông có tỷ lệ lỗi cao nhất: 2.400/8.000 (30%).
>
> **Dịch vụ:** Payment Orchestrator lỗi trực tiếp; checkout đã chịu tác động; trạng thái dữ liệu đơn hàng và notification chưa xác minh đầy đủ.
>
> **Giới hạn quan sát:** Chưa khẳng định số người hoàn toàn không thể hoàn tất sau retry; chưa xác minh số người mất telemetry trước khi vào API.
>
> **Hành động:** IC điều phối rollback, đội payment xác nhận phục hồi giao dịch, chủ Order đối soát đơn pending/trùng, đầu mối truyền thông cập nhật theo runbook.

Severity được gán theo **quy tắc tổ chức** xét tác động người dùng, hành trình thanh toán, thời lượng, dữ liệu và nghĩa vụ khách hàng; không thể tự kết luận một mức cố định chỉ từ các tỷ lệ trên. Priority rollback có thể khẩn cấp hơn việc điều tra nguyên nhân gốc trong lúc lỗi còn diễn ra.

## 7. Quy trình triage đo phạm vi ảnh hưởng

### 7.1. Các bước trong lần đánh giá đầu

```mermaid
flowchart TD
    A["Nhận cảnh báo hoặc phản ánh"] --> B["Xác định hành trình, cửa sổ thời gian và bằng chứng"]
    B --> C["Đo lượt thử lỗi và người dùng duy nhất"]
    C --> D["Phân tổ theo tenant/khách hàng, vùng người dùng, nền tảng"]
    D --> E["Đối chiếu service map và xác nhận tác động dây chuyền"]
    E --> F["Ghi confirmed, potential, unknown và độ tin cậy"]
    F --> G["IC phân cấp severity sơ bộ, chọn hành động giảm thiểu"]
    G --> H["Mitigate, quan sát lại và xác minh phục hồi"]
    H --> I{"Phạm vi hoặc hậu quả còn thay đổi?"}
    I -->|"Có"| B
    I -->|"Không"| J["Cập nhật truyền thông, lưu timeline và hậu kiểm"]
```

**Bước 1 — Chọn hành trình:** thay “lỗi Redis” bằng “đăng nhập bị treo cho những người dùng phải tải phiên từ Redis”; xác định chiều tác động (không khả dụng, chậm, kết quả sai), bắt đầu từ khi nào và ai báo.

**Bước 2 — Đo các số tuyệt đối/tỷ lệ:** số lượt thử đủ điều kiện, số lỗi do hệ thống, số người dùng duy nhất, tỷ lệ trong từng nhóm. Dùng cùng cửa sổ hoặc ghi rõ nếu không cùng cửa sổ.

**Bước 3 — Phân tổ khách hàng và địa lý:** xem tenant nào bị ảnh hưởng toàn phần, vùng nào bị lệch hẳn so với baseline, dữ liệu của vùng nào đang thiếu.

**Bước 4 — Xác minh dependency:** ghép trace, metric và trạng thái của hành trình. Tách dịch vụ lỗi trực tiếp, đã chịu tác động, đang có nguy cơ hoặc đã kiểm tra không tác động.

**Bước 5 — Chốt bằng chứng tạm thời:** IC xác nhận phạm vi ước lượng, severity theo chính sách, độ tin cậy và các điều chưa biết; chỉ định người/điều kiện cập nhật. Nếu có dấu hiệu mất dữ liệu hoặc phơi nhiễm thông tin, kích hoạt nhánh chuyên biệt, không đợi biết hết số người dùng.

**Bước 6 — Giảm thiểu và theo dõi:** sau rollback/cắt traffic/failover, đo lại **người dùng thực sự hoàn thành hành trình**, không chỉ service health. Xác nhận queue/backlog, tính đúng đắn và tác động tồn dư theo runbook.

### 7.2. Truy vấn SQL minh họa để đếm đúng

Ví dụ một bảng sự kiện đã được chuẩn hóa **mỗi dòng là một checkout attempt đủ điều kiện**, có định danh journey, người dùng, tenant, vùng người dùng, thời điểm và cờ lỗi thuộc phạm vi dịch vụ. SQL minh họa:

```sql
WITH eligible AS (
    SELECT
        journey_id,
        user_id,
        tenant_id,
        user_region,
        system_failure
    FROM checkout_journey_events
    WHERE occurred_at >= :window_start
      AND occurred_at < :window_end
      AND is_eligible = TRUE
)
SELECT
    user_region,
    COUNT(DISTINCT journey_id) AS eligible_attempts,
    COUNT(DISTINCT CASE
        WHEN system_failure = TRUE THEN journey_id
    END) AS failed_attempts,
    COUNT(DISTINCT user_id) AS eligible_users,
    COUNT(DISTINCT CASE
        WHEN system_failure = TRUE THEN user_id
    END) AS affected_users,
    COUNT(DISTINCT CASE
        WHEN system_failure = TRUE THEN tenant_id
    END) AS affected_tenants
FROM eligible
GROUP BY user_region;
```

Đây là mẫu **đọc dữ liệu**, không phải truy vấn sẵn để chạy tại production. Trước khi sử dụng cần xác minh mô hình sự kiện: nếu một attempt có nhiều dòng/trạng thái, phải chuẩn hóa về kết quả cuối hoặc đánh dấu hậu quả đã định nghĩa trước khi đếm; nếu có `NULL user_id`, COUNT DISTINCT bỏ qua các định danh đó; nếu người dùng đổi vùng, tổng `affected_users` theo từng vùng **không bằng** số duy nhất toàn cục.

Để tính số duy nhất toàn cục, thực hiện thêm truy vấn `COUNT(DISTINCT user_id)` **không `GROUP BY user_region`**, dùng cùng điều kiện và cùng cửa sổ. Nếu ID không ổn định hoặc dữ liệu là mẫu, nêu sai số/phạm vi thay vì báo cáo chính xác tuyệt đối.

### 7.3. Mẫu ghi nhận incident dạng cấu trúc

```yaml
incident_id: INC-SCOPE-EXAMPLE
state: investigating
journey: checkout
window: "09:10-09:20 ICT"
scope:
  attempt_based:
    eligible: 25000
    failed_due_to_system: 2690
    failure_percent: 10.76
  user_based:
    eligible_unique: 11000
    confirmed_affected_unique: 1050
    affected_percent: 9.55
    identity_method: "distinct stable user_id across regions"
  customer_based:
    active_tenants: 250
    affected_tenants_unique: 45
  worst_region:
    user_region: "East"
    eligible_attempts: 8000
    failed_attempts: 2400
    failure_percent: 30.0
services:
  directly_impaired: [payment-orchestrator]
  confirmed_downstream: [checkout-api]
  at_risk: [order-service, notification-service]
confidence: medium
unknowns:
  - "Số người hoàn toàn bị chặn sau retry"
  - "Phạm vi người dùng không gửi được telemetry"
  - "Trạng thái đơn hàng pending hoặc trùng"
next_action: "Rollback có kiểm soát và đối soát giao dịch"
next_review: "Sau khi xác minh tỷ lệ checkout thành công"
```

Mẫu chỉ nhằm **minh họa các trường cần phân biệt**. Trong thực tế nên lưu query/dashboard snapshot, thời điểm số liệu, owner và số phiên bản cấu hình dùng khi phân cấp. Không chia sẻ các định danh người dùng/tenant thô trên kênh rộng khi không cần thiết.

## 8. Sáu tình huống khiến phạm vi dễ bị đánh giá sai

### Tình huống A — Một vùng nhỏ ngừng hoàn toàn

Một khu vực chiếm 1,5% tổng lưu lượng quốc tế. Trong 20 phút, 98% phiên đăng nhập đủ điều kiện của khu vực đó thất bại; toàn cầu vẫn có khoảng 98,5% phiên thành công.

**Đánh giá:** phải ghi khu vực đó **gần như outage toàn phần**, số người dùng duy nhất và số tenant trong khu vực; không hạ severity chỉ vì global success cao. Nếu đây là vùng phục vụ hợp đồng hoặc tác vụ trọng yếu, cần đánh giá hậu quả cụ thể. **Xác nhận khôi phục** phải dựa trên phiên đăng nhập thật/synthetic trong vùng, không chỉ biểu đồ toàn cầu.

### Tình huống B — Một tenant bị ảnh hưởng, hàng nghìn người dùng

Một tenant của tổ chức lớn có 4.500 người dùng hoạt động; 4.200 người không thể dùng ứng dụng. Các tenant còn lại ổn định. Dashboard “1/900 tenant có lỗi” trông nhỏ.

**Đánh giá:** vừa ghi 1/900 tenant vừa ghi **4.200/4.500 người dùng** trong tenant bị ảnh hưởng; xem tác động chức năng, cam kết và hạn nghiệp vụ. Không đánh đồng số tenant nhỏ với severity thấp.

### Tình huống C — Cảnh báo nhiều service nhưng trải nghiệm chưa giảm

Một cluster cache bị lỗi làm 15 dịch vụ phát cảnh báo tăng miss rate. Các dịch vụ có fallback sang dữ liệu gốc; telemetry end-to-end và synthetic journey vẫn trong ngưỡng, chưa có bằng chứng dữ liệu sai.

**Đánh giá:** 15 dịch vụ có tín hiệu hạ tầng, nhưng **chưa xác nhận 15 dịch vụ gây ảnh hưởng người dùng**. Ghi rõ rủi ro tải lên database và theo dõi capacity. Severity theo tác động đã thấy; priority của hành động ngăn quá tải có thể cao nếu fallback sắp vượt năng lực.

### Tình huống D — Retry làm tăng request lỗi giả tạo

Có 30.000 request thất bại trong 5 phút, nhưng phần lớn đến từ 150 người dùng đã retry tự động hàng trăm lần. Khoảng 120 người cuối cùng hoàn thành, 30 người không hoàn tất trước hạn.

**Đánh giá:** báo riêng **request lỗi**, **150 người có trải nghiệm lỗi**, **30 người bị chặn** và thời gian chờ của 120 người còn lại. Không báo “30.000 người dùng bị ảnh hưởng”. Kiểm tra retry storm có làm lan lỗi sang dịch vụ khác không.

### Tình huống E — Mất telemetry ở vùng bị lỗi

Sau một sự cố mạng, traffic đo ở vùng A giảm gần 0 và tỷ lệ lỗi của region đó bất ngờ trở nên “0%” vì không còn request đến backend. Synthetic từ phía người dùng vẫn thất bại, bộ phận hỗ trợ ghi nhận không truy cập được.

**Đánh giá:** mẫu số backend giảm do **mất quan sát**, không chứng minh dịch vụ khỏe. Ghi vùng A là tác động chưa lượng hóa đầy đủ, dùng dữ liệu edge, synthetic và baseline để ước lượng, đặt owner khôi phục đo lường và duy trì escalation theo bằng chứng người dùng.

### Tình huống F — Failover thành công nhưng người dùng vẫn có đơn pending

Primary database tại vùng A lỗi; dịch vụ chuyển sang vùng B trong 3 phút và HTTP 5xx quay lại mức nền. Tuy nhiên 800 đơn đã nhận trước failover chưa được xác nhận trạng thái, một số đã thu tiền.

**Đánh giá:** tính sẵn sàng kỹ thuật đã phục hồi phần lớn nhưng **tác động nghiệp vụ vẫn tồn tại**. Báo số người/tenant liên quan đến 800 đơn theo ID sau đối soát, không mặc định có 800 người khác nhau. Chỉ xác nhận hồi phục toàn diện khi đơn, tiền và trạng thái được kiểm chứng hoặc có xử lý tồn dư được phê duyệt.

## 9. Độ tin cậy, sai số và cách báo cáo khi thiếu dữ liệu

### 9.1. Các nguồn sai lệch thường gặp

| Nguồn sai lệch | Biểu hiện | Cách kiểm soát |
|---|---|---|
| **Retry và fan-out request** | Một journey tạo hàng chục request, tỷ lệ ảnh hưởng bị thổi phồng | Đếm theo journey ID, user ID; giữ request-level metrics để điều tra riêng |
| **Định danh thay đổi** | Một người dùng đi qua hai vùng/thiết bị bị đếm nhiều lần | Dùng stable ID được phép, khử trùng xuyên vùng; nêu giới hạn anonymous |
| **Thiếu telemetry** | Vùng lỗi mất log, tỷ lệ lỗi giảm giả | Kiểm tra freshness/volume, đối chiếu edge, synthetic và support |
| **Sampling và ingestion lag** | Một nhóm ít được ghi log; số liệu cập nhật trễ | Ghi sampling, thời điểm đo, khoảng tin cậy/ước lượng khi cần |
| **Mẫu số không đúng** | Tỷ lệ lỗi tính trên mọi API thay vì checkout attempts | Định nghĩa eligible journey; loại traffic test/bot hợp lý |
| **Trùng khách hàng giữa tenant/vùng** | Cộng các nhóm cho ra số tổ chức sai | Đếm unique theo pháp nhân/tenant phù hợp; không cộng DISTINCT phân tổ |
| **Hợp đồng/nhóm đặc biệt** | Outage toàn phần của một đối tác bị pha loãng | Báo cả tỷ lệ trong nhóm và ý nghĩa nghiệp vụ |
| **Hệ thống phụ thuộc có fallback** | Dự đoán toàn bộ downstream “down” | Xác minh outcome người dùng và trạng thái fallback thực tế |

### 9.2. Cách gắn độ tin cậy vào kết luận

Có thể dùng mức độ tin cậy minh họa:

- **Cao:** định nghĩa mẫu rõ, đo trực tiếp, các nguồn độc lập nhất quán, đủ phân tổ và không có khoảng trống quan sát đáng kể.
- **Trung bình:** có một số ước tính hoặc thiếu mẫu nhỏ, nhưng vẫn đủ căn cứ cho quyết định sơ bộ.
- **Thấp/chưa xác định:** mất telemetry, sai số lớn, thiếu định danh hoặc mới có phản ánh không đại diện; cần người kiểm chứng và mốc cập nhật.

Độ tin cậy **không thay thế severity**. Một outage tiềm ẩn nghiêm trọng với độ tin cậy thấp cần điều tra và có thể phân cấp tạm thời thận trọng, không tự động thành SEV4. Đồng thời không trình bày con số ước lượng như số người dùng đã xác nhận.

### 9.3. Truyền thông theo cấu trúc dễ kiểm tra

Một báo cáo ngắn nên có trật tự: **hành trình → thời gian → người dùng → khách hàng → vùng → dịch vụ → hậu quả → điều chưa biết → hành động → cập nhật tiếp theo**.

Ví dụ:

> “Từ 14:02 đến 14:17 ICT, tính năng đăng nhập mobile tại vùng Đông bị gián đoạn. Đã xác nhận 1.100 người dùng duy nhất gặp lỗi trên 4.000 người dùng đủ điều kiện của vùng (27,5%), thuộc 23 tenant. Các vùng khác chưa có bằng chứng chịu ảnh hưởng theo telemetry hiện có; tỷ lệ mất log ở một tuyến edge đang xác minh. Login API lỗi trực tiếp, dịch vụ báo cáo dùng token có nguy cơ bị kéo theo nhưng chưa xác nhận. Đội trực đã rollback; IC cập nhật lại sau khi synthetic và tỷ lệ đăng nhập thành công ổn định.”

Cách viết này giúp stakeholder hiểu **ai bị ảnh hưởng và căn cứ nào hỗ trợ kết luận**, thay vì chỉ đọc một mã SEV hoặc danh sách host lỗi.

## 10. Xác nhận khôi phục theo đúng từng chiều

Sau mitigation, cần kiểm chứng theo **cùng hành trình, cùng lát cắt và cùng đơn vị** đã dùng để phân cấp:

| Chiều | Điều kiện cần kiểm tra | Bằng chứng |
|---|---|---|
| **Người dùng** | Người bị chặn có thể hoàn thành hành trình; số người mới gặp lỗi giảm về baseline | End-to-end journey SLI, RUM, synthetic, phản ánh xác minh |
| **Khách hàng** | Các tenant bị ảnh hưởng hoạt động đúng, không còn một nhóm bị outage toàn phần | SLI theo tenant và xác nhận nghiệp vụ với nhóm quan trọng |
| **Khu vực** | Từng vùng bị ảnh hưởng đã khôi phục và có đủ lưu lượng quan sát | SLI theo vùng người dùng, edge health, lưu lượng, thử nghiệm sau failover |
| **Dịch vụ** | Dependency và các downstream đã hồi phục hoặc hoạt động qua fallback an toàn | Trace/metric service, trạng thái circuit breaker, backlog và dữ liệu |
| **Tính đúng đắn** | Không còn giao dịch sai/trùng, dữ liệu pending đã đối soát hoặc có remediation được duyệt | Reconciliation theo transaction ID, kiểm tra bất biến |
| **Theo dõi ổn định** | Không tái phát trong khoảng theo dõi của runbook | Dashboard nhiều cửa sổ, error budget và timeline |

Một dashboard tổng thể phục hồi chưa đủ để đóng incident nếu còn **một vùng, một tenant hoặc một hành trình bị ảnh hưởng nặng**. Cũng không được coi service “green” là bằng chứng giao dịch đã đúng sau retry/failover. Nếu quy trình cho phép chuyển hậu quả tồn dư sang công việc dài hạn, ghi rõ owner, thời hạn và tiêu chí đóng.

## 11. Diễn tập, hậu kiểm và cải tiến runbook

### 11.1. Bài tập tabletop đề xuất

Hãy đưa cho nhóm ứng cứu bốn bảng: metric request-level, metric journey-level, danh sách tenant và sơ đồ phụ thuộc. Trong 10 phút đầu chỉ cung cấp số request tổng. Sau đó đưa thêm sự kiện “đông đảo người dùng ở một vùng không kết nối được”, cuối cùng xuất hiện bằng chứng “một số đơn pending có thể đã thu tiền”.

Người tham gia cần thực hiện:

1. Chỉ ra **mẫu số nào sai** khi dùng request làm đại diện cho người dùng.
2. Tách **confirmed/potential/unknown**, nêu phép kiểm tra để thu hẹp từng tập.
3. Tính **số unique toàn cục** khi người dùng/tenant xuất hiện ở nhiều vùng.
4. Phân biệt **dịch vụ lỗi trực tiếp** và **dịch vụ phụ thuộc mới có nguy cơ**.
5. Đề xuất severity có căn cứ, priority thao tác ngăn thiệt hại, người phụ trách và nhịp cập nhật.
6. Xác định bằng chứng để khẳng định phục hồi ở vùng bị lỗi và tính đúng đắn giao dịch.

Các câu trả lời khác nhau là tín hiệu cho thấy runbook cần làm rõ định nghĩa, không phải lỗi cá nhân.

### 11.2. Câu hỏi trong postmortem không đổ lỗi

- Vì sao dashboard chỉ có global error rate mà thiếu **tỷ lệ trong tenant/vùng**?
- Có ID đủ ổn định để **khử retry và đếm người dùng duy nhất** không, hay chỉ có request?
- Cơ chế định tuyến/failover có làm **mất quan sát** của nhóm bị lỗi không?
- Đồ thị service dependency có ghi rõ **fallback** và hành trình người dùng đi qua không?
- Khi IC công bố “1.000 khách hàng bị ảnh hưởng”, lúc đó “khách hàng” được định nghĩa là user, tenant hay account?
- Có lưu **cửa sổ đo, nguồn, thời điểm, độ tin cậy và người quyết định** trong timeline không?
- Kết luận “khôi phục” đã kiểm tra các nhóm có tác động mạnh nhất và giao dịch tồn dư chưa?

Biến kết quả thành việc có **owner và tiêu chí nghiệm thu**: bổ sung journey ID, tăng phân tổ theo tenant/region, theo dõi freshness telemetry, thiết kế dashboard hội tụ số liệu từ edge/RUM/business event, bổ sung đường phụ thuộc có fallback, cải thiện đối soát và diễn tập ứng phó.

## 12. Checklist trước khi chốt phạm vi và severity

- [ ] Đã mô tả rõ **hành trình người dùng** và hậu quả: không hoàn thành, chậm, sai dữ liệu hoặc nguy cơ bảo mật.
- [ ] Đã nêu **cửa sổ thời gian, mẫu số, điều kiện đủ, nguồn đo, baseline và giới hạn telemetry**.
- [ ] Số **người dùng duy nhất**, **journey attempts** và **request lỗi** được tách đúng đơn vị.
- [ ] “**Khách hàng**” được định nghĩa là user, tài khoản, tenant, tổ chức hay đối tác; số lượng được khử trùng phù hợp.
- [ ] Đã phân tổ theo **vùng người dùng, nền tảng, tenant**, báo cả tỷ lệ toàn cục và tỷ lệ bên trong nhóm.
- [ ] Không cộng **DISTINCT** giữa các vùng/tenant để suy số unique toàn hệ thống.
- [ ] Đã phân biệt **cloud region, edge region và vùng của người dùng**, tránh dùng sai ý nghĩa địa lý.
- [ ] Dịch vụ được phân loại **lỗi trực tiếp, đã chịu tác động, có nguy cơ hoặc đã kiểm chứng không ảnh hưởng**.
- [ ] Có danh sách **confirmed, potentially affected, verified unaffected, unknown** và mức tin cậy.
- [ ] Đã ghi **severity theo hậu quả**, **priority của hành động**, IC/owner và mốc đánh giá lại.
- [ ] Đã xác nhận khôi phục ở **nhóm bị ảnh hưởng nặng nhất**, kể cả backlog và tính đúng đắn dữ liệu.
- [ ] Timeline và postmortem giữ lại căn cứ phân loại để cải tiến runbook và giám sát.

**Ghi nhớ:** Blast radius là **tập người dùng và nghiệp vụ thực sự bị ảnh hưởng**, được nhìn từ nhiều lát cắt. Đếm đúng người dùng, hiểu đúng khách hàng, phân biệt vùng địa lý với vùng triển khai và xác minh tác động qua đồ thị dịch vụ sẽ giúp IC phân cấp chính xác hơn, giảm thiểu kịp thời, truyền thông minh bạch và xác nhận khôi phục có bằng chứng.
