# Liên kết chỉ định xét nghiệm với phiếu lấy mẫu và mã mẫu

> **Trọng tâm bài học:** Liên kết chỉ định, dòng phiếu và bản ghi mã bằng định danh có không gian cấp phát, phiên bản và căn cứ xác nhận riêng. **Nguyên tắc cốt lõi:** Có mã, đã in hoặc đã nhận thông điệp chưa chứng minh quan hệ đã có hiệu lực; mọi đính chính phải giữ nguồn, quyền và dấu vết, không làm tăng số dịch vụ hoặc dòng tiền.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt hồ sơ người bệnh, lịch hẹn, lượt, chỉ định, phiếu điều phối, mã mẫu, lần in nhãn và phiên bản kết quả.
- Lập quan hệ có phiên bản giữa chỉ định và bản ghi mã mẫu, không mặc định mọi quan hệ đều một-một.
- Xác định thông tin nào được phép làm căn cứ xác nhận liên kết và ai chịu trách nhiệm khi chưa đủ căn cứ.
- Đặc tả nhánh gửi lặp, in lại, hủy, nghi sai định danh và đính chính liên kết mà không xóa lịch sử.
- Đối soát riêng số bản ghi, số liên kết hiện hành, số phiên bản và số tiền để tránh tính trùng.

## 1. Phạm vi: học cách nối bản ghi, không học thao tác phòng xét nghiệm

Một yêu cầu dịch vụ, một phiếu điều phối và một mã mẫu có thể cùng xuất hiện trên màn hình nhưng không phải cùng một đối tượng. Nếu dùng mã phiếu thay mã chỉ định, hoặc dùng một lần in nhãn để suy ra đã có một sự kiện được xác nhận, hệ thống dễ trả lời sai câu hỏi: yêu cầu nào đang được đáp ứng, dữ liệu thuộc lượt nào, ai đã xác nhận liên kết và phiên bản nào đang có hiệu lực?

Bài thuộc **BUSINESS_DOMAIN_HEALTHCARE**, vận dụng kiến thức BA đã có trong BUSINESS_ANALYSIS vào chuỗi lịch hẹn → tiếp nhận → lượt khám → chỉ định → bản ghi điều phối → kết quả và viện phí/bảo hiểm. Trọng tâm là định danh, quan hệ, trạng thái, thẩm quyền và đối soát dữ liệu; không học lại kỹ thuật BA tổng quát.

> **Giới hạn bắt buộc:** Tất cả ví dụ dùng người, mã, sự kiện và số tiền hư cấu. “Mẫu” trong mô hình thực hành được thay bằng **thẻ mô phỏng phi sinh học**, không đại diện cho vật liệu thật. Bài không mô tả kỹ thuật lấy, chuẩn bị, xử lý hay vận chuyển mẫu, không có thông số hoặc quy trình phòng thí nghiệm, không hướng dẫn xét nghiệm, chẩn đoán hoặc điều trị. Những sự kiện thuộc chuyên môn chỉ được xem là thông tin đầu vào đã được vai trò có thẩm quyền xác nhận; hệ thống hành chính không suy diễn để quyết định thay họ.

Tên **phiếu lấy mẫu** được giữ để nhận diện đối tượng nghiệp vụ của đề bài. Trong bài tập, đó chỉ là một hồ sơ điều phối trên dữ liệu giả lập, không phải phiếu hướng dẫn thao tác. Không dùng bài này để thiết kế điều kiện chuyên môn hoặc xác định một vật phẩm có phù hợp cho dịch vụ thực tế hay không.

## 2. Chín đối tượng cần có ranh giới riêng

| Đối tượng | Câu hỏi cần trả lời | Mã giả lập | Không được suy ra từ mã đó |
|---|---|---|---|
| Hồ sơ người bệnh | Bản ghi định danh nào đang được dùng? | `HS-M01` | Cùng tên thì chắc chắn cùng người |
| Lịch hẹn | Đã có cam kết thời gian nào? | `LH-M01` | Đã có lượt phục vụ hoặc đã có sự kiện chuyên môn |
| Lượt khám | Ngữ cảnh tiếp nhận/phục vụ nào? | `LK-M01` | Mọi yêu cầu cùng hồ sơ đều thuộc lượt này |
| Chỉ định dịch vụ | Yêu cầu nào đã được vai trò có quyền xác nhận? | `CD-M01` | Công việc đã được thực hiện hoặc có kết quả |
| Phiếu điều phối mang tên phiếu lấy mẫu | Những dòng nguồn nào được tập hợp trong bản phiếu này? | `PL-M01/v1` | Mọi dòng trên phiếu đều có mã mẫu đã xác nhận |
| Bản ghi mã mẫu | Đang quản lý định danh nào cho đối tượng mô phỏng? | `CS-M:MAU-001` | Mã đã được cấp nghĩa là đã có sự kiện được xác nhận |
| Liên kết chỉ định–mã mẫu | Cặp nào có hiệu lực, dựa trên căn cứ nào? | `LKET-01/v1` | Quan hệ cũ tự biến mất khi có bản mới |
| Lần phát hành hoặc in lại nhãn | Bản thể hiện nào đã được tạo? | `IN-01`, `IN-02` | Mỗi lần in là một mẫu hoặc một dịch vụ mới |
| Kết quả và phiên bản | Bản thông tin nào được nguồn có quyền phát hành? | `KQ-M01/v1`, `/v2` | Bản sửa làm phát sinh một lần thực hiện hoặc phí mới |

Bản ghi thu, khoản phải thu và chứng từ hoàn là đối tượng tài chính riêng. Có thể liên kết chúng tới chỉ định hoặc phạm vi tài khoản, nhưng không nên dùng mã mẫu làm khóa duy nhất của mọi nghĩa vụ tiền.

Một người bệnh có thể có nhiều lượt; một lượt có nhiều chỉ định; một phiếu có nhiều dòng. Đó là các quan hệ quản trị dữ liệu. Không dùng quan hệ “cùng phiếu” để kết luận hai dòng có thể dùng chung một mẫu thật, hoặc dùng “cùng mã mẫu” để suy ra nội dung chuyên môn của hai dịch vụ giống nhau.

## 3. Hợp đồng định danh trước hợp đồng màn hình

### 3.1. Mã có không gian cấp phát

Chuỗi `00017` ở hai hệ thống khác nhau chưa chắc là cùng đối tượng. Khóa nghiệp vụ cần ít nhất xác định được **bên cấp**, **loại mã** và **giá trị**. Với trao đổi nhiều cơ sở, phải giữ nguyên mã nguồn thay vì thay toàn bộ bằng một số nội bộ không còn truy lại được.

| Thành phần | Ví dụ giả lập | Mục đích |
|---|---|---|
| Cơ quan/hệ thống cấp | `SYS-A-DEMO` | Phân biệt nơi sinh mã |
| Loại định danh | `SPECIMEN-RECORD` | Không nhầm mã phiếu và mã mẫu |
| Giá trị | `MAU-001` | Định danh trong phạm vi đã nêu |
| Mã nội bộ nền tảng | `REC-8001` | Dùng nội bộ, không thay thế mã nguồn |
| Phiên bản bản ghi | `v2` | Chỉ đúng nội dung đang được xác nhận |
| Trạng thái hiện hành | `CONFIRMED` | Trạng thái thiết kế của ca học tập, không phải mã chuẩn bắt buộc |

Trong bài, có thể viết gọn `MAU-001` khi đã nói rõ mọi mã thuộc `SYS-A-DEMO`. Khi làm biên bản đối soát giữa hai hệ thống, không được bỏ phần bên cấp nếu điều đó tạo nhập nhằng.

### 3.2. Không tái dùng mã để làm cho số lượng đẹp hơn

Nếu một mã được dành trước rồi không dùng trong nhánh thành công, bản ghi vẫn cần lý do kết thúc và lịch sử. Không cấp lại mã ấy cho người khác, lượt khác hoặc dòng chỉ định khác chỉ để tránh một khoảng trống trong dãy số.

Một nhãn bị in lại giữ nguyên mã mẫu nếu vẫn mô tả đúng bản ghi đã được xác nhận. Hệ thống tạo **mã lần in mới**, không tạo một bản ghi mẫu mới và cũng không tăng số lượng dịch vụ.

Nếu nhân viên phát hiện mã đã bị gắn sai đối tượng nguồn, không giải quyết bằng cách in lại tên khác trên cùng mã rồi coi lịch sử đã đúng. Cần mở vụ việc, xác minh nguồn và áp dụng cách đính chính được phê duyệt. Bài học chỉ mô tả dấu vết dữ liệu của quyết định đó, không chỉ dẫn xử lý vật phẩm thật.

### 3.3. Mã phiếu không phải mã mẫu

Một phiếu có thể chưa có dòng nào được liên kết với mã mẫu hiện hành; nó vẫn có giá trị như hồ sơ yêu cầu đang chờ. Một mã mẫu có thể được nhắc trên nhiều bản thể hiện của cùng phiếu; số lần xuất hiện không làm tăng số mẫu.

Các màn hình và báo cáo phải ghi rõ đang tìm theo mã nào. Kết quả tìm `PL-M01` nên hiện danh sách dòng nguồn và liên kết hiện hành, không tự coi `PL-M01` là mã mẫu cần dùng cho mọi dòng.

## 4. Quan hệ cần được xác nhận, không được suy ra từ vị trí trên giấy

### 4.1. Ba lớp nối

Ở lớp điều phối, nên phân biệt:

1. **Dòng phiếu → chỉ định nguồn:** dòng nào là bản thể hiện của yêu cầu nào, phiên bản nào?
2. **Dòng phiếu → bản ghi mã mẫu:** dòng nào đang đề nghị hoặc đã xác nhận mã nào?
3. **Chỉ định → mã mẫu hiện hành:** quan hệ nghiệp vụ nào đã được người có thẩm quyền chấp nhận để các hệ thống đối chiếu?

Một nền tảng có thể lưu quan hệ thứ ba trực tiếp hoặc suy dựng từ các dòng quan hệ được quản trị. Dù chọn cách nào, phải bảo đảm cùng một kết luận và có thể truy lại căn cứ; không để màn hình A thấy liên kết đã hủy trong khi màn hình B vẫn coi là đang có hiệu lực.

### 4.2. Không mặc định quan hệ một-một

Các trường hợp dưới đây chỉ minh họa nhu cầu mô hình hóa; **không phải quy tắc sử dụng vật liệu thực tế**.

| Trường hợp quản trị dữ liệu | Cách thể hiện | Căn cứ bắt buộc |
|---|---|---|
| Một yêu cầu có một bản ghi mã mẫu hiện hành trong ca | Một liên kết đang hiệu lực | Quy tắc và xác nhận hợp lệ cho dòng đó |
| Một yêu cầu cần nhiều bản ghi định danh theo kế hoạch đầu vào | Nhiều dòng quan hệ có vai trò/phạm vi riêng | Danh mục liên kết do nguồn có quyền cung cấp; BA không tự xác định nhu cầu chuyên môn |
| Một mã được tham chiếu bởi nhiều yêu cầu theo quyết định đầu vào | Nhiều liên kết riêng, mỗi liên kết có căn cứ | Quyết định đủ quyền cho từng quan hệ; không suy từ trùng mã |
| Một liên kết bị ghi nhầm rồi đính chính | Bản trước giữ lịch sử, bản hiện hành ghi căn cứ thay thế | Vụ việc và quyết định đính chính, người duyệt, thời điểm hiệu lực |
| Một yêu cầu bị hủy trước xác nhận sự kiện | Giữ yêu cầu và liên kết cũ với trạng thái rõ | Xác nhận hủy có thẩm quyền; không xóa để làm mất truy vết |

Tính nhiều-nhiều của một mô hình không có nghĩa phần mềm được tự ghép tùy ý. Khả năng lưu và quyền xác nhận là hai việc khác nhau.

### 4.3. Sơ đồ truy vết hành chính

```mermaid
flowchart LR
    H["Hồ sơ định danh"] --> V["Lượt phục vụ"]
    A["Lịch hẹn"] --> V
    V --> O["Chỉ định đã xác nhận"]
    O --> D["Dòng phiếu điều phối"]
    F["Phiếu và phiên bản"] --> D
    D --> L["Quan hệ có căn cứ và phiên bản"]
    L --> S["Bản ghi mã mẫu mô phỏng"]
    S --> P["Các lần in nhãn"]
    O --> R["Bản kết quả và phiên bản"]
    S --> R
    O --> C["Dòng phí và điều chỉnh"]
    L --> E["Quyết định xác nhận hoặc đính chính"]
```

Sơ đồ chỉ là đường tham chiếu. Mũi tên từ bản ghi mã mẫu tới bản kết quả không mô tả hoạt động tạo kết quả và không khẳng định mọi chỉ định đều có cùng hình thức đầu ra. Quy tắc chuyên môn nằm ngoài phạm vi; bài chỉ lưu căn cứ nguồn do vai trò có quyền cung cấp.

## 5. Dữ liệu tối thiểu của hồ sơ liên kết

Một dòng quan hệ cần đủ để giải thích “vì sao hệ thống tin cặp này đúng”. Chỉ có hai mã và một ô ghi chú thường không đủ.

| Nhóm | Trường đề xuất | Điểm cần chốt với đơn vị quản trị |
|---|---|---|
| Định danh | Mã quan hệ, bên cấp, phiên bản | Khóa duy nhất có xuyên hệ thống hay cần quy tắc ánh xạ? |
| Chủ thể | Mã hồ sơ nguồn, mã định danh đã xác minh, tham chiếu quyết định ánh xạ nếu có | Đang nghi trùng hay đã được xác nhận cùng người? |
| Ngữ cảnh | Mã lượt, cơ sở nguồn, phạm vi được phép | Có cho liên kết ngoài lượt hay không, ai duyệt ngoại lệ? |
| Yêu cầu | Mã chỉ định, phiên bản, trạng thái đầu vào | Bản nào được xác nhận, bản nào chỉ là đề nghị sửa? |
| Điều phối | Mã phiếu, phiên bản phiếu, mã dòng | Có truy lại ảnh chụp phiếu từng được phát hành không? |
| Mã mẫu | Bên cấp và giá trị, mã bản ghi nội bộ | Mã có duy nhất, còn hiệu lực và đúng chủ thể không? |
| Bằng chứng | Mã xác nhận đầu vào, hệ thống nguồn, vai trò xác nhận | Nguồn nào có quyền khẳng định sự kiện nào? |
| Vòng đời quan hệ | Đề nghị, chờ xác minh, hiệu lực, thay thế, nhập sai | Những trạng thái này là nội bộ hay đã có ánh xạ chuẩn? |
| Thời gian | Thời điểm hiệu lực, thời điểm ghi nhận, thời điểm nhận tin | Xử lý tin muộn và báo cáo tại thời điểm chốt ra sao? |
| Thẩm quyền | Người thao tác, người xác nhận, người phê duyệt đính chính | Người nhập hộ có được xác nhận hay không? |
| Truy vết | Quan hệ trước, quan hệ thay thế, mã vụ việc, lý do | Khôi phục được kết luận mà từng phiên bản đã đưa ra không? |

**Không đưa dữ liệu dư vào mọi bản sao.** Người chỉ đối chiếu mã và trạng thái không mặc nhiên cần xem nội dung kết quả hoặc toàn bộ hồ sơ. Bản trao đổi với vai trò tài chính nên chỉ chứa định danh, phạm vi, tình trạng và căn cứ cần cho đối soát theo quyền.

Nếu có trường nội dung chuyên môn, ứng dụng hành chính chỉ giữ tham chiếu được phép và trạng thái xác nhận. Không tự đọc để suy ra danh sách mã mẫu cần tạo hoặc tính phù hợp của một liên kết.

## 6. Tách bốn trục trạng thái

### 6.1. Trạng thái yêu cầu

Cho biết chỉ định đang nháp, đã xác nhận, đề nghị hủy hoặc hủy có hiệu lực theo đầu vào có thẩm quyền. Không dùng trạng thái phiếu hoặc mã mẫu để tự chuyển yêu cầu sang hoàn tất.

### 6.2. Trạng thái phiếu

Cho biết hồ sơ điều phối đang chuẩn bị, đã phát hành, có bản thay thế hoặc bị thu hồi khỏi luồng hành chính. Một phiếu được phát hành chỉ chứng minh có bản thể hiện được phát hành.

### 6.3. Trạng thái bản ghi mã mẫu và liên kết

Trong ca giả lập có thể dùng:

- `RESERVED`: đã cấp trước định danh, chưa có xác nhận đầu vào cần thiết.
- `PENDING_REVIEW`: có thông tin chưa khớp, người phụ trách đang xác minh.
- `CONFIRMED`: bản ghi và liên kết đã được nguồn có thẩm quyền chấp nhận ở phạm vi đã nêu.
- `VOID_UNUSED`: mã dành trước không dùng trong ca, giữ lịch sử.
- `ENTERED_IN_ERROR`: bản ghi được xác nhận là nhập sai theo quyết định được duyệt.

Đây là các trạng thái thiết kế cho bài tập, không phải tập mã chuẩn FHIR. “CONFIRMED” trong bài chỉ nói về hồ sơ hành chính đã xác nhận, không phải chất lượng hoặc giá trị chuyên môn của vật liệu thực tế.

Quan hệ cũng có vòng đời riêng. Một bản ghi mã mẫu vẫn tồn tại trong lịch sử ngay cả khi một liên kết cụ thể đã bị thay thế. Không dùng việc đổi một dòng quan hệ để xóa mọi tham chiếu trước đó.

### 6.4. Trạng thái kết quả và tài chính

Nguồn được phép quản lý việc phát hành, điều chỉnh và phiên bản kết quả. Hệ thống điều phối ghi tham chiếu và trạng thái đủ quyền xem; không sao chép quyền sửa nội dung kết quả sang nhân viên điều phối.

Tài chính theo dõi nghĩa vụ, tiền đã nhận, khoản phải thu, khoản phải hoàn và giao dịch hoàn riêng. Đã hủy mã dành trước không tự làm giảm nghĩa vụ; đã có bản kết quả cũng không tự chứng minh đã thu đủ.

## 7. Thẩm quyền: ai được nói điều gì đã đúng?

| Vai trò giả lập | Được làm trong mô hình | Không tự có quyền |
|---|---|---|
| Tiếp nhận | Đối chiếu thông tin hồ sơ/lượt và ghi vụ việc nghi sai | Tự gộp hồ sơ chỉ vì tên giống nhau |
| Người lập phiếu điều phối | Tập hợp dòng nguồn đúng phiên bản, đề nghị liên kết | Thay nội dung chỉ định được xác nhận |
| Vai trò xác nhận đầu vào | Xác nhận sự kiện hoặc quan hệ thuộc phạm vi được giao | Xác nhận thay mọi bộ phận khác |
| Quản trị định danh | Xác minh nghi trùng và phát hành ánh xạ có căn cứ | Tự thay chứng từ hoặc quyết định nghĩa vụ tiền |
| Người duyệt đính chính | Chấp nhận hoặc bác đề nghị sửa liên kết theo phạm vi | Xóa dấu vết cũ hoặc sửa nội dung kết quả ngoài quyền |
| Viện phí | Đối soát nghĩa vụ và lập điều chỉnh đúng quyền | Dùng số mã mẫu làm căn cứ duy nhất để thu |
| Kiểm soát truy cập | Cấp hoặc thu hồi quyền theo chính sách được duyệt | Chuyển quyền chuyên môn chỉ vì đã cấp tài khoản |
| Kiểm tra viên | Xem bằng chứng được phép để kiểm tra | Sửa dữ liệu nguồn nhằm làm báo cáo khớp |

Quyền cần được xét theo hành động, cơ sở, đối tượng và thời điểm thao tác. Một người được nhập thông tin thay không mặc nhiên là tác giả hoặc người xác nhận của quyết định nguồn. Phải lưu cả hai nếu có nhập hộ.

Khi thiếu quyền, từ chối hành động vượt quyền nhưng vẫn tạo đường xử lý ngoại lệ cho đúng đầu mối. Không cấp quyền rộng hoặc chia sẻ bản sao toàn bộ hồ sơ chỉ để đóng một vụ việc liên kết.

## 8. Luồng quản trị dữ liệu từ yêu cầu tới đối soát

### 8.1. Chuẩn bị bản phiếu

1. Lấy các chỉ định đã được nguồn có thẩm quyền xác nhận và phiên bản hiện hành.
2. Kiểm tra hồ sơ, lượt, cơ sở và phạm vi vai trò. “Đã tìm thấy mã” chưa đủ để coi liên kết hợp lệ.
3. Tạo dòng phiếu tham chiếu tới mã chỉ định và phiên bản; không chép mất mã nguồn.
4. Giữ bản nháp khi thiếu căn cứ, có người phụ trách và mốc rà soát hành chính theo giả định ca.
5. Phát hành bản phiếu khi đủ điều kiện quản trị đã thống nhất; lưu ảnh chụp nội dung và người phát hành.

### 8.2. Ghi nhận mã và xác nhận quan hệ

1. Nhận bản ghi mã mẫu từ nguồn có quyền hoặc cấp mã dành trước theo chính sách mô phỏng.
2. Phân biệt “có mã” với “có bằng chứng xác nhận”. Nếu mới dành trước, không ghi một sự kiện đã xảy ra.
3. Đối chiếu chủ thể, lượt, chỉ định, dòng phiếu và phiên bản của thông tin được gửi tới.
4. Khi có xung đột, giữ dữ kiện nguồn, mở vụ việc và chưa phát hành liên kết hiệu lực mới.
5. Khi được xác nhận hợp lệ, lưu quan hệ cùng căn cứ, vai trò và thời điểm hiệu lực.

### 8.3. Bàn giao và chạy lại đối soát

Bên nhận thông tin cần trả lời đang xác nhận **nhận thông điệp** hay **chấp nhận quan hệ nghiệp vụ**. Hai bằng chứng không được gộp. Nếu một hệ thống nhận thông điệp nhưng chưa xác minh được dòng nguồn, nó phải trả trạng thái chờ cùng đầu mối xử lý, không trả một nhãn mơ hồ “đã nhận xong”.

Đối soát cần đi cả hai chiều:

- Từ chỉ định đang có hiệu lực: có quan hệ nào đã được xác nhận, quan hệ nào thiếu căn cứ?
- Từ mọi bản ghi mã mẫu hiện hành: có dòng nào không truy về chỉ định hoặc chủ thể được phép?
- Từ phiếu hiện hành và phiếu lịch sử: có dòng nào vẫn được dùng nhầm từ phiên bản đã thay thế?
- Từ kết quả được nguồn phát hành: tham chiếu tới đúng chỉ định và mã theo kết luận hiện hành hay còn vụ việc chưa khép?

Không sửa trực tiếp bản tổng hợp rồi coi dữ liệu nguồn đã đúng. Bộ phận được giao xử lý nguồn phải xác nhận thay đổi; báo cáo sau đó được dựng lại theo phiên bản mới.

## 9. Sản phẩm mẫu: ba yêu cầu và ba thẻ mô phỏng

### 9.1. Dữ kiện, chính sách và điểm chốt

Cơ sở hư cấu `CS-M` dùng ba thẻ giấy mô phỏng `MAU-001`, `MAU-002`, `MAU-003`. Các thẻ không chứa vật liệu sinh học và không được dùng để mô tả một hoạt động thực tế. Mọi giờ trong ca là giờ học tập UTC+07:00 ngày D.

- Hồ sơ `HS-M01` đã được xác minh; lượt đúng là `LK-M01`.
- Hai lịch `LH-M01` và `LH-M02` bị đặt trùng do nhập lặp. Vai trò tiếp nhận đã xác minh chỉ cần giữ `LH-M01`; hủy `LH-M02` có lý do và nhật ký. Không tạo thêm lượt hoặc chỉ định do hủy lịch trùng.
- Nguồn có quyền xác nhận ba yêu cầu trừu tượng `CD-M01`, `CD-M02`, `CD-M03`; bài không gán tên hoặc nội dung chuyên môn cho các mã dịch vụ này.
- `PL-M01/v1` có hai dòng `D01→CD-M01/v1`, `D02→CD-M02/v1`; `PL-M02/v1` có `D03→CD-M03/v1`.
- Chính sách mô phỏng của ca yêu cầu mỗi dòng đang thực hiện có đúng một mã mẫu hành chính hiện hành; không suy rộng thành quy tắc cho cơ sở thật.
- Nguồn nghiệp vụ dự kiến xác nhận `MAU-001→CD-M01`, `MAU-002→CD-M02`; `MAU-003` mới ở mức dành trước cho `CD-M03`.
- Mọi sự kiện xác nhận chuyên môn, nếu được nhắc, chỉ là mã đầu vào có thẩm quyền. Không có thao tác phòng thí nghiệm trong ca.

### 9.2. Nhật ký diễn biến

| Mốc | Sự kiện giả lập | Cách ghi đúng | Điều không được tự làm |
|---|---|---|---|
| 09:00 | Phát hành `PL-M01/v1` và `PL-M02/v1` | Giữ đúng ba dòng và phiên bản nguồn | Đánh dấu ba mã mẫu là đã xác nhận |
| 09:03 | Dành trước ba mã | Ba bản ghi `RESERVED`, ba quan hệ đề nghị | Ghi đã có một sự kiện chỉ vì đã in nhãn |
| 09:06 | Nhận `ACK-M01` đúng quyền xác nhận `MAU-001→CD-M01/v1` | `LKET-01/v1` hiệu lực, có nguồn/người/giờ | Xác nhận luôn các dòng còn lại trên phiếu |
| 09:07 | In lại nhãn `MAU-001` do bản thể hiện trước bị lỗi hiển thị | `IN-02` liên kết `IN-01`, vẫn cùng mã | Tạo `MAU-004` hoặc thêm dịch vụ |
| 09:09 | Bản tin về `MAU-002` lại tham chiếu `CD-M01` và dòng `D02` | Ghi mâu thuẫn giữa chỉ định và dòng; mở `CASE-M02` | Chọn mã đầu tiên có trên phiếu để ghép cho qua |
| 09:12 | Người có quyền xác minh nguồn, duyệt `DEC-M02` rằng quan hệ đúng là `MAU-002→CD-M02/v1` | Giữ bản tin sai, lưu quyết định và quan hệ đúng; kết thúc vụ việc dữ liệu khi bên nhận xác nhận | Sửa âm thầm bản tin nguồn hoặc xóa bằng chứng nghi sai |
| 09:15 | Có quyết định hủy `CD-M03` trước xác nhận sự kiện, điều kiện ca đã được nguồn có quyền xác minh | Yêu cầu hủy hiệu lực; `MAU-003=VOID_UNUSED`; `PL-M02/v2` thể hiện dòng hủy | Cấp lại `MAU-003` cho yêu cầu khác hoặc nói đã hoàn tiền |
| 09:18 | Thông điệp `ACK-M01` được gửi lại cùng khóa, cùng nội dung | Trả cùng kết luận, thêm dấu vết lần nhận lặp | Tạo quan hệ hoặc phí thứ hai |
| 10:00 | Nguồn phát hành bản thông tin đầu ra `KQ-M01/v1` cho `CD-M01/MAU-001` | Lưu tham chiếu có quyền, không diễn giải nội dung | Suy rằng `CD-M02` cũng đã có đầu ra |
| 10:05 | Nguồn có quyền đính chính metadata thành `KQ-M01/v2`, cùng yêu cầu | Giữ v1, quan hệ thay thế và người phát hành; không có lần cung cấp mới theo giả định | Tăng phí hoặc tăng số mẫu do có v2 |

Vụ việc `CASE-M02` không chỉ đóng bằng thao tác nhấn “đã sửa”. Cần có căn cứ quyết định, quan hệ hiện hành, kết quả đối soát ở phía sử dụng liên kết và đầu mối xác nhận kết thúc phạm vi. Trong thời gian chờ, vai trò điều phối dữ liệu vẫn chịu trách nhiệm theo dõi.

### 9.3. Bảng hiện hành sau đối soát

| Chỉ định | Dòng và bản phiếu hiện hành | Mã mẫu | Kết luận quản trị | Điều còn mở |
|---|---|---|---|---|
| `CD-M01/v1` | `PL-M01/v1:D01` | `MAU-001` | Quan hệ hiệu lực theo `ACK-M01`; hai lần in, một mã | Bản kết quả hiện hành v2 theo nguồn phát hành |
| `CD-M02/v1` | `PL-M01/v1:D02` | `MAU-002` | Quan hệ đúng theo `DEC-M02`, bản tin sai được giữ | Chưa có đầu ra theo dữ kiện; không tự đánh dấu hoàn tất |
| `CD-M03` | `PL-M02/v2:D03` hủy | `MAU-003` | Dành trước rồi không dùng, giữ lịch sử | Việc tài chính theo dõi riêng |

Các số đếm tại mốc này khác nhau:

- Có **ba chỉ định lịch sử**, trong đó hai còn hiệu lực và một đã hủy theo đầu vào đã xác minh.
- Có **ba mã được dành trước**, nhưng chỉ **hai mã có quan hệ hiện hành được xác nhận** trong phạm vi ca.
- Có **hai mã phiếu**, nhưng **ba phiên bản phiếu** được giữ: `PL-M01/v1`, `PL-M02/v1`, `PL-M02/v2`.
- Riêng `MAU-001` có **hai lần in**, không phải hai mẫu.
- Có **một bản đầu ra với hai phiên bản**, không phải hai lần cung cấp dịch vụ.

Không cộng năm con số này để tính tổng số dịch vụ. Mỗi báo cáo phải ghi rõ đơn vị đếm và bộ lọc trạng thái.

### 9.4. Đối soát tài chính giả lập

Trong ca, phí của `CD-M01` và `CD-M02` đủ căn cứ theo xác nhận đầu vào tài chính riêng. Việc liên kết mã không phải bằng chứng tự tạo căn cứ tính phí. `CD-M03` được duyệt giảm toàn bộ, không có phí hủy. Các khoản bảo hiểm dưới đây là nghĩa vụ được chấp thuận theo thỏa thuận mô phỏng, không phải chính sách BHYT thực tế.

| Yêu cầu | Phí gốc | Người bệnh chịu trước hủy | Bên BH giả lập chịu | Tiền NB đã nhận | Tiền BH đã nhận |
|---|---:|---:|---:|---:|---:|
| `CD-M01` | 300.000 | 120.000 | 180.000 | 120.000 | 0 |
| `CD-M02` | 200.000 | 80.000 | 120.000 | 80.000 | 0 |
| `CD-M03` | 100.000 | 100.000 | 0 | 100.000 | 0 |
| Tổng trước điều chỉnh | 600.000 | 300.000 | 300.000 | 300.000 | 0 |

Sau điều chỉnh giảm `CD-M03` 100.000, nghĩa vụ còn **500.000 = NB 200.000 + BH 300.000**. Khoản NB đã nộp 100.000 cho dòng hủy trở thành phần cần xử lý hoàn theo phê duyệt của ca; không dùng để bù khoản BH chưa trả.

- **Trước khi hoàn được xác nhận:** tiền đang giữ 300.000, phải thu BH 300.000, phải hoàn NB 100.000. Đối chiếu `500.000 = 300.000 + 300.000 − 100.000`.
- **Sau khi giao dịch hoàn 100.000 được xác nhận thành công:** tiền thuần NB 200.000, phải thu BH 300.000, phải hoàn còn 0. Đối chiếu `500.000 = 200.000 + 300.000`.

Số tiền không đổi khi in lại nhãn, nhận lại `ACK-M01` hoặc phát hành `KQ-M01/v2` sửa metadata. Nếu một đề xuất phí trùng chưa được ghi sổ, chặn đề xuất đó và lưu lý do; không ghi một khoản giảm không có dòng phí gốc tương ứng. Nếu đã ghi trùng, người có quyền phải xử lý điều chỉnh tham chiếu dòng gốc theo quy trình riêng.

### 9.5. Bộ đầu ra để bàn giao và kiểm chứng

Tại mốc dữ liệu 10:05, bộ sản phẩm của ca gồm bảng nguồn ở mục 9.2, bảng hiện hành ở mục 9.3, sổ tiền hai thời điểm ở mục 9.4 và biên bản dưới đây. Các thành phần liên kết bằng mã nguồn và phiên bản, không phải một tệp chứa toàn bộ nội dung nhạy cảm cho mọi vai trò.

| Thành phần bàn giao | Kết luận ghi được tại mốc chốt | Bằng chứng hoặc phần còn phải theo dõi |
|---|---|---|
| Phạm vi định danh | `HS-M01/LK-M01`; giữ `LH-M01`, lịch trùng `LH-M02` đã hủy theo xác minh | Quyết định tiếp nhận và nhật ký hủy lịch; không tạo lượt mới |
| Danh mục phiếu | Hai mã phiếu; ba phiên bản lịch sử; `PL-M01/v1` và `PL-M02/v2` là bản hiện hành trong ca | Giữ `PL-M02/v1`; dòng D03 hiện hành thể hiện hủy |
| Sổ quan hệ | `MAU-001→CD-M01/v1` theo `ACK-M01`; `MAU-002→CD-M02/v1` theo `DEC-M02` | Thông điệp sai của D02 vẫn được giữ trong `CASE-M02`; không dùng nó làm quan hệ hiện hành |
| Mã không dùng | `MAU-003=VOID_UNUSED`, không có liên kết hiện hành được xác nhận cho dòng đã hủy | Giữ bản dành trước và căn cứ hủy; không tái cấp để lấp số trống |
| Bằng chứng đầu ra | Một bản đầu ra `KQ-M01` với v1/v2; v2 hiện hành theo nguồn phát hành | Không suy có đầu ra cho CD-M02, không đọc hoặc diễn giải nội dung chuyên môn |
| Xác nhận phía sử dụng | Phải đối chiếu đúng phiên bản quan hệ được gửi cho từng hệ thống sử dụng | Nhật ký ca chưa nêu riêng biên nhận nghiệp vụ của phía sử dụng đối với `DEC-M02`; giữ việc theo dõi đó mở đến khi đủ bằng chứng, không tự báo toàn hệ thống đã nhất quán |
| Tài chính | Phí ròng 500.000, NB chịu 200.000, BH chịu 300.000 | Tại mốc chưa có dữ kiện xác nhận hoàn: giữ tiền 300.000, phải hoàn NB 100.000 và phải thu BH 300.000; chỉ dùng bảng sau hoàn khi có chứng từ thành công |

Như vậy, **đã xác nhận quan hệ ở nguồn**, **đã đối chiếu phía sử dụng** và **đã hoàn tiền** là ba kết luận độc lập. Điều phối dữ liệu giữ chủ việc của `CASE-M02`; viện phí giữ việc hoàn; không đóng hộ việc của nhau.

**Bốn điểm phân tích thiết kế:**

1. **Khóa nguồn tách khỏi mã hiển thị:** bên cấp + loại mã + giá trị giữ được khác biệt giữa hai hệ thống cùng chuỗi. Dòng phiếu và phiên bản giải thích quan hệ bắt nguồn từ bản nào, thay vì đoán theo vị trí trên giấy.
2. **Mã, liên kết, lần in và phiên bản là bốn đơn vị đếm:** ba mã dành trước không biến thành ba liên kết xác nhận; `IN-02` không làm tăng số mã; KQ v2 không làm tăng lần cung cấp. Nhờ vậy báo cáo tiến độ và phí không phình theo thao tác hành chính.
3. **Sửa quan hệ không sửa hộ bản đã phát hành:** `DEC-M02` có người duyệt, phạm vi và bản trước/sau. Nguồn kết quả có trách nhiệm xác minh tham chiếu bị ảnh hưởng; bản tổng hợp chỉ hiển thị kết luận đã có căn cứ, không xóa bằng chứng lỗi.
4. **Đóng từng phạm vi theo bằng chứng:** quan hệ nguồn đúng chưa chứng minh mọi bên dùng bản mới; duyệt hoàn chưa chứng minh tiền đã chi. Tách các sổ giúp giữ người phụ trách và phần còn mở mà không làm sai kết luận đã đạt.

**Tiêu chí Given–When–Then cho bộ sản phẩm:**

| Mã | Given | When | Then |
|---|---|---|---|
| SP-01 | D02 tham chiếu CD-M02/v1, bản tin lại ghi CD-M01 | Hệ thống đối chiếu trước xác nhận | Mở CASE-M02, lưu cả hai dữ kiện, chưa công bố cặp sai; có chủ việc xác minh |
| SP-02 | DEC-M02 đã duyệt và quan hệ nguồn đã sửa, chưa có biên nhận nghiệp vụ phía sử dụng | Tổng hợp kết quả bàn giao | Nêu nguồn đã sửa, phía sử dụng còn chờ xác nhận; không xóa chủ việc và không công bố toàn bộ đã nhất quán |
| SP-03 | PL-M02/v2 đã thể hiện dòng hủy có hiệu lực | Phản hồi của v1 đến muộn | Giữ phản hồi vào lịch sử và chuyển rà soát nếu mâu thuẫn; không tự khôi phục CD-M03 hoặc MAU-003 |
| SP-04 | Cùng ACK-M01 và nội dung đã xử lý; MAU-001 đã có hai lần in | Nhận lại sự kiện và chạy báo cáo | Vẫn một liên kết hiệu lực cho CD-M01, một mã MAU-001 và hai lần in; không thêm phí |
| SP-05 | Đã giảm phí M03, duyệt hoàn 100.000 nhưng chưa có xác nhận chi | Chốt bảng tiền | Phí 500.000 = tiền giữ 300.000 + phải thu 300.000 − phải hoàn 100.000; không ghi đã hoàn |

**Nhánh biên:** nếu nguồn phát hành gửi một bản đầu ra tham chiếu quan hệ đang tranh chấp, lưu sự kiện và mở việc cho nguồn phát hành xác minh. Không dùng việc sửa cột hiển thị hoặc quyền điều phối để đính chính bản đã phát hành. Mỗi kết luận đóng phải có đúng người có thẩm quyền, đúng phiên bản và đúng phạm vi; không có dữ kiện thì ghi còn chờ, không điền một xác nhận giả.

## 10. Ngoại lệ định danh, phiên bản và kết quả

### 10.1. Nghi trùng hồ sơ không phải là quyết định gộp

Nếu `HS-M01` và `HS-M01B` có tên giống nhau nhưng chưa có quyết định xác minh, không tự chuyển mọi liên kết sang một hồ sơ. Mở vụ việc định danh, giữ mã nguồn và giới hạn việc tự động sử dụng liên kết đang tranh chấp. Công việc đang chờ phải có chủ sở hữu; bài không cho phép suy từ cờ dữ liệu sang quyết định dừng hoạt động chuyên môn.

Sau khi quản trị định danh phát hành ánh xạ hợp lệ, cần đánh giá các chỉ định, phiếu, bản ghi mã mẫu, kết quả và chứng từ liên quan. Ánh xạ cùng người không tự cho phép chuyển mọi đối tượng sang cùng lượt hoặc tài khoản. Bảng hiện hành có thể hiển thị hồ sơ chuẩn, nhưng phải truy lại được mã đã dùng trước đó.

### 10.2. Phiên bản phiếu thay đổi trong lúc có phản hồi

Phản hồi dựa trên `PL-M02/v1` đến sau khi `PL-M02/v2` đã ghi hủy dòng không được tự khôi phục yêu cầu. Ghi phản hồi vào lịch sử, kiểm tra thời điểm thực tế, căn cứ và phạm vi phiên bản. Nếu phản hồi mâu thuẫn với dữ kiện hủy, chuyển người có quyền rà soát; không chọn bên đến sau chỉ vì hệ thống nhận muộn hơn.

### 10.3. Kết quả phát hành sau đính chính liên kết

Nếu một bản kết quả tham chiếu quan hệ cũ, hệ thống tạo ngoại lệ liên kết và giao đúng nguồn phát hành xác minh. Điều phối viên không được tự sửa nội dung hoặc đổi chủ thể trên bản đã phát hành. Khi nguồn có quyền tạo bản thay thế, giữ cả hai và lưu quan hệ v1/v2; thông báo theo quyền cho các đầu mối đã nhận phiên bản liên quan.

Bản sửa phải chỉ rõ nó thay cái gì. “Đã cập nhật” không trả lời được dữ kiện cũ từng được dùng ở đâu hoặc ai đã nhận. Việc khóa quyền xem mới không chứng minh mọi bản sao trước đó đã bị thu hồi.

### 10.4. Hai hệ thống dùng cùng chuỗi mã

`SYS-A:MAU-001` và `SYS-B:MAU-001` không được gộp chỉ vì giá trị hiển thị giống nhau. Nếu có ánh xạ trao đổi, đó là bản ghi quan hệ có căn cứ và bên duyệt, không phải phép cắt bỏ phần tiền tố.

### 10.5. Phản hồi không rõ nguồn hoặc hết quyền

Giữ sự kiện đầu vào và kết luận chưa xác minh; không nâng thành `CONFIRMED`. Yêu cầu đúng đầu mối xác minh nguồn và phạm vi. Nhân viên chỉ có quyền xem tóm tắt không được yêu cầu gửi toàn bộ kết quả để bù cho thiếu quyền.

## 11. Chống gửi lặp và sai thứ tự ở mức yêu cầu nghiệp vụ

BA cần đặc tả hành vi quan sát được, không chỉ viết “hệ thống chống trùng”.

| Tình huống | Kết quả cần thấy | Bằng chứng giữ lại |
|---|---|---|
| Cùng nguồn, cùng mã sự kiện, cùng nội dung được gửi lại | Trả cùng kết luận đã lưu; không tạo quan hệ mới | Lần nhận đầu, lần nhận lại và kết quả tương quan |
| Cùng mã sự kiện nhưng khác nội dung | Báo mâu thuẫn, không ghi đè bản đã chấp nhận | Hai phiên bản thông điệp và người nhận xử lý |
| Sự kiện tới trước chỉ định nguồn | Chờ đối chiếu nguồn, có chủ và hạn rà soát | Mã thiếu, thời điểm nhận và lần đối soát tiếp |
| Phản hồi của bản phiếu cũ tới sau bản thay thế | Lưu lịch sử, không áp tự động lên bản mới | Phiên bản phản hồi và phiên bản hiện hành |
| Hai người cùng xác nhận hai liên kết độc quyền khác nhau | Chỉ một kết luận có hiệu lực theo quy tắc phiên bản; bên còn lại thấy xung đột để rà soát | Căn cứ, bản đã đọc, bản đã chấp nhận và kết quả từ chối |
| Cập nhật quan hệ nhưng một hệ thống sử dụng chưa xác nhận | Bản tổng hợp báo đang chờ đồng bộ nghiệp vụ, không giả đã nhất quán toàn hệ thống | Phiên bản đã gửi, đã nhận và người theo dõi |

Không kiểm thử bằng người bệnh, hệ thống hoặc mẫu thật. Bộ dữ liệu mô phỏng cần cho phép người kiểm thử chỉ ra số bản ghi và số quan hệ trước/sau từng sự kiện. Các trạng thái chờ không được bị loại khỏi báo cáo chỉ để tăng tỷ lệ “đã xử lý”.

## 12. Ba lớp dấu vết và phạm vi truy cập

### 12.1. Lịch sử nghiệp vụ

Lưu vì sao một yêu cầu hoặc một quan hệ thay đổi: quyết định nguồn nào, ai có quyền, phạm vi gì, thời điểm hiệu lực và bản trước/sau. Ví dụ `DEC-M02` giải thích vì sao `MAU-002` liên kết `CD-M02`, không chỉ ghi “user sửa lúc 09:12”.

### 12.2. Nguồn gốc phiên bản

Lưu bản mới được tạo dựa trên tài liệu, sự kiện và người chịu trách nhiệm nào. Không dùng ghi chú tự do làm thay thế cho tham chiếu phiên bản khi cùng một tài liệu có nhiều bản.

### 12.3. Nhật ký truy cập

Lưu ai xem, xuất, in lại hoặc bị từ chối trên phạm vi nào. Nhật ký không nên chứa toàn bộ nội dung nhạy cảm chỉ để tiện tra cứu. Người kiểm tra nhận báo cáo đã giới hạn theo quyền, không mặc nhiên được tải mọi sự kiện thô.

Ba lớp có thể được liên kết bằng mã tương quan, nhưng không thay thế nhau. Có nhật ký “đã sửa” chưa chứng minh quyết định sửa đúng thẩm quyền; có quyết định nghiệp vụ chưa chứng minh bản đã được gửi đúng người; có biên nhận kỹ thuật chưa chứng minh bên nhận chấp nhận phiên bản hiện hành.

## 13. Quy tắc nghiệm thu theo ca học tập

| Mã | Điều kiện và hành động | Kết quả mong đợi |
|---|---|---|
| AC-01 | Phát hành phiếu với ba dòng nguồn đã xác nhận | Dòng giữ mã/phiên bản chỉ định; không tự xác nhận mọi mã mẫu |
| AC-02 | Dành trước `MAU-003`, sau đó nhận hủy có hiệu lực cho `CD-M03` theo dữ kiện ca | Giữ mã và lịch sử, ghi không dùng; không tái cấp cho người khác |
| AC-03 | In lại `MAU-001` | Tăng số lần in, không tăng số mã hoặc phí |
| AC-04 | Nhận lại `ACK-M01` cùng nội dung | Quan hệ hiệu lực vẫn một, không tạo phí hoặc dòng phiếu thứ hai |
| AC-05 | Dòng `D02` đi kèm mã `CD-M01` thay vì `CD-M02` | Mở xung đột; chưa phát hành quan hệ sai; người phụ trách được ghi rõ |
| AC-06 | Người có quyền duyệt `DEC-M02` và bên sử dụng xác nhận bản đúng | Quan hệ hiện hành đúng, giữ thông điệp sai và căn cứ; kết thúc đúng phạm vi vụ việc |
| AC-07 | Có phản hồi dựa trên phiếu v1 sau khi v2 đã thay thế | Không khôi phục dòng cũ tự động; lưu và rà soát nếu mâu thuẫn |
| AC-08 | Xuất báo cáo sau nhận v2 sửa metadata của `KQ-M01` | Một bản đầu ra, hai phiên bản; không tăng dịch vụ hoặc tiền |
| AC-09 | Xác nhận hoàn 100.000 chưa tới | Tiền đang giữ vẫn 300.000; hiển thị phải hoàn riêng và BH còn phải thu 300.000 |
| AC-10 | Xác nhận hoàn thành công 100.000 tới đúng giao dịch | Thuần NB 200.000, phải thu BH 300.000; nhận lặp không giảm tiền lần hai |
| AC-11 | Vai trò tài chính mở danh sách đối soát | Chỉ thấy trường cần thiết theo quyền; không tự có nội dung kết quả |
| AC-12 | Nghi trùng hai hồ sơ nhưng chưa có quyết định | Không tự gộp, không tự chuyển liên kết hoặc khoản thu; có người theo dõi xác minh |

Các AC trên là quy tắc của tình huống học tập, không phải tiêu chuẩn chất lượng xét nghiệm hoặc chính sách bắt buộc ở mọi cơ sở.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hệ quả | Hướng sửa yêu cầu |
|---|---|---|
| Mỗi phiếu có đúng một mã mẫu | Không thể phân biệt các dòng có mã hoặc trạng thái khác nhau | Nêu rõ dòng nguồn và bảng quan hệ có căn cứ |
| Cứ có mã là đã có sự kiện | Báo cáo kết luận sai tiến độ từ mã dành trước | Tách trạng thái cấp mã và xác nhận đầu vào |
| Mỗi lần in là một mẫu mới | Phình số đếm, có nguy cơ tính phí trùng | Mã lần in riêng, tham chiếu cùng bản ghi |
| Ghép theo họ tên hoặc thứ tự dòng | Gán nhầm chủ thể hoặc yêu cầu | Khóa nguồn, phiên bản và xác nhận thẩm quyền |
| Sửa quan hệ bằng ghi đè | Không giải thích được kết quả và chứng từ cũ | Lưu bản trước/sau, lý do và quyết định |
| Phiếu bị hủy thì xóa mọi mã liên quan | Mất dấu vết mã dành trước và bản đã phát hành | Kết thúc đúng phạm vi, không tái cấp mã |
| Bản kết quả sửa tạo dịch vụ mới | Thu trùng theo số phiên bản | Kiểm tra sự kiện cung cấp và chính sách phí riêng |
| Hai hệ thống cùng chuỗi mã là cùng đối tượng | Gộp sai dữ liệu liên cơ sở | Giữ bên cấp, loại mã và giá trị |
| Nhật ký truy cập đủ thay quyết định nghiệp vụ | Có dấu vết thao tác nhưng không đủ thẩm quyền | Liên kết cả quyết định, nguồn gốc và sự kiện truy cập |
| Dữ liệu khớp nghĩa là tài khoản đã tất toán | Bỏ mất công nợ hoặc phải hoàn còn mở | Báo riêng kết luận dữ liệu và kết luận tài chính |

## Bài thực hành

Các bài dưới đây độc lập với nhau và với ca chính. Chỉ dùng bản ghi hư cấu, không tìm hoặc xử lý hồ sơ/mẫu thật.

### Bài 1: Hai lần in và một phản hồi lặp

Có `CD-X/v1`, phiếu `PL-X/v1:D1` và bản ghi `SYS-X:MX-01` được xác nhận hợp lệ bằng `ACK-X`. Nhãn đã in lần một; lần in lại giữ cùng mã. Sau đó `ACK-X` cùng nội dung được gửi lại.

Hãy lập bảng đếm số chỉ định, phiếu, bản ghi mã mẫu, lần in và quan hệ hiệu lực. Nêu dữ kiện nào chứng minh phản hồi lặp không tạo một dịch vụ mới.

### Bài 2: Chuỗi mã giống nhau giữa hai cơ sở

`SYS-A:017` thuộc `HS-A/LK-A/CD-A`; `SYS-B:017` thuộc `HS-B/LK-B/CD-B`. Chưa có quyết định ánh xạ hồ sơ hoặc định danh. Màn hình chỉ hiện `017` và người dùng muốn gộp hai dòng.

Hãy đề xuất bộ khóa hiển thị tối thiểu, một trạng thái ngoại lệ và người chịu trách nhiệm xác minh. Nêu điều không được tự thực hiện chỉ từ cùng giá trị mã.

### Bài 3: Chờ hoàn không phải đã hoàn

Ca tài chính độc lập có hai dòng đủ căn cứ: dịch vụ X 400.000, Y 200.000. Quyết định hủy toàn bộ Y và giảm phí đã có hiệu lực, không có phí hủy. Nghĩa vụ cuối X gồm NB 160.000, bên chi trả giả lập 240.000. NB đã nộp 360.000; bên chi trả chưa trả. Khoản hoàn NB 200.000 được duyệt nhưng chưa có xác nhận giao dịch.

Hãy tính phí ròng, tiền đang giữ, phải thu, phải hoàn. Tính lại sau khi giao dịch hoàn 200.000 thành công. Nêu vì sao in lại nhãn hoặc sửa metadata kết quả không thay các số đó trong giả định đã nêu.

### Bài 4: Sửa quan hệ sau khi đã có bản đầu ra

Quan hệ `REL-Z/v1` từng chỉ ra `CD-Z1→MZ-01`, và nguồn đã phát hành `KQ-Z/v1` tham chiếu quan hệ đó. Người kiểm tra tìm thấy mâu thuẫn với dòng nguồn; chưa có quyết định đính chính. Một nhân viên điều phối muốn đổi trực tiếp thành `CD-Z2→MZ-01` trên mọi màn hình.

Hãy mô tả phạm vi vụ việc, người được quyền xác minh, bằng chứng trước/sau cần giữ và trách nhiệm của nguồn phát hành kết quả. Nêu vì sao đổi cột hiển thị không chứng minh bản đã phát hành đã được xử lý đúng.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Đơn vị đếm | Số lượng sau các sự kiện | Vì sao |
|---|---:|---|
| Chỉ định | 1 | CD-X/v1 không đổi |
| Mã phiếu / phiên bản | 1 / 1 | PL-X/v1 vẫn là bản được tham chiếu |
| Bản ghi mã | 1 | Hai lần in đều trỏ SYS-X:MX-01 |
| Lần in | 2 | Lần in lại là một sự kiện thể hiện riêng |
| Quan hệ hiệu lực | 1 | ACK-X lặp cùng nguồn, khóa và nội dung trả cùng kết luận |

Bằng chứng chống tạo mới là khóa tương quan về ACK-X đã xử lý, đúng dòng PL-X/v1:D1 và cùng cặp CD-X/v1–MX-01. Một lần nhận thông điệp mới hoặc một lần in mới không cung cấp căn cứ về một dịch vụ mới; vẫn lưu lần nhận lặp để truy vết.

**Bài 2.** Hiển thị tối thiểu bên cấp/hệ thống, loại mã và giá trị, kèm HS/LK/CD mà vai trò được xem. Ví dụ giữ riêng `SYS-A / SPECIMEN-RECORD / 017` và `SYS-B / SPECIMEN-RECORD / 017`, không chỉ `017`. Mở ngoại lệ `PENDING_IDENTITY_MAPPING` của mô hình nội bộ, giao quản trị định danh xác minh chủ thể và người quản trị quan hệ kiểm tra nguồn. Chưa có quyết định thì không gộp hồ sơ, không chuyển liên kết, không gộp lượt hoặc tiền. Ngay cả khi có ánh xạ cùng người về sau, từng quan hệ và phạm vi tài khoản vẫn cần kiểm tra thẩm quyền riêng.

**Bài 3.** Phí ròng = 600.000 − 200.000 = **400.000**, bằng NB 160.000 + bên chi trả 240.000. Trước xác nhận hoàn: tiền giữ NB 360.000, phải thu bên chi trả 240.000, phải hoàn NB 200.000; NB không phải nộp thêm. Đối chiếu **400.000 = 360.000 + 240.000 − 200.000**. Sau khi hoàn thành công: tiền thuần 160.000, phải thu 240.000, phải hoàn 0; **400.000 = 160.000 + 240.000**. Không có tiền hoàn cho bên chưa trả. In lại hoặc sửa metadata không thay phạm vi dịch vụ/căn cứ tài chính trong đề nên không sinh thêm phí hoặc điều chỉnh. Giữ chứng từ giảm phí, phê duyệt hoàn và xác nhận giao dịch là ba bằng chứng riêng.

**Bài 4.** Chưa đủ căn cứ để khẳng định CD-Z2 đúng. Mở vụ việc cho REL-Z/v1 và KQ-Z/v1, giữ chủ điều phối dữ liệu; người quản trị nguồn và người duyệt đính chính kiểm tra đúng chủ thể, lượt, dòng nguồn, bản quyết định và quyền. Lưu bản tin gây nghi ngờ, REL-Z/v1, bản đã phát hành và danh sách phía sử dụng được phép. Chỉ khi có quyết định hợp lệ mới lập bản quan hệ kế tiếp, tham chiếu bản cũ và lý do; không ghi đè. Nguồn phát hành kết quả xác minh tác động và quyết định bản thay thế theo quyền, có chuỗi phiên bản cùng thông báo hợp lệ. Nếu không cần đổi kết quả, phải lưu căn cứ quyết định ấy, không bỏ bước đánh giá.

| Tiêu chí | Given | When | Then |
|---|---|---|---|
| EX4-01 | Chỉ có mâu thuẫn, chưa có quyết định | Điều phối đề nghị đổi sang CD-Z2 | Chưa công bố liên kết mới; giữ vụ việc và người phụ trách, không tự chọn CD-Z2 |
| EX4-02 | Quyết định đúng quyền đã xác nhận cặp cần đính chính | Lập bản quan hệ mới | Giữ v1, bản kế tiếp có căn cứ/người/giờ và quan hệ thay thế |
| EX4-03 | Bản kết quả v1 đã phát hành | Quan hệ nguồn được đính chính | Nguồn phát hành phải xác minh tác động; cột hiển thị mới không được dùng thay kết luận về bản phát hành |
| EX4-04 | Chưa đủ phản hồi của phía sử dụng | Tổng hợp trạng thái vụ việc | Báo phần đã sửa/phần còn chờ riêng, không xóa dấu vết hoặc đóng hộ toàn chuỗi |

Mô hình này chỉ xử lý tính đúng đắn của bản ghi hành chính trên thẻ mô phỏng, không đánh giá nội dung hoặc vật liệu thật.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tìm thấy một mã đã dành trước chưa đủ để ghi liên kết CONFIRMED?
2. Một phiếu có ba dòng có bắt buộc báo ba quan hệ hiện hành được xác nhận không? Cần tách các đơn vị đếm nào?
3. Nếu cùng mã sự kiện nhưng nội dung khác lần đầu, vì sao không xử lý như lần gửi lại thông thường?
4. Quyết định đính chính quan hệ ở nguồn đã đủ để kết luận mọi hệ thống dùng bản đúng chưa?
5. Nguồn gốc phiên bản và nhật ký truy cập khác nhau ở bằng chứng nào?
6. Vì sao sau khi dữ liệu đã khớp, tài chính vẫn có thể còn mở? Với ca chính, phải thu BH có giảm do NB được hoàn không?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. Mã dành trước chỉ chứng minh đã cấp định danh. CONFIRMED cần nguồn đủ quyền, đúng chủ thể/lượt/dòng nguồn, phiên bản và bằng chứng xác nhận trong phạm vi đã nêu; không suy ra một sự kiện từ việc in mã.
2. Không. Ba dòng nguồn có thể còn chờ, bị hủy hoặc chưa đủ căn cứ. Tách mã chỉ định, mã phiếu, phiên bản phiếu, bản ghi mã, liên kết hiệu lực, lần in và phiên bản đầu ra; mỗi báo cáo chọn một đơn vị đếm và bộ lọc rõ ràng.
3. Khóa giống nhưng nội dung khác là mâu thuẫn cần xác minh, không còn là lặp cùng sự kiện đã được nhận. Giữ cả hai dữ kiện, không ghi đè kết luận hoặc tạo thêm quan hệ cho qua; chuyển đúng người xử lý.
4. Chưa. Cần đối chiếu phiên bản phía sử dụng đã chấp nhận và các tham chiếu bị ảnh hưởng, nhất là bản đã phát hành. Sửa nguồn là một kết luận; đồng bộ nghiệp vụ toàn phạm vi là kết luận khác với bằng chứng riêng.
5. Nguồn gốc phiên bản trả lời bản này dựa trên hoạt động, dữ liệu nguồn và ai chịu trách nhiệm tạo/sửa; nhật ký truy cập trả lời ai đã xem/xuất/in hoặc bị từ chối ở phạm vi nào. Có log thao tác không thay quyết định nghiệp vụ đủ quyền.
6. Dữ liệu khớp không đồng nghĩa đã nhận/chi tiền. Ca chính vẫn có BH phải thu 300.000; hoàn NB 100.000 chỉ giải quyết tiền dư của người nộp đã xác định, không bù nợ BH. Chỉ sau bằng chứng giao dịch mới đổi số thực hoàn; phần phải thu cần người theo dõi riêng.

</details>

## Câu hỏi cần chốt trước khi bàn giao đặc tả

- Mã do ai cấp, có duy nhất trong phạm vi nào, và mã đã dành trước có được tái dùng không?
- Nguồn nào có quyền xác nhận từng loại sự kiện, và nhận thông điệp khác xác nhận nghiệp vụ thế nào?
- Một phiếu có thể có bao nhiêu dòng; một dòng có thể liên kết bao nhiêu mã theo quyết định đầu vào hợp lệ?
- Ai được phép xác nhận nhiều quan hệ, ai được phép sửa quan hệ và ai chịu trách nhiệm trong thời gian chờ?
- Bản phiếu, liên kết và kết quả được đánh phiên bản riêng ra sao; cách xem kết luận tại mốc chốt cũ là gì?
- Khi nghi trùng hồ sơ, đâu là đầu mối xác minh và phạm vi tự động hóa phải chờ quyết định?
- Các hệ thống sử dụng liên kết phản hồi phiên bản đã nhận như thế nào; có báo cáo riêng phần chưa nhất quán không?
- Phí dựa trên căn cứ nào; ai duyệt điều chỉnh; nguồn nào chứng minh đã chi hoàn thành công?
- Vai trò nào chỉ cần trạng thái, vai trò nào được đọc chi tiết; việc in/xuất có lưu vết gì?

Đặc tả đạt yêu cầu khi một người kiểm thử có thể tái dựng từng quan hệ và từng số đếm bằng bộ dữ kiện hư cấu, chỉ ra phạm vi chưa xác minh, và biết ai phải làm bước tiếp theo. Không đánh giá chất lượng bài bằng số trường dữ liệu hoặc số trạng thái đã thêm.

## Checklist trước khi xuất bản

- [ ] Tất cả ví dụ là bản ghi và thẻ mô phỏng phi sinh học, không có hoạt động hay hướng dẫn chuyên môn thực tế.
- [ ] Mã hồ sơ, lịch, lượt, chỉ định, phiếu, mã mẫu, quan hệ, lần in và phiên bản đầu ra không bị dùng thay nhau.
- [ ] Mỗi định danh liên hệ thống giữ bên cấp, loại mã và giá trị; không gộp chỉ vì cùng chuỗi hiển thị.
- [ ] Từng liên kết hiệu lực truy về đúng dòng/phiên bản chỉ định, phiếu và căn cứ xác nhận đủ quyền.
- [ ] Mã dành trước, liên kết đã xác nhận, mã không dùng và bản nhập sai được phân biệt; mã kết thúc không bị tái cấp trong ca.
- [ ] Có nhánh nhận lặp cùng nội dung, khóa trùng khác nội dung, phản hồi bản cũ và sự kiện thiếu nguồn.
- [ ] Đính chính giữ bản trước/sau, quyết định, người/giờ và vụ việc; không sửa hộ bản đầu ra đã phát hành.
- [ ] Có chủ việc trong thời gian chờ xác minh hoặc chờ phía sử dụng xác nhận đúng phiên bản.
- [ ] Ca chính đếm đúng 3 chỉ định lịch sử, 3 mã dành trước, 2 quan hệ xác nhận, 2 mã phiếu/3 phiên bản và 2 lần in MAU-001.
- [ ] Đầu ra KQ-M01 có 2 phiên bản nhưng không tăng số dịch vụ hoặc phí khi chỉ sửa metadata.
- [ ] Hai thời điểm tiền được phân biệt: 500.000 = 300.000 + 300.000 − 100.000 trước hoàn; 500.000 = 200.000 + 300.000 sau hoàn thành công.
- [ ] Báo cáo xuất đúng phạm vi quyền, ba lớp dấu vết có liên kết và các nguồn tham khảo chỉ dùng trong phạm vi cấu trúc dữ liệu.

## Kết luận

Liên kết đúng không phải là đặt ba mã cạnh nhau. Đó là khả năng trả lời: đúng chủ thể và lượt nào, đúng chỉ định và bản phiếu nào, mã do đâu cấp, ai xác nhận quan hệ, quyết định nào cho phép thay đổi và những nơi nào còn dùng bản cũ. Giữ riêng định danh, quan hệ, phiên bản, lần in, bản đầu ra và dòng tiền giúp hệ thống không tạo tiến độ giả hoặc nghĩa vụ thu trùng, đồng thời vẫn bảo toàn những việc cần tiếp tục xác minh.

## Tài liệu tham khảo

Các nguồn dưới đây được dùng để đối chiếu **cấu trúc thông tin**, không thay thế quy trình hoặc thẩm quyền của một cơ sở:

1. [HL7 FHIR R4 – ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html): phân biệt bản ghi yêu cầu dịch vụ với đối tượng theo dõi công việc và bản đầu ra. Bài chỉ dùng ranh giới dữ liệu đó, không dùng ví dụ chuyên môn của chuẩn làm hướng dẫn thực hành.
2. [HL7 FHIR R4 – Specimen](https://hl7.org/fhir/R4/specimen.html): tham khảo các trường định danh, chủ thể và tham chiếu yêu cầu. Bài không triển khai nội dung kỹ thuật khác của tài nguyên này; phiếu điều phối và các trạng thái mô phỏng không được tuyên bố tương đương một tài nguyên chuẩn hoàn chỉnh.
3. [HL7 FHIR R4 – Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo cách gắn hoạt động và chủ thể chịu trách nhiệm với nguồn gốc một phiên bản, để thiết kế căn cứ đính chính có thể truy lại.
4. [HL7 FHIR R4 – AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo mô hình nhật ký sự kiện, kết quả truy cập và ranh giới giữa nhật ký truy cập với nguồn gốc dữ liệu. Việc có tài nguyên nhật ký không tự chứng minh thẩm quyền nghiệp vụ.

Các tên bảng, trạng thái nội bộ, chính sách số lượng quan hệ, mã sự kiện và phép đối soát tiền trong bài là thiết kế hư cấu cho việc học BA. Khi ánh xạ sang một chuẩn hoặc một hệ thống cụ thể, cần có đặc tả phiên bản và quy tắc được đơn vị có thẩm quyền xác nhận; không đổi nhãn nội bộ thành nhãn chuẩn chỉ vì chúng trông giống nhau.
