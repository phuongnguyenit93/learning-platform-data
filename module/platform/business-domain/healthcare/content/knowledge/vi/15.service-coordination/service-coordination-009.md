# Xử lý hai bộ phận cùng nhận một chỉ định mà không thực hiện trùng

> **Trọng tâm bài học:** Tách nhận kỹ thuật, nhận việc và quyền thực hiện để xác định đúng bộ phận được làm từng phần của một chỉ định. **Nguyên tắc cốt lõi:** Chỉ một quyền thực hiện có hiệu lực trên cùng phạm vi chống trùng; mọi giao lại phải giữ phiên bản, phần đã làm, nguồn gốc đầu ra và căn cứ đối soát tiền.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân loại một phản hồi vào ba mức nhận và chỉ ra bằng chứng còn thiếu trước khi cấp quyền thực hiện.
2. Xác định phạm vi chống trùng bằng chỉ định gốc, phần việc và lần thực hiện; phân biệt phiên bản mới với nhu cầu mới.
3. Lập gói bàn giao có mốc chấm dứt quyền cũ, hiệu lực quyền mới, người chịu trách nhiệm và nguồn gốc phần đã làm.
4. Viết tiêu chí chấp nhận kiểm chứng được cho tranh chấp, phản hồi muộn và thay đổi phiên bản trong lúc bàn giao.
5. Đối soát nghĩa vụ người bệnh/bảo hiểm, tiền đã thu, phải thu và phải hoàn cho ca tiếp tục hoặc hủy phần chưa làm.

## 1. Phạm vi và vấn đề cần giải quyết

Trong điều phối dịch vụ, việc hai bộ phận đều nhìn thấy một chỉ định không nhất thiết là lỗi. Bản sao có thể được gửi cho nhiều nơi để xác nhận khả năng tiếp nhận, để theo dõi hoặc để phối hợp các phần việc khác nhau. Rủi ro phát sinh khi cả hai nơi đều hiểu rằng mình được phép thực hiện **cùng một phần việc, của cùng một lần yêu cầu**.

Bài này thuộc **BUSINESS_DOMAIN_HEALTHCARE**, tập trung vào vận hành từ lịch, tiếp nhận, lượt, chỉ định, kết quả đến viện phí/bảo hiểm. Kiến thức BA nền tảng như phân tích bên liên quan, trạng thái, quy tắc nghiệp vụ và tiêu chí chấp nhận được vận dụng vào một tình huống điều phối cụ thể, không trình bày lại toàn bộ phương pháp BA.

> Tất cả mã, đơn vị, mốc giờ, số tiền và quy tắc trong bài đều là giả lập để học và kiểm thử nghiệp vụ. Không có dữ liệu người bệnh thật. Bài không hướng dẫn thao tác lâm sàng, chẩn đoán, điều trị hoặc khai thác hệ thống kỹ thuật. Việc công nhận giá trị chuyên môn của phần đã làm thuộc người có thẩm quyền chuyên môn, không thuộc quyết định của BA, quầy tiếp nhận hay phần mềm điều phối.

Khi phân tích yêu cầu, người học cần giải được bốn câu hỏi:

1. Hai thông báo có thực sự nói về cùng một phạm vi công việc không?
2. Ai được làm, ai chỉ xác nhận đã nhận và ai chịu trách nhiệm khi chưa phân xử xong?
3. Nếu phải giao lại, phần đã làm, kết quả và phiên bản nào phải được giữ?
4. Sổ phí, khoản đã thu và phân bổ trách nhiệm giữa người bệnh, bên bảo hiểm giả lập và cơ sở thay đổi thế nào?

Mục tiêu không phải là làm biến mất một dòng trên danh sách chờ. Mục tiêu là giữ **một quyền thực hiện có hiệu lực cho mỗi phần việc cần chống trùng**, không bỏ sót trách nhiệm, không làm mất sự kiện thực tế và không thu trùng.

## 2. Phân biệt đối tượng trước khi kết luận trùng

### 2.1. Hồ sơ, lịch, lượt, chỉ định và kết quả không thay thế cho nhau

| Đối tượng | Ý nghĩa trong bài | Không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh `HS-091` | Danh tính giả lập và các liên kết hồ sơ | Hai dòng cùng hồ sơ thì mọi yêu cầu dịch vụ đều trùng |
| Lịch `LH-091` | Kế hoạch có mặt tại cơ sở, có thể đổi hoặc hủy | Có lịch nghĩa là đã tiếp nhận hoặc đã có quyền thực hiện |
| Lượt `LT-091` | Lần tiếp nhận vận hành cụ thể | Một lượt chỉ được có một chỉ định |
| Chỉ định `CD-091`, phiên bản `v3` | Nhu cầu dịch vụ và phạm vi đã được người có thẩm quyền xác lập | Gửi đến hai bộ phận tức là phát sinh hai nhu cầu độc lập |
| Phần việc `PV-091-B` | Đơn vị thực hiện được tách và quản lý trong điều phối | Mọi bộ phận tham gia đều phải làm lại toàn bộ chỉ định |
| Lần giao việc `GV-091/7` | Quyết định ai chịu trách nhiệm phần việc, hiệu lực và điều kiện | Một lần giao cũ còn quyền sau khi đã bị thay thế |
| Kết quả `KQ-091/1` | Đầu ra có nguồn gốc, trạng thái và phiên bản | Có tệp đính kèm nghĩa là đã được phép công bố hoặc ghi phí |
| Dòng phí `DP-091-B` | Khoản phí gắn với phạm vi dịch vụ và căn cứ tính phí | Số thông báo nhận việc bằng số lần được tính phí |

Một lịch trùng có thể cần sửa lịch nhưng không hủy chỉ định. Hai hồ sơ nghi trùng cần quy trình xác minh và phê duyệt riêng, không tự gộp chỉ vì đang tranh chấp giao việc. Một chỉ định bị hủy sau thu tiền cần xử lý phần thực tế đã làm và hoàn/điều chỉnh tiền riêng, không dùng thao tác xóa lịch để thay thế.

### 2.2. Xác định đúng phạm vi chống thực hiện trùng

BA cần mô tả khóa đối chiếu **nghiệp vụ**, không chỉ yêu cầu “kiểm tra cùng mã dịch vụ”:

- Mã chỉ định gốc và liên kết thay thế, nếu có.
- Hồ sơ và lượt liên quan đã được xác minh.
- Phần việc hoặc cấu phần thực hiện.
- Lần thực hiện được phê duyệt trong chỉ định, nếu nghiệp vụ cho phép lặp.
- Phạm vi địa điểm hoặc tổ chức trong thỏa thuận điều phối.
- Phiên bản chỉ định được giao và nội dung thay đổi có ảnh hưởng đến phần việc không.

Trong bài, phạm vi `CD-091 / PV-B / lần-1` chỉ có một đơn vị được phép thực hiện tại một thời điểm. Phiên bản là điều kiện để xác minh quyết định, **không phải cách tạo ra một lần thực hiện mới**. Nhận `v3` sau `v2` không mặc nhiên cho phép thực hiện thêm một lần.

Hai yêu cầu khác mã nhưng cùng người bệnh, dịch vụ và thời điểm chỉ là **nghi trùng**. Người có thẩm quyền phải xác định đó là hai nhu cầu độc lập, bản nhập trùng hay yêu cầu thay thế. Không tự hủy một yêu cầu chỉ bằng so khớp tên hoặc mã dịch vụ.

Một chỉ định cũng có thể có hai phần việc hợp lệ giao cho hai bộ phận khác nhau. Quy tắc “một chủ sở hữu” áp dụng cho từng phạm vi cần chống trùng, không cấm mọi phối hợp nhiều đơn vị trên toàn bộ chỉ định.

## 3. Ba mức xác nhận bắt buộc tách biệt

| Mức | Câu hỏi được trả lời | Bằng chứng tối thiểu | Có cho phép thực hiện không? |
|---|---|---|---|
| Nhận kỹ thuật | Thông báo/bản ghi đã đến kênh hoặc danh sách của bên nhận chưa? | Mã thông báo, nơi nhận, thời điểm, mã và phiên bản đối tượng được chuyển | Không |
| Nhận việc | Bộ phận có xác nhận đã xem, hiểu phạm vi và có thể nhận trách nhiệm theo điều kiện được đề nghị không? | Người xác nhận, phạm vi, khả năng nhận, phiên bản đã đọc, điều kiện hoặc lý do từ chối | Chưa đủ nếu chưa có quyết định giao có hiệu lực |
| Quyền thực hiện | Ai được bắt đầu hoặc tiếp tục phần việc cụ thể theo quyết định hiện hành? | Quyết định giao việc có hiệu lực, đúng phần việc, đúng phiên bản, người/bộ phận có quyền, không có điều kiện chặn | Có, trong đúng giới hạn được giao |

Ví dụ, hai bộ phận A và B cùng xác nhận “đã nhận thông báo” không tạo ra hai quyền thực hiện. Hai bộ phận cùng xác nhận “có khả năng nhận” là hai đề nghị tiếp nhận. Điều phối phải chọn hoặc phân chia phạm vi rõ ràng trước khi quyền thực hiện có hiệu lực.

Ngược lại, phản hồi nhận kỹ thuật thất lạc không chứng minh bên nhận chưa làm. Khi không rõ công việc đã bắt đầu hay chưa, cần xác minh sự kiện thực tế và giữ trạng thái chưa chắc chắn. Không tự giao lại chỉ vì quá hạn chờ một phản hồi điện tử.

HL7 FHIR R4 phân biệt bản ghi yêu cầu dịch vụ `ServiceRequest` với việc theo dõi hoạt động hoàn thành bằng `Task`. Đây là cơ sở tham khảo để không đồng nhất chỉ định với mọi bước giao việc. Mô hình ba mức xác nhận ở trên là thiết kế nghiệp vụ của ca học tập, không phải ba trạng thái bắt buộc do FHIR quy định. [Tham khảo ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html), [Task](https://hl7.org/fhir/R4/task.html).

## 4. Các quy tắc bất biến cần chốt với bên nghiệp vụ

1. **Một quyền hiệu lực trên một phạm vi chống trùng.** Không có hai quyền cùng cho phép bắt đầu `PV-B/lần-1` trong cùng khoảng hiệu lực.
2. **Nhìn thấy không bằng được phép làm.** Quyền xem danh sách, nhận thông báo, nhận việc và bắt đầu là các quyền khác nhau.
3. **Thông báo đến lại không tạo công việc mới.** Mọi lần nhận lại của cùng sự kiện được liên kết để tra cứu; không tăng số lần thực hiện hoặc số lượng tính phí.
4. **Giao lại không tạo lại nhu cầu.** Giữ liên kết chỉ định gốc, phần việc, lần thực hiện và lịch sử quyết định giao.
5. **Tranh chấp phải có người phụ trách.** Không để cả A và B cùng cho rằng bên kia đang giải quyết; cũng không để điều phối biến mất khỏi trách nhiệm khi hai bên chưa thống nhất.
6. **Không xóa sự kiện đã xảy ra.** Thu hồi quyền tương lai không phủ nhận công việc thực tế đã ghi nhận hoặc làm mất đầu ra trước đó.
7. **Phiên bản cũ không tự khôi phục quyền cũ.** Một phản hồi đến muộn phải được đối chiếu với quyết định hiện hành trước khi có tác động.
8. **Tiền không đi theo số người nhận thông báo.** Căn cứ phí là phạm vi được phép tính, thực tế đủ điều kiện và chính sách giả lập đã được chấp thuận.
9. **Một nghi trùng chưa phải một kết luận hủy.** Cần lưu căn cứ, người phân xử và kết quả xử lý.
10. **Đóng tranh chấp khác đóng toàn bộ chỉ định.** Có thể đã thống nhất đơn vị thực hiện nhưng vẫn còn kết quả chờ xác nhận, phí chờ điều chỉnh hoặc tiền chờ hoàn.

Các quy tắc này cần có phạm vi áp dụng và ngoại lệ được phê duyệt. Không dùng một nhãn “chống trùng” để chặn các lần lặp hợp lệ đã có thẩm quyền cho phép.

## 5. Vai trò và trách nhiệm trong lúc tranh chấp

| Vai trò | Được quyết định/ghi nhận | Không được tự quyết |
|---|---|---|
| Nơi phát hành chỉ định có thẩm quyền | Xác nhận mục đích, phiên bản và phạm vi chỉ định; phê duyệt sửa/hủy theo quy trình | Không biến việc gửi lại thông báo thành nhu cầu mới ngoài quy trình |
| Điều phối viên | Mở vụ việc, xác minh giao việc, ghi người chịu trách nhiệm, đề nghị phương án và theo dõi hạn | Không đánh giá giá trị chuyên môn của đầu ra hoặc tự sửa nghĩa chỉ định |
| Người phê duyệt điều phối | Chọn đơn vị, chốt chuyển giao, gỡ xung đột theo thẩm quyền đã định | Không duyệt phí thay người có thẩm quyền tài chính nếu không được phân quyền |
| Bộ phận A/B | Xác nhận đã nhận, đã làm đến đâu, bàn giao chứng cứ và nhận đúng phạm vi | Không bắt đầu chỉ vì đã có bản in, cuộc gọi không đủ thẩm quyền hoặc một dòng chờ |
| Người có thẩm quyền xác nhận đầu ra | Kết luận phần nào đủ điều kiện dùng tiếp và trạng thái được phát hành | Không xóa nguồn gốc hoặc thay tác giả của đầu ra cũ |
| Viện phí/tài chính | Xác định dòng được tính, điều chỉnh, hoàn và phân bổ trách nhiệm theo chính sách | Không suy ra “chưa làm” chỉ từ một trạng thái thu hồi giao việc |
| Người giám sát xử lý tranh chấp | Nhận chuyển cấp khi quá hạn hoặc thiếu quyền phân xử | Không coi im lặng là đã đồng ý bàn giao |

### 5.1. Ai giữ trách nhiệm trong khoảng chờ?

Trong ca giả lập, trước tranh chấp A là đơn vị nhận việc có hiệu lực ở lần giao `/7`. Khi tranh chấp được mở:

- Điều phối viên `DPV-01` là **người chịu trách nhiệm giải quyết vụ việc** và cập nhật thông tin cho các bên.
- A vẫn là **đầu mối giữ công việc, phần đã làm và đầu ra** đến khi bàn giao có hiệu lực; không có quyền tự mở rộng phần việc trong lúc bị chặn.
- Quyền bắt đầu phần chưa làm đang tranh chấp được đặt ở trạng thái tạm giữ. B chưa có quyền bắt đầu.
- Người phê duyệt điều phối có thời hạn xử lý và người thay thế đã được định nghĩa.

Nếu trước đó chưa có bên nhận hợp lệ, điều phối là đầu mối theo dõi phần việc đang chờ; A/B không tự nhận quyền. Hết thời hạn chờ chỉ dẫn đến chuyển cấp và thông báo, không tự cấp quyền cho bên đến sau.

Thời hạn trong bài là mục tiêu vận hành giả lập, không phải chỉ dẫn về mức độ khẩn cấp chuyên môn. Nếu xuất hiện vấn đề chuyên môn, chuyển người có thẩm quyền theo quy trình cơ sở; BA không thiết kế cách xử trí chuyên môn trong bài này.

## 6. Tách các chiều trạng thái

Một nhãn “đã nhận” không đủ diễn tả cả yêu cầu, giao việc, thực tế, kết quả và tiền.

| Chiều theo dõi | Trạng thái minh họa | Ví dụ trong tranh chấp |
|---|---|---|
| Chỉ định | Có hiệu lực, chờ xác minh thay đổi, đã thay thế, đã hủy | `CD-091/v3` vẫn có hiệu lực dù giao việc đang tranh chấp |
| Đề nghị nhận việc | Chờ phản hồi, đồng ý có điều kiện, từ chối, hết hiệu lực | B đồng ý nhận phần còn lại nhưng chưa được làm |
| Quyết định giao việc | Đề nghị, có hiệu lực, tạm giữ quyền bắt đầu, đã thu hồi, đã kết thúc | `/7` còn trách nhiệm giữ đầu ra nhưng quyền bắt đầu phần B bị tạm giữ |
| Thực tế phần việc | Chưa bắt đầu, đang xử lý hành chính, tạm dừng, hoàn tất một phần, hoàn tất | A đã hoàn tất cấu phần A, chưa bắt đầu cấu phần B |
| Tranh chấp | Mở, đang xác minh, đã có quyết định, chờ xác nhận thực thi, đã đóng | Có quyết định giao B nhưng chưa đủ điều kiện đóng khi B chưa xác nhận |
| Đầu ra | Bản nháp, chờ xác nhận, được phép phát hành, bị thay thế, cần rà soát | Đầu ra cũ được giữ, chưa được coi là bản chính thức chỉ vì đã chuyển nơi giữ |
| Tài chính | Dự kiến, chờ đối soát, đủ điều kiện tính, đã lập chứng từ, đã thu, đã điều chỉnh | Dòng phí trùng bị giữ để xác minh; khoản đã thu không bị xóa |

Đây là từ vựng minh họa cần được chủ nghiệp vụ duyệt, không phải bảng mã triển khai. FHIR `Task` có mô hình theo dõi hoạt động và trạng thái hoàn thành; việc chia thêm các chiều trạng thái nội bộ phụ thuộc quy trình của từng tổ chức. [Tham khảo Task](https://hl7.org/fhir/R4/task.html).

Một chỉ định đã bị hủy vẫn có thể còn tiền phải hoàn và một đầu ra cần bảo quản theo chính sách. Một phần việc đã hoàn tất không tự chuyển về “chưa làm” khi đổi đơn vị chịu trách nhiệm theo dõi.

## 7. Luồng điều phối không thực hiện trùng

```mermaid
flowchart TD
    A[Hai bộ phận báo đã nhận cùng yêu cầu] --> B[Đối chiếu chỉ định gốc, phần việc, lần thực hiện và phiên bản]
    B --> C{Cùng phạm vi chống trùng?}
    C -->|Chưa đủ căn cứ| D[Mở xác minh; ghi đầu mối và điều kiện chặn]
    C -->|Không| E[Giữ các phần việc độc lập và nêu căn cứ]
    C -->|Có| F[Đối chiếu quyền hiện hành và sự kiện thực tế]
    D -->|Đã thu thập thêm căn cứ| B
    F --> G[Tạm giữ quyền bắt đầu phần đang tranh chấp; giữ phần đã làm]
    G --> H{Có cần giao lại?}
    H -->|Không| I[Xác nhận một đơn vị; thu hồi đề nghị hoặc bản giao sai]
    H -->|Có| J[Chốt phạm vi còn lại, phiên bản và điều kiện bàn giao]
    J --> K[Bên mới xác nhận sẵn sàng; người có quyền phê duyệt]
    K --> L[Chấm dứt quyền cũ và làm hiệu lực quyền mới theo mốc bàn giao]
    I --> M[Thông báo kết luận; xác nhận từng bên đã hiểu]
    L --> M
    M --> N[Đối soát đầu ra, phí, khoản thu và các việc còn mở]
    N --> O[Đóng vụ việc khi đủ bằng chứng; tiếp tục theo dõi nghĩa vụ còn lại]
```

### 7.1. Phát hiện và mở vụ việc

Tín hiệu có thể đến từ người dùng, hai phản hồi nhận việc, hai danh sách chờ hoặc hai dòng phí dự kiến. Cần ghi:

- Mã vụ việc, phạm vi nghi trùng và lý do phát hiện.
- Người báo, người đang phụ trách xử lý và mốc phải phản hồi.
- Hai bản nhận đang nói tới phiên bản nào.
- Quyết định giao việc nào được coi là hiện hành và căn cứ xác định.
- Thực tế đã bắt đầu, đã tạo đầu ra, đã ghi phí hoặc đã thu gì ở mỗi bên.
- Điểm chưa biết và ai phải xác nhận, tránh điền “chưa làm” thay cho “chưa xác minh”.

### 7.2. Trước khi cho phép bắt đầu

Đầu mối thực hiện phải đối chiếu đồng thời:

1. Đúng hồ sơ, lượt và chỉ định đã được xác minh.
2. Đúng phần việc và lần thực hiện.
3. Đúng phiên bản chỉ định và quyết định giao đang có hiệu lực.
4. Đúng bộ phận/người được trao quyền; không đang bị giữ vì tranh chấp hoặc thay đổi phạm vi.
5. Không có bằng chứng phần việc đó đã hoàn tất ở nơi khác; nếu có, phải chuyển xác minh.
6. Các điều kiện tiếp nhận thuộc vận hành đã được đáp ứng theo quy trình.

Nếu A và B đều yêu cầu quyền gần như đồng thời, kết quả nghiệp vụ hợp lệ chỉ có thể là một bên được cấp quyền cho cùng phạm vi, bên kia nhận kết luận rõ ràng là không được bắt đầu hoặc chờ phân xử. Bài không quy định kỹ thuật khóa dữ liệu hay cơ chế giao dịch; đặc tả cần nêu kết quả và bằng chứng phải quan sát được.

### 7.3. Khi một bên báo đã làm

Không kết luận bên đó có quyền chỉ vì họ đã bắt đầu. Cũng không phủ nhận sự kiện bằng cách xóa bản ghi. Cần tách:

- Việc gì thực sự đã xảy ra, người nào xác nhận và căn cứ nào kèm theo.
- Việc đó có nằm trong quyền có hiệu lực lúc xảy ra không.
- Đầu ra nào phải được giữ, đầu ra nào chờ xem xét và ai được phép công nhận sử dụng tiếp.
- Phần nào chưa làm, phần nào không rõ và có cần tiếp tục giữ quyền bắt đầu ở bên còn lại không.
- Phí nào đủ điều kiện, phí nào phải giữ để xét và phần nào cơ sở phải chịu theo chính sách.

Nếu đã phát sinh thực hiện trùng, mục tiêu chuyển sang ghi nhận sự cố và ngăn lặp thêm. Không “sửa lịch sử” để chỉ còn một đơn vị, không tự động tính cả hai vào nghĩa vụ của người bệnh hay bên bảo hiểm.

## 8. Giao lại đúng phiên bản, không mất phần đã làm

### 8.1. Gói bàn giao tối thiểu

| Nhóm thông tin | Nội dung cần nêu |
|---|---|
| Định danh | Chỉ định gốc, hồ sơ, lượt, phần việc, lần thực hiện, vụ tranh chấp |
| Phiên bản | Phiên bản chỉ định; lần giao cũ; quyết định giao mới; bản đầu ra được chuyển |
| Phạm vi | Đã làm gì, còn lại gì, không được làm lại gì, điểm nào chưa xác minh |
| Trách nhiệm | Bên giữ trước chuyển, bên nhận sau chuyển, người phê duyệt, mốc hiệu lực |
| Đầu ra | Mã đầu ra, tác giả/đơn vị tạo, trạng thái, phiên bản, điều kiện xem và dùng tiếp |
| Tài chính | Dòng phí liên quan, khoản đang giữ, đã lập chứng từ/đã thu, phần chờ điều chỉnh |
| Phản hồi | Bên cũ xác nhận bàn giao, bên mới xác nhận đúng phiên bản và phạm vi, trường hợp từ chối |

Không cần sao chép toàn bộ hồ sơ người bệnh vào gói bàn giao. Bên nhận chỉ được truy cập dữ liệu cần cho phần việc trong giới hạn được phân quyền. Chuyển quyền thực hiện không mặc nhiên cho phép xem toàn bộ hồ sơ hoặc thay đổi mọi đầu ra trước đó.

### 8.2. Trình tự hiệu lực

Trong ca học tập, áp dụng quy tắc chuyển giao sau:

1. Đề nghị giao mới chưa có quyền thực hiện. B xác nhận đã đọc đúng phiên bản và sẵn sàng nhận phần còn lại.
2. A xác nhận tình trạng thực tế và gói bàn giao; nếu chưa liên hệ được, người phê duyệt phải xử lý theo quy trình ngoại lệ có lưu căn cứ, không mặc định là A chưa làm.
3. Người có thẩm quyền phê duyệt mốc chuyển giao. Tại mốc đó, quyền bắt đầu của A với phần còn lại chấm dứt và quyền của B mới có hiệu lực.
4. B đối chiếu quyền hiện hành ngay trước khi bắt đầu. Nếu bản đang cầm không khớp, dừng bước bắt đầu và liên hệ điều phối.
5. Điều phối xác minh A và B đều nhận được kết luận; danh sách chờ, thông báo và sổ phí phản ánh cùng quyết định.

Không để có khoảng chồng quyền thực hiện. Nếu có khoảng trống vì B chưa nhận được quyết định mới, điều phối tiếp tục giữ trách nhiệm theo dõi, phần chưa làm chưa được tự khởi động và thời hạn phải được chuyển cấp khi cần.

### 8.3. Các bản đến muộn và sửa đổi tiếp theo

- B gửi phản hồi đồng ý với `/6` sau khi `/8` đã có hiệu lực: lưu là phản hồi muộn cho `/6`, không khôi phục quyền cũ.
- Chỉ định chuyển `v3` sang `v4` trong lúc đang bàn giao: xác định thay đổi ảnh hưởng phần việc không; người có thẩm quyền xác nhận trước khi tiếp tục. Không chỉ thay số phiên bản trên giấy bàn giao.
- B từ chối sau khi đã được giao: mở quyết định điều phối tiếp, ghi thời điểm và thực tế; không tự phục hồi quyền A.
- Cần sửa kết quả sau khi công bố: tạo phiên bản sửa có liên kết bản trước và người phê duyệt theo quy trình; thông báo đúng bên nhận. Không đổi đơn vị tác giả để làm cho lịch sử khớp với đơn vị được giao sau cùng.

Nguồn gốc phải chỉ ra ai tạo, sửa hoặc xác nhận phiên bản nào. FHIR R4 `Provenance` là tài liệu tham khảo cho việc gắn nguồn gốc với tài nguyên và phiên bản. Quy tắc giao lại ở đây vẫn cần được tổ chức phê duyệt riêng. [Tham khảo Provenance](https://hl7.org/fhir/R4/provenance.html).

## 9. Sản phẩm mẫu: xử lý đầu-cuối A và B cùng nhận `CD-091`

### 9.1. Dữ kiện và chính sách giả lập

Cơ sở giả lập có hai bộ phận A và B cùng đủ điều kiện tiếp nhận một dịch vụ hỗ trợ xử lý tài liệu đầu ra. Bài chỉ mô phỏng việc phân công, xử lý hồ sơ và phát hành đầu ra hành chính; không mô tả hoạt động chuyên môn trên người bệnh.

- Hồ sơ `HS-091`; lịch `LH-091`; lượt tiếp nhận `LT-091` đã được xác minh.
- Chỉ định `CD-091/v3` có một lần thực hiện, gồm cấu phần A trị giá **100.000 đồng** và cấu phần B trị giá **300.000 đồng**.
- Tổng phí gói giả lập **400.000 đồng**. Người bệnh chịu **160.000 đồng**, bên bảo hiểm giả lập chịu **240.000 đồng**, đã xác nhận theo thỏa thuận của ca học tập, không phải quyền lợi bảo hiểm thực tế.
- Phân bổ cấu phần: A là 40.000/60.000 đồng; B là 120.000/180.000 đồng, lần lượt cho người bệnh/bảo hiểm. Không có làm tròn trong ca này.
- Người bệnh đã nộp 160.000 đồng. Chưa nhận tiền bảo hiểm.
- A đang có lần giao có hiệu lực `GV-091/7`. A đã hoàn tất cấu phần A và tạo `KQ-091-A/1`; cấu phần B chưa bắt đầu.
- Một thông báo gửi lại đến B dùng chỉ định `v3` nhưng tham chiếu lần giao cũ `/6`. B đã nhận kỹ thuật và xác nhận có khả năng nhận, chưa có quyền thực hiện.
- Chính sách giả lập: chuyển bộ phận không phát sinh phí chuyển giao; hai bộ phận không cùng được tính cấu phần B một lần. Việc dùng tiếp cấu phần A phải có xác nhận của vai trò được phân quyền.

### 9.2. Diễn biến và quyết định

| Mốc giả lập | Sự kiện | Diễn giải đúng |
|---|---|---|
| 09:00 | A nhận quyết định `/7` và bắt đầu phạm vi được giao | A có quyền theo `/7`, không phải chỉ vì đã đọc thông báo |
| 09:10 | A hoàn tất cấu phần A, lưu đầu ra `/1` | Sự kiện này phải được giữ khi đổi bên thực hiện phần B |
| 09:12 | B nhận lại bản `/6`, phản hồi có thể nhận | Có nhận kỹ thuật và đề nghị nhận việc, chưa có quyền làm |
| 09:13 | Điều phối phát hiện hai bên cùng xuất hiện trên danh sách | Mở `TC-091`, ghi `DPV-01` là đầu mối; giữ quyền bắt đầu phần B để xác minh |
| 09:16 | A và B xác nhận thực tế, đối chiếu chỉ định `v3` | A đã làm cấu phần A, cả hai chưa làm B; bản `/6` không còn là quyền hiện hành |
| 09:19 | Người có quyền xác nhận cấu phần A được dùng tiếp; phê duyệt giao phần B cho B với điều kiện hoàn tất xác nhận bàn giao trước hiệu lực | Không tạo chỉ định mới, không bắt B làm lại cấu phần A; phê duyệt chuẩn bị chưa cho phép B bắt đầu |
| 09:20 | A xác nhận gói bàn giao `v3`, phần B chưa làm và mốc kết thúc quyền phần B dự kiến 09:22 | Giữ bằng chứng phía giao, không chỉ thu phản hồi phía nhận |
| 09:21 | B xác nhận gói bàn giao đúng `v3`, hiểu chỉ nhận phần B | Đủ điều kiện chuẩn bị mốc chuyển, chưa dùng sự đồng ý này thay quyết định hiệu lực |
| 09:22 | Quyết định `/8` có hiệu lực đối với phần B; quyền cũ của A với phần B chấm dứt | Từ đây chỉ B được bắt đầu phần B; A vẫn là đơn vị tạo đầu ra cấu phần A |
| 09:35 | B hoàn tất phần B, lưu đầu ra liên kết phần A và `CD-091/v3` | Không ghi A chưa từng làm; không tạo lần thực hiện thứ hai |
| 09:40 | Đối soát danh sách, đầu ra, phí và kết luận tranh chấp | Đóng `TC-091` khi đủ xác nhận, tiếp tục theo dõi khoản bảo hiểm phải thu |

### 9.3. Trạng thái cuối và chứng cứ phải nhìn thấy

- `CD-091` vẫn là một chỉ định, một lần thực hiện; không sinh chỉ định mới để hợp thức hóa chuyển giao.
- A hoàn tất cấu phần A; quyền làm cấu phần B theo `/7` đã chấm dứt tại mốc bàn giao.
- B hoàn tất cấu phần B theo `/8`; phản hồi muộn cho `/6` nếu đến sau không thay đổi trạng thái này.
- `KQ-091-A/1` giữ nguyên đơn vị tạo, phiên bản và trạng thái đã xác nhận. Đầu ra phần B có mã riêng và tham chiếu nguồn, không ghi đè đầu ra của A.
- Lịch và lượt vẫn có liên kết đúng; không hủy lượt chỉ để gỡ tên A khỏi danh sách chờ.
- Có người mở vụ việc, người phê duyệt, lý do chọn B, thời điểm chuyển quyền và bằng chứng hai bên nhận kết luận.
- Chỉ các vai trò được phép mới xem được gói bàn giao và thay đổi trạng thái thuộc quyền của mình.

### 9.4. Đối soát phí và tiền của ca chính

| Khoản | Tổng | Người bệnh | Bảo hiểm giả lập | Cách xử lý |
|---|---:|---:|---:|---|
| Cấu phần A do A làm, được công nhận | 100.000 | 40.000 | 60.000 | Giữ căn cứ, không tính lại tại B |
| Cấu phần B do B làm theo `/8` | 300.000 | 120.000 | 180.000 | Ghi đúng một lần |
| Dòng B dự kiến ở A nếu đã sinh | 0 sau đối soát | 0 | 0 | Đánh dấu không được tính/điều chỉnh theo trạng thái chứng từ; giữ lịch sử |
| **Nghĩa vụ hợp lệ sau điều phối** | **400.000** | **160.000** | **240.000** | Không có phí chuyển bộ phận |

Người bệnh đã nộp đủ 160.000 đồng nên không thu thêm và không hoàn ở ca chính. Bảo hiểm chưa thanh toán nên còn phải thu 240.000 đồng. Tiền thực nhận hiện là 160.000 đồng, không được báo là đã thu đủ 400.000 đồng. Việc chia doanh thu/chi phí nội bộ A–B là sổ đối soát nội bộ, không tạo thêm nghĩa vụ của người bệnh.

Nếu một dòng đã lên chứng từ hoặc đã thu, không được chỉ đổi về “0” rồi xóa dấu vết. Tài chính cần lập điều chỉnh/hoàn theo quy trình tương ứng, liên kết chứng từ gốc và xác minh kết quả. FHIR R4 mô tả `ChargeItem` là dữ liệu cơ sở phục vụ tính phí và phân bổ chi phí, không phải chính giao dịch chuyển tiền. Điều đó giúp phân biệt ghi nhận dịch vụ với hóa đơn và tiền thực nhận. [Tham khảo ChargeItem](https://hl7.org/fhir/R4/chargeitem.html).

### 9.5. Nhánh độc lập: hủy phần B sau khi đã thu tiền

Đây là nhánh thay thế cho việc B hoàn tất, **không cộng dồn vào ca chính**. Giả định trước khi B bắt đầu, người có thẩm quyền hủy phần B và chính sách giả lập vẫn công nhận cấu phần A, không có phí hủy:

- Nghĩa vụ hợp lệ còn 100.000 đồng: người bệnh 40.000 đồng, bảo hiểm 60.000 đồng.
- Người bệnh đã nộp 160.000 đồng nên số cần hoàn là `160.000 − 40.000 = 120.000 đồng`.
- Bảo hiểm chưa trả: giảm khoản phải thu từ 240.000 còn 60.000 đồng, không ghi “hoàn bảo hiểm 180.000 đồng” vì chưa nhận khoản đó.
- Chỉ khi hoàn thành công 120.000 đồng mới có tiền thực giữ ròng là `160.000 − 120.000 = 40.000 đồng`.
- Trong lúc chờ hoàn, hồ sơ phải ghi “phải hoàn 120.000 đồng”, người phụ trách và hạn xử lý, không báo đã hoàn chỉ vì đã được duyệt.
- Quyền phần B bị chấm dứt, nhưng cấu phần A và đầu ra của A vẫn được giữ theo chính sách; không xóa cả chỉ định để né đối soát.

Nếu chính sách không cho tính cấu phần A riêng hoặc đầu ra A không được công nhận, phải xác minh lại chính sách và nghĩa vụ tương ứng. Không tự áp dụng phép chia tiền ở trên sang mọi loại dịch vụ.

### 9.6. Phiếu kết luận và tiêu chí chấp nhận của ca chính

Phiếu sau là sản phẩm BA đã điền cho **ca chính**, không phải phiếu thực tế hay mẫu bắt buộc của FHIR. Trong ví dụ, người phê duyệt điều phối ký hiệu `PD-01`, người xác nhận đầu ra ký hiệu `XN-01`; đây là hai thẩm quyền khác nhau.

| Trường của phiếu `TC-091` | Nội dung kết luận và bằng chứng |
|---|---|
| Phạm vi phân xử | `HS-091`, `LT-091`, `CD-091/v3`, `PV-091-B/lần-1`; không thay đổi lịch `LH-091` |
| Căn cứ trước chuyển | `/7` là lần giao hiện hành của A; `/6` đến B là bản cũ; xác nhận thực tế 09:16: A đã làm A, cả hai chưa làm B |
| Phần được giữ | `XN-01` xác nhận dùng tiếp `KQ-091-A/1` lúc 09:19; giữ đơn vị tạo A, không làm lại hoặc đổi tác giả |
| Quyết định mới | `PD-01` phê duyệt giao riêng phần B cho B; `/8` hiệu lực 09:22, cùng mốc kết thúc quyền A đối với phần B; không hồi tố |
| Điều kiện bắt đầu | B xác nhận đúng gói `v3` lúc 09:21 và đối chiếu `/8` đang có hiệu lực trước khi bắt đầu; không còn điều kiện chặn |
| Đầu ra sau chuyển | A giữ `KQ-091-A/1`; đầu ra phần B ký hiệu `KQ-091-B/1`, liên kết `CD-091/v3`, `/8` và nguồn phần A; trạng thái phát hành do người có quyền xác nhận |
| Đối soát | Nghĩa vụ hợp lệ 400.000; người bệnh 160.000 đã nộp; bảo hiểm 240.000 chưa nộp; thu thêm 0, phải hoàn 0; dòng B dự kiến ở A không được tính thêm |
| Đóng và theo dõi | `DPV-01` lưu xác nhận A/B đã nhận kết luận, đối chiếu danh sách và phí lúc 09:40; đóng tranh chấp, giao tài chính theo dõi phải thu bảo hiểm 240.000; không đánh dấu toàn bộ tài chính đã xong |

**Bốn điểm phân tích thiết kế:**

1. Gắn quyền với `PV-091-B/lần-1` thay vì toàn bộ tên dịch vụ để cho phép phối hợp hợp lệ mà không cấp hai quyền làm cùng phần B.
2. Tách lúc B sẵn sàng nhận khỏi mốc `/8` hiệu lực để phản hồi 09:21 không vô tình cho phép làm trước chuyển giao; cùng mốc 09:22 kết thúc quyền cũ giúp nghiệm thu được điều kiện không chồng quyền.
3. Giữ `KQ-091-A/1` và quyết định của `XN-01` riêng với quyết định giao việc của `PD-01`, vì chuyển nơi làm phần B không trao quyền sửa nguồn gốc hay tự công nhận đầu ra A.
4. Đóng `TC-091` nhưng giữ khoản phải thu có người theo dõi, vì giải quyết xung đột giao việc không đồng nghĩa bảo hiểm đã trả tiền. Sổ phân bổ A–B cũng không phải khoản thu thêm từ người bệnh.

| Mã | Given: tiền điều kiện | When: sự kiện | Then: kết quả và bằng chứng cần có |
|---|---|---|---|
| AC-01 | `/7` hiện hành; B chỉ nhận lại `/6` | B xác nhận có thể nhận phần B | Không cấp quyền bắt đầu cho B; lưu đúng ba mức xác nhận, phiên bản và lần giao tham chiếu |
| AC-02 | A đã làm phần A; gói `v3` đã được A/B xác nhận, `XN-01` công nhận đầu ra A và `PD-01` duyệt chuyển | Tới mốc 09:22 của `/8` | Chỉ B có quyền làm phần B; A không mất lịch sử phần A; có xác nhận kết luận từ hai bên và hai mốc quyền không chồng nhau |
| AC-03 | `/8` có hiệu lực | Phản hồi đồng ý `/6` tới muộn | Giữ `/8`; liên kết phản hồi với `/6`, lưu thời điểm nhận thực tế và lý do không làm hiệu lực lại bản cũ |
| AC-04 | Ca chính hoàn tất, người bệnh nộp 160.000, bảo hiểm chưa trả | Tài chính đối soát hai dòng dự kiến cho phần B | Phần B chỉ tính 300.000 một lần; tổng 400.000, phải thu bảo hiểm 240.000; có lịch sử dòng ở A không được tính hoặc chứng từ điều chỉnh nếu cần |
| AC-05 | Nhánh độc lập 9.5 được phê duyệt, B chưa bắt đầu và A vẫn được công nhận | Tài chính duyệt yêu cầu hoàn 120.000 | Nghĩa vụ còn 100.000, bảo hiểm phải thu 60.000; ghi phải hoàn 120.000 nhưng đã hoàn 0 cho đến khi có bằng chứng chi thành công; quyền B đã kết thúc và đầu ra A còn nguyên |

AC-05 thay thế nhánh hoàn tất phần B, không được dùng đồng thời với kết luận tài chính của AC-04. Nếu tiền hoàn thất bại, giữ nghĩa vụ phải hoàn và người xử lý, không báo tiền giữ ròng đã giảm xuống 40.000.

## 10. Các ngoại lệ thường gặp

| Tình huống | Rủi ro nếu xử lý vội | Cách đặc tả đúng về nghiệp vụ |
|---|---|---|
| B chỉ có bản in cũ nhưng cho rằng đã được giao | Thực hiện theo quyền hết hiệu lực | Yêu cầu đối chiếu quyết định hiện hành; có kênh xác minh và người phụ trách khi không tra được |
| A không phản hồi đúng hạn | Giao lại trong khi A có thể đã làm | Chuyển cấp, xác minh thực tế; không biến mất phản hồi thành bằng chứng chưa làm |
| Cả A và B đều xác nhận nhận việc | Hai bên cùng bắt đầu | Giữ hai đề nghị, chỉ làm hiệu lực một quyền cho cùng phạm vi hoặc mở phân xử |
| Hai bên cùng báo đã hoàn tất | Xóa một đầu ra để che trùng hoặc thu cả hai | Giữ cả sự kiện và nguồn gốc; hạn chế phát hành bản chưa xác minh; người có quyền chọn cách xử lý, tài chính xét từng dòng |
| Có kết quả sửa sau bàn giao | B dùng bản cũ nhưng hồ sơ chỉ hiện bản mới | Có liên kết phiên bản, phạm vi ảnh hưởng và thông báo xác nhận tới bên đang xử lý |
| Chỉ định mới nhìn giống chỉ định cũ | Chặn một nhu cầu độc lập hợp lệ | Đưa vào danh sách nghi trùng, xác nhận quan hệ thay thế/lặp hợp lệ trước khi quyết định |
| Cần hỗ trợ từ cả hai bộ phận | Hiểu sai một chủ sở hữu thành cấm cộng tác | Tách cấu phần rõ, mỗi cấu phần có một quyền thực hiện; nêu bên chịu trách nhiệm tổng hợp |
| Mất kênh cập nhật chung | Mỗi bên tin một danh sách khác nhau | Dùng quy trình dự phòng đã phê duyệt, một đầu mối ghi nhận; đối soát và xác nhận lại trước khi cho bước bắt đầu mới |
| Đã có hoạt động không rõ quyền | Hợp thức hóa bằng quyết định lùi thời điểm | Ghi đúng thời điểm, mở xử lý sai lệch, tách công nhận đầu ra và trách nhiệm tài chính; không sửa lịch sử |

## 11. Mô tả yêu cầu BA để kiểm thử được

Không viết yêu cầu mơ hồ: “Hệ thống không được trùng chỉ định”. Cần nêu phạm vi, điều kiện, người có quyền và kết quả quan sát được.

### 11.1. Ví dụ quy tắc nghiệp vụ

- `BR-01`: Khi một phạm vi đã có quyết định giao có hiệu lực, đề nghị nhận từ bộ phận khác không tự làm phát sinh quyền thực hiện.
- `BR-02`: Khi giao lại phần chưa làm, quyết định mới phải tham chiếu chỉ định, phiên bản, lần giao trước, phạm vi còn lại và mốc chấm dứt quyền cũ.
- `BR-03`: Phản hồi của lần giao hết hiệu lực chỉ được bổ sung lịch sử hoặc mở xác minh, không tự đổi đơn vị đang có quyền.
- `BR-04`: Mọi đầu ra đã ghi nhận phải còn truy được đơn vị tạo và phiên bản sau chuyển giao; trạng thái sử dụng do vai trò được phân quyền quyết định.
- `BR-05`: Cùng cấu phần, cùng lần thực hiện không được tăng số lượng tính phí chỉ vì có hai thông báo hoặc hai đề nghị nhận việc.
- `BR-06`: Quyết định hủy, chứng từ điều chỉnh, yêu cầu hoàn và tiền hoàn thành công là các bằng chứng khác nhau, không đóng thay nhau.

### 11.2. Bộ kiểm thử nghiệp vụ tối thiểu

Chỉ dùng dữ liệu giả lập trong môi trường kiểm thử được phép. Các ca dưới đây kiểm tra hành vi và bằng chứng nghiệp vụ, không hướng dẫn khai thác hoặc thử vượt quyền kỹ thuật.

| Ca | Tiền điều kiện và hành động | Kết quả mong đợi |
|---|---|---|
| T01: hai nhận kỹ thuật | A và B đều có bản nhận của `CD-091/v3` | Không tự tạo hai quyền; thấy rõ mức xác nhận của từng bên |
| T02: hai đề nghị nhận | A và B cùng xác nhận có thể nhận cùng phần B | Chỉ một quyết định được làm hiệu lực hoặc cả hai chờ phân xử; có kết luận cho từng bên |
| T03: bản đến muộn | `/8` đã có hiệu lực, sau đó nhận đồng ý `/6` | `/8` không bị đảo; lưu được bản muộn và lý do không cấp quyền |
| T04: chuyển sau làm một phần | A đã làm cấu phần A, giao B phần B | A không bị chuyển thành chưa làm; B không được giao làm lại A; đúng nguồn đầu ra |
| T05: thay đổi phiên bản | Gói bàn giao là `v3`, chỉ định hiện hành thành `v4` ảnh hưởng phần B | Không bắt đầu theo gói cũ; có người xác nhận phạm vi và gói mới |
| T06: không liên hệ được A | B xin nhận lại, chưa xác minh A đã làm chưa | Có đầu mối, thời hạn và chuyển cấp; không tự kết luận chưa làm |
| T07: quyền không phù hợp | Người chỉ được xem xác nhận rằng mình muốn bắt đầu | Không phát sinh quyền; có phản hồi rõ; không sửa quyết định của người có thẩm quyền |
| T08: phí dự kiến hai nơi | Cả A và B có dòng dự kiến 300.000 cho cùng phần B | Sau đối soát chỉ 300.000 hợp lệ cho phần B; giữ lịch sử dòng không được tính |
| T09: hủy sau thu | Áp dụng nhánh 9.5, B chưa bắt đầu | Nghĩa vụ còn 100.000; phải hoàn người bệnh 120.000; phải thu bảo hiểm 60.000 |
| T10: đã trùng thực tế | A/B đều có bằng chứng đã làm cùng phần | Không xóa một sự kiện; mở xử lý sai lệch, xác nhận đầu ra và phí riêng; không tự thu gấp đôi |

### 11.3. Bằng chứng nghiệm thu

Đối với ca chính, người nghiệm thu cần xem được một chuỗi liên tục:

`CD-091/v3 → GV-091/7 → TC-091 → gói bàn giao → GV-091/8 → đầu ra A/B → dòng phí hợp lệ → khoản đã thu/phải thu`.

Chuỗi phải trả lời được ai quyết định, trên phiên bản nào, trước và sau hiệu lực ai được làm, phần nào đã xảy ra và số tiền nào thực sự đã thu. Một ảnh danh sách cuối chỉ còn tên B không chứng minh A đã được thông báo thu hồi quyền, không chứng minh đầu ra A được giữ và cũng không chứng minh đã gỡ khoản thu trùng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Xóa dòng của bên không được chọn để chống trùng | Nhầm xóa hiển thị với thu hồi quyền; mất chứng cứ thông báo và sự kiện đã làm | Đặt bản giao sai thành hết hiệu lực/đã giải quyết, liên kết quyết định và lưu xác nhận bên bị thu hồi |
| Dùng một nhãn “đã nhận” cho mọi bước | Không định nghĩa loại xác nhận; B có thể bắt đầu khi mới nhận thông báo | Tách nhận kỹ thuật, nhận việc, quyền hiệu lực; mỗi loại có người, thời điểm, phiên bản và bằng chứng riêng |
| Bên nhìn thấy trước mặc nhiên được làm | Suy quyền từ thứ tự hiển thị thay vì quyết định; có thể dùng bản cũ `/6` | Đối chiếu phạm vi và lần giao hiện hành; ghi rõ `/6` không cho quyền khi `/7` hoặc `/8` đã thay thế |
| Giao lại là hủy toàn bộ công việc A | Nhầm quyền tương lai với sự kiện quá khứ; mất phần A hoặc làm lại không cần thiết | Chốt ba nhóm đã làm/còn lại/chưa xác minh; giữ `KQ-091-A/1` và chỉ giao phần B theo phiên bản đã duyệt |
| Đóng tranh chấp ngay khi gửi kết luận | Coi gửi thành công là hai bên đã hiểu; danh sách cũ có thể tiếp tục được dùng | Thu xác nhận A/B, kiểm tra quyền và danh sách có hiệu lực, ghi người theo dõi việc còn mở trước khi đóng |
| Đổi đơn vị tác giả đầu ra A thành B | Ép lịch sử khớp đơn vị được giao cuối; sai nguồn gốc và quyền xác nhận | Giữ tác giả, mã và phiên bản của A; ghi sự kiện bàn giao và đầu ra B riêng có liên kết nguồn |
| Ghi giảm phải thu là đã hoàn tiền | Trộn nghĩa vụ, khoản phải thu và dòng tiền; báo chi hoàn cho khoản chưa từng nhận | Nhánh 9.5: giảm phải thu BH 180.000, phải hoàn NB 120.000; chỉ ghi đã hoàn khi chi thành công |
| Áp tỷ lệ 40%/60% của ca mẫu cho mọi dịch vụ | Biến chính sách học tập thành quyền lợi thật; phân bổ hoặc hoàn sai | Gắn chính sách giả lập với đúng ca; nếu điều kiện công nhận phần A đổi thì xác minh và tính lại, không sao chép kết luận |

## Bài thực hành

Năm bài dưới đây là **năm ca độc lập** với nhau và với `CD-091`. Chỉ phân tích dữ liệu mô phỏng và bằng chứng nghiệp vụ, không thao tác vượt quyền hay kiểm tra khai thác kỹ thuật.

1. **Phân loại phản hồi thiếu thông tin.** `CD-131/v2`, phần Q/lần-1 xuất hiện ở A và B, mỗi nơi chỉ gửi dòng “đã nhận”; chưa biết họ đã đọc bản nào, đã làm hay có quyết định giao chưa. Lập bảng ít nhất 8 trường cần bổ sung, nêu trường nào giúp phân biệt ba mức nhận và kết luận hiện tại có được cấp quyền mới hay không. Không điền “chưa làm” cho dữ kiện chưa được xác minh.
2. **Đổi phiên bản trước chuyển giao.** `CD-132/v3`, phần S/lần-1: A đang giữ theo `/2`, quyền bắt đầu đang tạm giữ; B xác nhận gói bàn giao `v3` nhưng `/3` chưa hiệu lực. Sau đó `v4` được phát hành và thay đổi phạm vi S. Viết bảng trước/sau thay đổi cho trách nhiệm A, trách nhiệm điều phối, hiệu lực gói cũ và điều kiện để B được bắt đầu; thêm một tiêu chí Given–When–Then.
3. **Phần đã làm nhưng chưa được công nhận.** `CD-133/v1` có phần M và N. A đã hoàn tất M, tạo `KQ-133-M/1` đang chờ xác nhận; N chưa bắt đầu. Người phê duyệt điều phối muốn giao B phần N nhưng chưa có quyết định phần N có phụ thuộc M được công nhận hay không. Lập bảng ba quyết định độc lập: giao N, công nhận/dùng tiếp M, phát hành đầu ra; chỉ rõ người có quyền, bằng chứng và điều kiện chặn. Giữ nguồn gốc M trong mọi phương án.
4. **Hủy phần chưa làm sau thu tiền.** Ca riêng `CD-134` giá 600.000 đồng, gồm phần U đã hoàn tất và được công nhận giá 200.000, phần V chưa bắt đầu giá 400.000. Chính sách giả lập tính riêng U, không phí hủy, NB chịu 50%, BH chịu 50% trên từng phần; NB đã nộp 300.000, BH chưa trả. Người có quyền hủy V và duyệt hoàn nhưng chưa chi. Lập bảng nghĩa vụ NB/BH, đã thu, phải thu, phải hoàn, đã hoàn và tiền thực giữ ròng tại ba mốc: trước hủy, duyệt hoàn chưa chi, hoàn thành công. Nêu vì sao không có khoản “hoàn BH”.
5. **Tổng hợp ngoại lệ mất phản hồi.** `CD-135/v2`, phần T/lần-1 do A giữ theo `/4`; đã quá hạn phản hồi giả lập 15 phút. B có khả năng nhận, chưa có quyền; không biết A đã bắt đầu hay chưa và kênh chung đang gián đoạn. Viết ba tiêu chí Given–When–Then cho mở/chuyển cấp vụ việc, xác minh và giao lại có điều kiện, đóng tranh chấp. Mỗi tiêu chí phải có người quyết định và chứng cứ; không coi im lặng là đồng ý và không sửa lùi thời điểm.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **CD-131:** Thu thập riêng cho từng bộ phận, không tự điền các chỗ chưa biết.

   | Trường cần bổ sung | Dùng để xác minh |
   |---|---|
   | Chỉ định gốc | Có cùng `CD-131` hay yêu cầu khác |
   | Phần việc và lần thực hiện | Có cùng Q/lần-1 hay phối hợp độc lập |
   | Phiên bản đã đọc | Phản hồi có thực sự nói về `v2` không |
   | Loại xác nhận | Nhận kỹ thuật, nhận việc hay bằng chứng quyền hiệu lực |
   | Thông báo và lần giao tham chiếu | Bản mới, bản gửi lại hay bản hết hiệu lực |
   | Bộ phận và người xác nhận | Ai nhận thông tin, ai nhận trách nhiệm |
   | Thời điểm gửi/nhận/xác nhận | Khi nào sự kiện thực tế xảy ra, có đến muộn không |
   | Quyết định, người duyệt và mốc hiệu lực | Có quyền hợp lệ cho đúng phạm vi không |
   | Thực tế đã làm và chứng cứ | Đã làm, chưa làm hay chưa xác minh |
   | Điều kiện chặn và người đang xử lý | Có tranh chấp, thay đổi hay thiếu căn cứ nào |

   Loại xác nhận và bằng chứng tương ứng phân biệt ba mức. Hiện chưa đủ căn cứ cấp quyền mới; điều phối phải xác minh quyền và sự kiện, vì “đã nhận” không chứng minh chưa làm hoặc đã được phép làm.
2. **CD-132:**

   | Nội dung | Trước phát hành `v4` | Sau `v4` ảnh hưởng S |
   |---|---|---|
   | Trách nhiệm A | Giữ việc theo `/2`, quyền bắt đầu đang tạm giữ | Tiếp tục giữ phần đã làm/đầu ra đến mốc chuyển; xác nhận thực tế mới |
   | Trách nhiệm điều phối | Theo dõi vụ việc, hoàn tất gói `v3` | Ghi chờ xác minh thay đổi, lấy xác nhận phạm vi mới và theo dõi hạn |
   | Gói và phản hồi cũ | B sẵn sàng theo `v3`; `/3` chưa hiệu lực | Không đủ căn cứ cho S đã đổi; giữ lịch sử, không sửa số gói thành `v4` |
   | Điều kiện B bắt đầu | Chưa đủ vì `/3` chưa hiệu lực | Phạm vi mới được xác nhận, A bàn giao thực tế, B nhận gói `v4`, người phê duyệt chốt quyền không chồng và B kiểm tra không còn chặn |

   **Given** gói `v3` đã được B nhận nhưng `/3` chưa hiệu lực, **When** `v4` thay đổi S, **Then** không cấp quyền từ gói cũ, điều phối ghi chờ xác minh với người phụ trách và lưu phê duyệt/gói mới trước khi cho bắt đầu. Sẵn sàng với phạm vi cũ không phải chấp thuận phạm vi mới.
3. **CD-133:**

   | Quyết định | Người có quyền và bằng chứng | Điều kiện chặn |
   |---|---|---|
   | Giao N cho B | Người phê duyệt điều phối; phạm vi còn lại, gói và mốc chuyển | Chưa cho bắt đầu khi chưa rõ N có phụ thuộc M được công nhận hay không |
   | Công nhận/dùng tiếp M | Người có thẩm quyền đầu ra; `KQ-133-M/1` và chứng cứ xử lý | Không tự nâng trạng thái chờ xác nhận chỉ vì đã giao N |
   | Phát hành đầu ra | Người có quyền phát hành theo chính sách; phiên bản, trạng thái được công nhận và quyết định phát hành | B không tự công bố chỉ vì được giao việc; chỉ phát hành khi đủ điều kiện đã duyệt |

   Có thể chuẩn bị hoặc phê duyệt giao N với điều kiện chặn. Sau khi người có quyền xác nhận N độc lập, B có thể bắt đầu theo quyết định hiệu lực; nếu N cần M được công nhận thì phải chờ điều kiện đó. Trong cả hai phương án, giữ tác giả A và trạng thái chờ xác nhận của M đến khi có quyết định riêng, vì chuyển giao không tự làm M hợp lệ.
4. **CD-134:** Đơn vị bảng là đồng; “tiền giữ ròng” là tổng tiền thực nhận trừ tiền thực hoàn, không phải doanh thu được công nhận.

   | Mốc | Nghĩa vụ NB / BH | Đã thu NB / BH | Phải thu NB / BH | Phải hoàn NB / BH | Đã hoàn NB / BH | Tiền giữ ròng |
   |---|---:|---:|---:|---:|---:|---:|
   | Trước hủy | 300.000 / 300.000 | 300.000 / 0 | 0 / 300.000 | 0 / 0 | 0 / 0 | 300.000 |
   | Duyệt hoàn, chưa chi | 100.000 / 100.000 | 300.000 / 0 | 0 / 100.000 | 200.000 / 0 | 0 / 0 | 300.000 |
   | Hoàn thành công | 100.000 / 100.000 | 300.000 / 0 | 0 / 100.000 | 0 / 0 | 200.000 / 0 | 100.000 |

   U còn hợp lệ 200.000 nên mỗi bên chịu 100.000; NB được hoàn `300.000 − 100.000 = 200.000`. BH chưa trả nên chỉ giảm phải thu `300.000 − 100.000 = 200.000`, không có tiền BH để hoàn. “Đã thu” trong bảng là số thu gộp lịch sử, không sửa xuống 100.000 sau hoàn; tại mốc cuối, tiền giữ ròng 100.000 cộng phải thu BH 100.000 bằng nghĩa vụ hợp lệ 200.000.
5. **CD-135:** (a) **Given** A giữ `/4` nhưng đã quá hạn phản hồi và chưa rõ thực tế, **When** B đề nghị nhận, **Then** điều phối mở vụ việc, giữ bước bắt đầu mới, ghi điểm chưa biết và chuyển người giám sát theo hạn; bằng chứng là phiếu vụ việc và chuyển cấp, không phải kết luận A chưa làm. (b) **Given** kênh chung gián đoạn, **When** đầu mối dùng kênh dự phòng đã phê duyệt thu được xác nhận thực tế của A, **Then** người phê duyệt chỉ giao B phần còn lại trên `v2` khi đủ gói, xác nhận và mốc chuyển không chồng quyền; nếu chưa đủ thì tiếp tục giữ/chuyển cấp, không tự khôi phục quyền bắt đầu. (c) **Given** quyết định mới đã có hiệu lực, **When** hai bên được xác nhận đã hiểu và dữ liệu được đối soát sau khôi phục kênh, **Then** điều phối đóng vụ việc kèm xác nhận A/B, lịch sử quyền, đầu ra và phí; giao việc tài chính còn mở cho người theo dõi riêng. Cần lưu thời điểm thực nhận và quyết định thực tế để không hợp thức hóa bằng hồi tố.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai bộ phận cùng nhận kỹ thuật chưa đủ để kết luận đã thực hiện trùng?
2. Một chỉ định có hai phần việc độc lập có được giao cho hai bộ phận không? Quy tắc một quyền áp dụng ở đâu?
3. Tại sao phản hồi cũ đến sau không được tự thay thế quyết định giao hiện hành?
4. Ai giữ trách nhiệm khi quyền bắt đầu đang bị giữ mà bên nhận mới chưa sẵn sàng?
5. Vì sao đổi bên thực hiện không được đổi tác giả kết quả đã có?
6. Tranh chấp đã đóng nhưng bảo hiểm còn phải thu có mâu thuẫn không? Vì sao?
7. Phê duyệt hủy phần việc có đồng nghĩa đã điều chỉnh chứng từ và hoàn tiền thành công không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Nhận kỹ thuật chỉ chứng minh bản thông báo đến kênh nhận, chưa chứng minh nhận trách nhiệm, quyền hiệu lực hoặc hành động thực tế. Phải đối chiếu đúng phạm vi, quyết định và chứng cứ đã làm trước khi kết luận trùng.
2. Có, nếu phạm vi tách rõ và được phê duyệt. Một quyền thực hiện áp dụng cho từng phần việc/lần thực hiện cần chống trùng, không cấm nhiều đơn vị cộng tác trên toàn bộ chỉ định.
3. Phản hồi đó xác nhận một đề nghị hoặc quyết định ở thời điểm cũ, có thể đã hết hiệu lực. Chỉ lưu đúng liên kết và xác minh ảnh hưởng; muốn đổi quyền hiện hành phải có quyết định mới đúng thẩm quyền, không theo thứ tự nhận thông báo.
4. Điều phối giữ trách nhiệm xử lý và chuyển cấp vụ việc; bên cũ vẫn giữ trách nhiệm phần đã làm/đầu ra đến mốc chuyển theo quyết định. Cả hai trách nhiệm này không tự cho bên cũ hoặc mới bắt đầu phần đang bị giữ.
5. Tác giả phản ánh ai tạo phiên bản đầu ra, còn bên thực hiện hiện tại phản ánh quyền cho phần việc tiếp theo. Đổi tác giả sẽ làm sai nguồn gốc; phải ghi sự kiện bàn giao và liên kết đầu ra mới riêng.
6. Không, nếu điều kiện đóng tranh chấp đã đủ và khoản phải thu có người theo dõi. Trạng thái tranh chấp giao việc và trạng thái tiền là hai chiều khác nhau; không được báo đã thu đủ khi còn công nợ.
7. Không. Quyết định hủy, chứng từ điều chỉnh, phê duyệt hoàn và chi hoàn thành công có bằng chứng riêng. Chưa chi thì vẫn phải hoàn; tiền giữ ròng chưa giảm chỉ vì đã duyệt.

</details>

## Checklist nghiệm thu

- [ ] Mỗi bản nhận có loại xác nhận, người/bộ phận, thời điểm, chỉ định và phiên bản; không dùng một nhãn “đã nhận” thay tất cả.
- [ ] Phạm vi chống trùng có chỉ định gốc, phần việc, lần thực hiện; phiên bản mới không tự tạo lần làm mới.
- [ ] Cùng một phạm vi không có hai quyền bắt đầu cùng hiệu lực; các trường hợp chờ có đầu mối và điều kiện chặn rõ.
- [ ] Vụ việc ghi người phụ trách, điều chưa biết, hạn xử lý và đường chuyển cấp; không suy ra “chưa làm” từ im lặng.
- [ ] Gói bàn giao nêu phần đã làm, còn lại, chưa xác minh; quyền cũ chấm dứt và quyền mới hiệu lực theo mốc được duyệt.
- [ ] Phản hồi đến muộn và thay đổi phiên bản được kiểm tra với quyết định hiện hành, có bằng chứng không khôi phục quyền cũ.
- [ ] Đầu ra A/B giữ tác giả, mã, phiên bản và quan hệ nguồn; quyền xem, công nhận, dùng tiếp và phát hành được phân biệt.
- [ ] Ca chính đối soát đúng 400.000 = NB 160.000 + BH 240.000; không tính phần B hai lần hoặc thu phí chuyển bộ phận ngoài chính sách.
- [ ] Nhánh hủy độc lập giữ nghĩa vụ 100.000, phải hoàn NB 120.000 và phải thu BH 60.000; không cộng vào ca chính hoặc báo đã hoàn trước chi.
- [ ] Bằng chứng đóng tranh chấp gồm xác nhận A/B và đối soát danh sách, quyền, đầu ra, phí; khoản còn mở có người tiếp tục theo dõi.
- [ ] Tất cả tình huống và số tiền đều giả lập; không có dữ liệu thật, hướng dẫn lâm sàng, quyền lợi BH thực tế hoặc cách khai thác kỹ thuật.
- [ ] Tiêu chí chấp nhận được kiểm chứng bằng dữ liệu mô phỏng, các câu hỏi có đáp án ẩn và nguồn chính thức được phân biệt với quy tắc tự thiết kế.

## 12. Tóm tắt

Hai bộ phận cùng nhận một chỉ định không có nghĩa là hai bộ phận cùng được làm. Cần tách **nhận kỹ thuật, nhận việc và quyền thực hiện**, xác định một quyền có hiệu lực cho từng phạm vi chống trùng và luôn có đầu mối chịu trách nhiệm khi tranh chấp.

Giao lại chỉ thành công khi bên mới nhận đúng phiên bản, quyền cũ chấm dứt rõ ràng, phần đã làm và nguồn gốc kết quả được giữ, còn sổ phí và khoản thu được đối soát theo thực tế. Không dùng sửa trạng thái để thay cho xác minh, không dùng xóa bản ghi để che phần đã làm, không dùng số lượng thông báo để tính tiền.

## Tài liệu tham khảo

Các trang dưới đây đã được mở để kiểm chứng nội dung khi biên soạn. Bài chủ động tham chiếu **HL7 FHIR R4 v4.0.1**; chúng là cơ sở đối chiếu khái niệm, không quy định tỷ lệ bảo hiểm, chính sách hoàn tiền hay mô hình ba mức nhận của ca giả lập. Các mã nghiệp vụ trong bài không phải cấu trúc FHIR để triển khai trực tiếp.

1. [HL7 FHIR R4 — ServiceRequest, Scope and Boundaries](https://hl7.org/fhir/R4/servicerequest.html): Tra cứu ranh giới bản ghi yêu cầu dịch vụ và việc theo dõi hoạt động bằng Task, tránh đồng nhất chỉ định với lần giao việc.
2. [HL7 FHIR R4 — Task, Scope and Boundaries](https://hl7.org/fhir/R4/task.html): Tra cứu theo dõi tiến độ hoạt động, trạng thái hoàn tất và đầu vào/đầu ra; đối chiếu mô hình điều phối, không coi nhãn trạng thái nội bộ trong bài là bảng mã FHIR bắt buộc.
3. [HL7 FHIR R4 — Provenance, Scope and Usage](https://hl7.org/fhir/R4/provenance.html): Tra cứu hoạt động tạo/sửa/ký, tác nhân và tham chiếu phiên bản để giữ nguồn gốc đầu ra sau bàn giao.
4. [HL7 FHIR R4 — ChargeItem, Boundaries and Relationships](https://hl7.org/fhir/R4/chargeitem.html): Tra cứu dữ liệu hành chính phục vụ tính phí/phân bổ và sự khác biệt với giao dịch tài chính, giúp tách căn cứ phí khỏi khoản đã thu hoặc hoàn.
