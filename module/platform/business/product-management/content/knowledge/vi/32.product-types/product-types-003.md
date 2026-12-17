# Quản trị SaaS theo thuê bao, mở rộng tài khoản và giá trị vòng đời

> **Trọng tâm bài học:** Quản trị SaaS là duy trì giá trị qua nhiều kỳ, đồng thời phân biệt rõ giữ chân tài khoản, mở rộng doanh thu và hiệu quả kinh tế. **Nguyên tắc cốt lõi:** Chỉ đưa ra quyết định sau khi cố định tập khách, đơn vị và thời điểm đo; NRR tăng hay LTV ước tính cao không thay thế bằng chứng khách nhận được giá trị bền vững.

## Mục tiêu học tập

- Phân biệt người dùng, tài khoản, thuê bao và seat để chọn đúng đơn vị nghiên cứu, tính phí và thử nghiệm.
- Thiết kế bản đồ vòng đời cùng quy tắc nâng gói, gia hạn, thanh toán lỗi và hủy theo thời điểm hiệu lực.
- Tính giữ chân tài khoản, GRR, NRR và cầu nối MRR trên dữ liệu cùng tập khách đầu kỳ.
- Tính LTV theo lợi nhuận gộp, LTV/CAC và hoàn vốn CAC đơn giản, đồng thời nêu đúng giả định và giới hạn.
- Lập bản quyết định sản phẩm gồm giả thuyết giá trị, kết quả chính, rào chắn và điều kiện triển khai hoặc dừng.

Một nhóm đã trả tiền tháng đầu nhưng không quay lại dùng sản phẩm chưa phải là một mô hình thuê bao bền vững. Đối với SaaS, doanh thu của các kỳ tiếp theo phụ thuộc vào việc khách hàng tiếp tục nhận được giá trị, chấp nhận cách tính phí và tin rằng sản phẩm còn phù hợp với công việc của họ.

Bài học này đặt quản trị SaaS trong công việc của người quản lý sản phẩm: xác định vấn đề, kiểm chứng giả thuyết về giá trị, chọn cách đóng gói, ưu tiên tính năng, lập lộ trình và điều chỉnh bằng số liệu. Trọng tâm là mối liên hệ giữa ba câu hỏi:

- Vì sao khách hàng muốn tiếp tục trả tiền?
- Khi nào một tài khoản có lý do chính đáng để mua thêm?
- Doanh thu và chi phí trong suốt quan hệ khách hàng có làm cho tăng trưởng trở nên bền vững không?

Sau bài học, người học có thể xây dựng bản đồ vòng đời thuê bao, phân biệt giữ chân với mở rộng, tính các chỉ số SaaS trên cùng một tập khách hàng và sử dụng giá trị vòng đời mà không biến một ước tính mong manh thành cam kết chắc chắn.

## 1. SaaS bán quyền tiếp cận và giá trị được duy trì

SaaS, viết tắt của Software as a Service, là cách cung cấp phần mềm dưới dạng dịch vụ. Thuê bao là một mô hình thương mại phổ biến của SaaS, nhưng SaaS cũng có thể tính phí theo mức sử dụng hoặc kết hợp nhiều cách thu phí. Bài này tập trung vào SaaS có doanh thu định kỳ.

Khách hàng thường không mua quyền sở hữu một phiên bản phần mềm vĩnh viễn. Họ trả tiền để tiếp tục tiếp cận một dịch vụ, với các điều kiện về tính năng, số người dùng, mức sử dụng, hỗ trợ hoặc bảo đảm dịch vụ. Vì vậy, quyết định sản phẩm phải tính đến cả trải nghiệm sau lần thanh toán đầu tiên.

| Khía cạnh | Câu hỏi quản trị sản phẩm |
|---|---|
| Giá trị ban đầu | Khách hàng có hoàn thành được công việc đầu tiên đã kỳ vọng không? |
| Giá trị lặp lại | Công việc đó có tái diễn đủ thường xuyên để khách hàng tiếp tục trả tiền không? |
| Độ tin cậy | Dữ liệu, hiệu năng và khả năng vận hành có đáp ứng vai trò của sản phẩm không? |
| Khả năng mở rộng | Khi tổ chức lớn hơn, sản phẩm có hỗ trợ thêm người, thêm nhóm và thêm khối lượng công việc không? |
| Khả năng rời đi | Khách hàng có hiểu cách hủy, lấy dữ liệu và kết thúc dịch vụ không? |

Ví dụ xuyên suốt là **LịchNhóm**, một SaaS giả định giúp doanh nghiệp dịch vụ phân ca và xác nhận ca làm việc. Giá trị khách hàng mua là giảm thời gian lập lịch, giảm bỏ sót ca và biết ai đã xác nhận. Việc mở ứng dụng nhiều lần chỉ có ý nghĩa nếu hỗ trợ các kết quả này.

Tất cả số liệu trong bài là dữ liệu học tập giả định, không phải mức chuẩn của ngành hay dự báo cho một doanh nghiệp thật.

## 2. Chọn đúng đơn vị: người dùng, tài khoản và thuê bao

Trong SaaS dành cho tổ chức, người thao tác và người ra quyết định mua thường khác nhau. Không xác định đúng đơn vị sẽ làm sai cả nghiên cứu người dùng, đo lường và thiết kế thử nghiệm.

### 2.1. Các đơn vị cần phân biệt

- **Người dùng:** một cá nhân có danh tính đăng nhập hoặc sử dụng sản phẩm.
- **Tài khoản khách hàng:** đơn vị doanh nghiệp hoặc nhóm mà sản phẩm quản trị quan hệ thương mại. Một tài khoản có thể có nhiều người dùng.
- **Không gian làm việc:** nơi tổ chức dữ liệu và cộng tác. Một tài khoản có thể sở hữu nhiều không gian.
- **Thuê bao:** thỏa thuận cung cấp một gói dịch vụ trong một khoảng thời gian. Một tài khoản có thể có nhiều thuê bao hoặc nhiều sản phẩm.
- **Chỗ sử dụng, hay seat:** đơn vị tính phí theo người dùng được cấp quyền hoặc người dùng hoạt động, tùy định nghĩa đã công bố.

Nếu tài khoản A có hai không gian làm việc và 30 người dùng, việc một người dùng ngừng hoạt động không đồng nghĩa với mất một khách hàng. Ngược lại, một tài khoản vẫn đăng nhập có thể đã quyết định không gia hạn.

Với LịchNhóm, nhóm sản phẩm chọn tài khoản doanh nghiệp làm đơn vị chính để đo giữ chân và doanh thu. Người dùng và địa điểm là các đơn vị phân tích bổ sung. Nếu sau này bán riêng nhiều sản phẩm, cần giữ cách tổng hợp nhất quán để không đếm cùng một doanh nghiệp thành nhiều khách hàng khi tính giữ chân cấp tài khoản.

### 2.2. Bản đồ các vai trò trong một tài khoản

| Vai trò | Điều họ quan tâm | Hàm ý với sản phẩm |
|---|---|---|
| Người dùng cuối | Xem ca rõ ràng, xác nhận nhanh | Trải nghiệm công việc hằng ngày phải tốt |
| Người phụ trách nội bộ | Triển khai thành công, đồng nghiệp chịu dùng | Có hướng dẫn, mời thành viên, xử lý trở ngại |
| Quản trị viên | Quyền truy cập, cấu hình, kiểm soát dữ liệu | Không để mở rộng làm mất kiểm soát |
| Người quyết định ngân sách | Chi phí tương xứng với kết quả | Cần bằng chứng giá trị ở cấp tổ chức |
| Bộ phận mua hàng hoặc bảo mật | Điều khoản, đánh giá nhà cung cấp, rủi ro | Kế hoạch gia hạn cần tính thời gian xử lý thực tế |

Một tính năng có thể làm người dùng cuối hài lòng nhưng không giải quyết được lý do người mua từ chối gia hạn. Nghiên cứu tốt cần tiếp cận đúng vai trò thay vì chỉ hỏi người đăng nhập thường xuyên nhất.

## 3. Thiết kế thuê bao: đóng gói, đơn vị giá trị và quyền lợi

Đóng gói là quyết định về giá trị nào được cung cấp cho nhóm khách hàng nào. Nó không chỉ là đặt tên ba cột trên trang giá.

### 3.1. Chọn đơn vị tính phí gần với giá trị

| Cách tính phí | Khi có thể phù hợp | Rủi ro cần kiểm chứng |
|---|---|---|
| Theo tài khoản, phí cố định | Nhu cầu trong một phân khúc tương đối đồng đều | Khách lớn dùng nhiều nhưng trả như khách nhỏ |
| Theo seat | Giá trị tăng khi thêm người tham gia | Khách hạn chế mời đồng nghiệp để giảm tiền |
| Theo mức sử dụng | Giá trị gắn với giao dịch, khối lượng hoặc kết quả xử lý | Khó dự toán hóa đơn; chi phí tăng làm khách ngại dùng |
| Theo bậc tính năng | Các nhóm có nhu cầu rõ ràng về độ phức tạp | Gói khó hiểu hoặc chặn mất giá trị cốt lõi |
| Kết hợp phí nền và mức sử dụng | Có giá trị nền cùng chi phí hoặc giá trị biến thiên | Giải thích và đối soát phức tạp hơn |

Một đơn vị tính phí tốt cần xem xét ít nhất bốn điều: có liên hệ với giá trị khách nhận, đo được đáng tin cậy, dự đoán được với người mua và không tạo động lực sử dụng ngược với mục tiêu sản phẩm.

LịchNhóm có thể cân nhắc tính theo số nhân viên được xếp ca. Tuy nhiên, nếu một doanh nghiệp cần cho cả nhân viên thời vụ vào hệ thống để tránh bỏ sót, tính phí ngay cho mọi lời mời có thể khiến họ giữ danh sách ngoài bảng tính. Nhóm cần kiểm chứng điều gì nên được tính là một seat, thời điểm nào bắt đầu tính tiền và khách có tự kiểm tra được con số đó không.

### 3.2. Phân biệt mức giá, gói và quyền sử dụng

Ba lớp này liên quan nhưng không nên đồng nhất:

1. **Gói sản phẩm:** tập tính năng và giới hạn phù hợp với một nhu cầu.
2. **Giá và điều khoản:** số tiền, chu kỳ, chiết khấu, cam kết tối thiểu, điều kiện gia hạn.
3. **Quyền sử dụng:** những gì hệ thống thực tế cho phép tài khoản truy cập.

Một khách hàng được giảm giá năm đầu vẫn có thể dùng cùng gói với khách trả giá niêm yết. Một hợp đồng đã ký nhưng chưa đến ngày bắt đầu không nên tự động tạo doanh thu tháng hiện tại trong báo cáo quản trị. Một khoản thanh toán lỗi tạm thời cũng không nhất thiết phải lập tức xóa toàn bộ quyền truy cập.

Cần thiết kế rõ các trạng thái như dùng thử, đang trả phí, thanh toán quá hạn, đang trong thời gian ân hạn, đã đặt lịch hủy và đã kết thúc. Người dùng phải nhìn thấy trạng thái có ý nghĩa với họ, không phải đoán từ thông báo kỹ thuật.

### 3.3. Thuê bao tháng, năm và mức cam kết

Thuê bao năm có thể giúp khách lập ngân sách và giúp nhà cung cấp có dòng tiền sớm, nhưng không chứng minh rằng sản phẩm đã giữ chân tốt. Khách đã trả trước vẫn có thể ngừng dùng nhiều tháng trước khi hết hạn.

Cần theo dõi đồng thời:

- Lịch sử sử dụng và kết quả công việc trong thời hạn hợp đồng.
- Ngày có thể hủy, ngày cần quyết định gia hạn và ngày hết quyền truy cập.
- Nguyên nhân gia hạn hoặc không gia hạn của các hợp đồng thực sự đã đến hạn.
- Chi phí của ưu đãi trả trước và các cam kết dịch vụ đi kèm.

Đổi khách từ tháng sang năm có thể làm số lần hủy quan sát được trong ngắn hạn giảm. Kết luận đúng cần chờ các nhóm hợp đồng đến kỳ gia hạn tương ứng và không trộn hai chu kỳ thành một tỷ lệ hủy tháng đơn giản.

## 4. Quản trị vòng đời từ giá trị đầu tiên đến gia hạn

Vòng đời thuê bao không kết thúc ở kích hoạt. Mỗi giai đoạn có một câu hỏi về giá trị và một trở ngại khác nhau.

```mermaid
flowchart TD
    A["Đánh giá nhu cầu và chi phí"] --> B["Thiết lập dữ liệu và quyền"]
    B --> C["Đạt giá trị đầu tiên"]
    C --> D["Lặp lại công việc cốt lõi"]
    D --> E{"Có nhu cầu mở rộng thật?"}
    E -->|Có| F["Xem giá và xác nhận mua thêm"]
    E -->|Chưa| G["Đánh giá gia hạn theo giá trị"]
    F --> G
    G -->|Tiếp tục và thanh toán thành công| D
    G -->|Thanh toán lỗi| H["Thông báo và xử lý theo chính sách ân hạn"]
    H -->|Khắc phục trong hạn| D
    G -->|Không gia hạn| I["Đặt lịch kết thúc và hỗ trợ xuất dữ liệu"]
    H -->|Hết hạn xử lý theo chính sách| I
    I --> J["Kết thúc có hiệu lực và ghi nhận mất khách"]
```

Sơ đồ biểu diễn quan hệ sản phẩm, không phải danh sách trạng thái bắt buộc của một cổng thanh toán. Nhánh không gia hạn có khoảng chờ đến ngày hiệu lực; nhánh mở rộng quay lại việc tạo giá trị, không bỏ qua kiểm tra gia hạn và khả năng chi trả.

| Giai đoạn | Việc khách cần hoàn thành | Dấu hiệu nên quan sát |
|---|---|---|
| Đánh giá | Hiểu sản phẩm có giải quyết vấn đề không | Trường hợp sử dụng rõ; người mua hiểu chi phí |
| Thiết lập | Đưa dữ liệu và người liên quan vào | Không mắc kẹt ở nhập dữ liệu, phân quyền, tích hợp |
| Giá trị đầu tiên | Hoàn thành một công việc thật | Kết quả được tạo ra và được người liên quan dùng |
| Sử dụng lặp lại | Đưa sản phẩm vào nhịp làm việc | Công việc cốt lõi lặp lại đúng tần suất tự nhiên |
| Mở rộng | Giải quyết nhu cầu lớn hơn | Có thêm nhóm, người hoặc khối lượng với kết quả tốt |
| Gia hạn | Quyết định tiếp tục chi trả | Người mua có bằng chứng giá trị và không còn trở ngại lớn |
| Thu hẹp hoặc rời đi | Giảm nhu cầu hay chuyển giải pháp | Lý do rõ; quá trình kết thúc minh bạch |

### 4.1. Kích hoạt phải gắn với công việc thật

Đối với LịchNhóm, “đã tạo tài khoản” hoặc “đã xem hướng dẫn” chưa đủ là kích hoạt. Một giả thuyết kích hoạt có thể là:

> Trong 14 ngày đầu, tài khoản công bố được lịch cho ít nhất một tuần làm việc thật và có nhân viên xác nhận ca.

Mốc 14 ngày là lựa chọn giả định để kiểm chứng, không phải quy luật chung. Cần kiểm tra dữ liệu và phỏng vấn xem hành vi này có gắn với việc duy trì công việc sau đó không. Tương quan giữa hoàn tất kích hoạt và giữ chân chưa đủ chứng minh rằng ép mọi khách hoàn tất đúng chuỗi bước sẽ làm giữ chân tăng.

**Thời gian đến giá trị đầu tiên** đo độ trễ đến một kết quả có ý nghĩa. Phải công bố điểm bắt đầu: đăng ký, bắt đầu dùng thử hay khi dữ liệu sẵn sàng. Đổi điểm bắt đầu có thể làm chỉ số đẹp hơn mà không làm khách nhận giá trị sớm hơn.

### 4.2. Sử dụng lặp lại theo nhịp công việc

Một SaaS lập báo cáo quý không cần có tần suất sử dụng giống ứng dụng chat. Tần suất đo nên xuất phát từ công việc khách cần làm.

Với LịchNhóm, việc hoàn tất lịch của tuần tiếp theo và tỷ lệ ca được xác nhận có thể có ý nghĩa hơn số phiên đăng nhập hằng ngày. Nếu người quản lý bớt phải mở ứng dụng nhờ quy trình tự động nhưng lịch vẫn được xác nhận đúng hạn, giảm số phiên không nhất thiết là tín hiệu xấu.

### 4.3. Gia hạn là kết quả tích lũy

Chuẩn bị gia hạn bao gồm giúp khách thấy kết quả đã đạt, xử lý vướng mắc, xác nhận nhu cầu kỳ tới và hỗ trợ các bước mua hàng cần thiết. Không nên chờ sát ngày hết hạn mới phát hiện người phụ trách nội bộ đã nghỉ việc hoặc doanh nghiệp chưa triển khai thành công.

Một bản tổng kết giá trị có thể gồm số lịch hoàn tất, mức giảm chỉnh sửa thủ công do khách xác nhận và tình trạng triển khai ở từng địa điểm. Không nên tự quy toàn bộ thay đổi kinh doanh của khách cho sản phẩm khi chưa có bằng chứng.

## 5. Mở rộng tài khoản dựa trên nhu cầu, không dựa trên gây khó

Mở rộng tài khoản là tăng giá trị thương mại của quan hệ với khách hàng hiện hữu. Nó có thể xảy ra mà không tăng số lượng khách hàng.

### 5.1. Các nguồn mở rộng khác nhau

- **Thêm seat:** nhiều người trong cùng tổ chức sử dụng hơn.
- **Tăng khối lượng:** nhiều ca làm việc, giao dịch hoặc dữ liệu được xử lý hơn.
- **Nâng gói:** khách cần khả năng quản trị, phân tích hoặc phối hợp phức tạp hơn.
- **Mua thêm sản phẩm:** khách giải quyết một công việc liên quan bằng mô-đun khác.
- **Triển khai thêm bộ phận hoặc địa điểm:** mở rộng phạm vi sử dụng trong cùng tổ chức.
- **Tăng giá:** doanh thu từ cùng phạm vi sử dụng tăng do giá thay đổi.

Nên tách tăng giá khỏi mở rộng do sử dụng khi phân tích nội bộ. Cả hai có thể làm doanh thu tăng nhưng phản ánh động lực khách hàng khác nhau. Ngoài ra, tăng mức sử dụng chưa chắc tạo doanh thu nếu tài khoản vẫn nằm trong hạn mức đã mua.

### 5.2. Tín hiệu cơ hội và tín hiệu gây áp lực

Một tín hiệu hữu ích kết hợp nhu cầu, giá trị đã chứng minh và khả năng mua. Chạm giới hạn một lần chưa đủ chứng minh khách cần nâng gói.

| Quan sát | Câu hỏi cần xác minh | Hành động phù hợp có thể thử |
|---|---|---|
| Nhiều nhóm mới xin quyền truy cập | Đây là triển khai thật hay chỉ xem thử? | Hỗ trợ thêm nhóm, giải thích chi phí rõ ràng |
| Quản trị viên lặp lại thao tác phân quyền thủ công | Có rủi ro và khối lượng đủ lớn không? | Giới thiệu tính năng quản trị phù hợp |
| Liên tục vượt mức sử dụng | Nhu cầu bền vững hay tăng đột biến? | Cảnh báo sớm, công cụ dự toán và lựa chọn mức cam kết |
| Người dùng tìm một báo cáo nâng cao | Báo cáo hỗ trợ quyết định nào? | Cho xem giá trị trên dữ liệu phù hợp trước khi mua |
| Nhiều seat đã mua nhưng ít được dùng | Khách đang thiếu hướng dẫn hay đã mua dư? | Cải thiện triển khai hoặc đề xuất gói vừa nhu cầu |

Gợi ý mua thêm khi khách đang thất bại với giá trị cốt lõi có thể làm họ mất tin tưởng. Đôi khi quyết định tốt là giúp giảm seat thừa hoặc thu hẹp gói để giữ một quan hệ có giá trị, thay vì đẩy hóa đơn tăng trong một kỳ rồi mất toàn bộ tài khoản.

### 5.3. Phân chia vai trò tự phục vụ và có hỗ trợ

Với nâng cấp đơn giản, người có quyền mua nên xem được giá, thời điểm hiệu lực, khoản điều chỉnh và quyền lợi mới ngay trong sản phẩm. Với triển khai nhiều bộ phận, thay đổi hợp đồng hoặc yêu cầu bảo mật, cần phối hợp bán hàng và chăm sóc khách hàng.

Người quản lý sản phẩm cần thống nhất:

- Tín hiệu nào đủ điều kiện để gợi ý tự phục vụ hoặc chuyển cho người hỗ trợ.
- Ai trong tài khoản có quyền xác nhận khoản phí mới.
- Cách ghi nhận mở rộng để không đếm hai lần giữa kênh tự phục vụ và nhân viên bán hàng.
- Mốc nào kiểm tra việc mở rộng đã mang lại giá trị và có duy trì sau ưu đãi hay không.

## 6. Đọc doanh thu định kỳ đúng cách

### 6.1. MRR và ARR là thước đo nhịp doanh thu

**MRR**, hay doanh thu định kỳ hằng tháng, thường được dùng để chuẩn hóa giá trị thuê bao về một tháng theo chính sách quản trị đã công bố. **ARR** thường được tính bằng MRR nhân 12 khi các thành phần được chuẩn hóa nhất quán.

Ví dụ, một thuê bao năm có tổng phí định kỳ sau chiết khấu là 12 triệu đồng tương ứng 1 triệu đồng MRR. Nếu thu toàn bộ 12 triệu đồng ngay đầu kỳ, MRR vẫn không phải 12 triệu đồng.

Cần phân biệt:

| Khái niệm | Ý nghĩa quản trị |
|---|---|
| Giá trị hợp đồng ký mới | Cam kết thương mại được ký theo điều khoản cụ thể |
| Tiền đã thu | Dòng tiền thực nhận |
| Doanh thu ghi nhận | Số liệu kế toán theo chính sách ghi nhận áp dụng |
| MRR hoặc ARR | Thước đo doanh thu định kỳ đã chuẩn hóa |

MRR không thay thế báo cáo kế toán. ARR theo nhịp hiện tại cũng không bảo đảm sẽ thu đủ số tiền đó trong 12 tháng tiếp theo.

Khi lập định nghĩa, cần nói rõ cách xử lý dùng thử, giảm giá, hoàn tiền, thuế, phí triển khai một lần, khoản nợ quá hạn, ngoại tệ và doanh thu theo mức sử dụng. Với khoản sử dụng biến động, không nên âm thầm lấy tháng cao nhất nhân 12 rồi trình bày như doanh thu định kỳ đã cam kết. Có thể báo cáo riêng phần cam kết và phần sử dụng thực tế theo chính sách nhất quán.

### 6.2. Cầu nối MRR

Trong một kỳ báo cáo:

```text
MRR cuối kỳ
= MRR đầu kỳ
+ MRR khách mới
+ MRR mở rộng
+ MRR tái kích hoạt
- MRR thu hẹp
- MRR mất do khách rời đi
```

Mỗi thành phần phải có định nghĩa không chồng lấn. Tài khoản giảm gói nhưng vẫn trả tiền là thu hẹp, không phải mất khách. Tài khoản đã kết thúc hoàn toàn rồi quay lại có thể được phân loại tái kích hoạt theo quy ước, không đồng thời là khách mới. Nếu có ảnh hưởng quy đổi ngoại tệ, cần tách riêng để không hiểu nhầm biến động tỷ giá là mở rộng sử dụng.

## 7. Giữ chân khách hàng và giữ chân doanh thu

Các chỉ số dưới đây dùng **cùng tập tài khoản trả phí ở đầu kỳ**. Khách mới phát sinh trong kỳ không thuộc mẫu số giữ chân. Cần cố định đơn vị, chu kỳ và thời điểm hiệu lực của các thay đổi trước khi tính.

### 7.1. Giữ chân số tài khoản

```text
Tỷ lệ giữ chân tài khoản
= Số tài khoản đầu kỳ vẫn còn trả phí cuối kỳ / Số tài khoản trả phí đầu kỳ

Tỷ lệ mất tài khoản
= Số tài khoản đầu kỳ đã rời đi vào cuối kỳ / Số tài khoản trả phí đầu kỳ
```

Hai tỷ lệ là phần bù của nhau khi dùng cùng tập và cách phân loại nhị phân ở cuối kỳ. Nếu cần nghiên cứu những lần rời đi rồi quay lại trong kỳ, nên báo cáo thêm luồng sự kiện, không thay mẫu số mà không giải thích.

### 7.2. GRR: giữ lại bao nhiêu doanh thu trước khi tính mở rộng?

**GRR**, hay tỷ lệ giữ chân doanh thu gộp, loại phần tăng thêm từ mở rộng:

```text
GRR = (MRR đầu kỳ - MRR mất - MRR thu hẹp) / MRR đầu kỳ
```

Các khoản mất và thu hẹp ở đây chỉ thuộc tập đầu kỳ. Với định nghĩa này, GRR không vượt 100%. Chỉ số giúp phát hiện phần doanh thu nền đang bị bào mòn dù vài tài khoản lớn mua thêm rất mạnh.

### 7.3. NRR: tập khách hiện hữu còn tạo ra bao nhiêu doanh thu?

**NRR**, hay tỷ lệ giữ chân doanh thu thuần, tính thêm mở rộng của tập đầu kỳ:

```text
NRR = (MRR đầu kỳ - MRR mất - MRR thu hẹp + MRR mở rộng) / MRR đầu kỳ
```

NRR có thể vượt 100%. Tuy nhiên, NRR cao không chứng minh mọi phân khúc đều khỏe, số tài khoản được giữ lại tốt hay doanh nghiệp đã có lợi nhuận.

Trong ví dụ dưới đây không có tái kích hoạt. Với dữ liệu thật, cần công bố rõ cách xử lý tái kích hoạt và bảo đảm NRR chỉ đo tập đầu kỳ, không đưa một tài khoản đã vắng mặt ở đầu kỳ vào tử số. Chính sách phân loại cần nhất quán giữa các kỳ.

### 7.4. Ví dụ tính thống nhất

Giả sử LịchNhóm bắt đầu tháng với 100 tài khoản trả phí, tổng MRR 100 triệu đồng. Trong tháng:

| Khoản mục | Giá trị |
|---|---:|
| MRR đầu kỳ | 100 triệu đồng/tháng |
| 10 tài khoản đầu kỳ rời đi | Mất 10 triệu đồng/tháng |
| Các tài khoản đầu kỳ còn lại giảm gói | Thu hẹp 5 triệu đồng/tháng |
| Các tài khoản đầu kỳ mua thêm | Mở rộng 20 triệu đồng/tháng |
| 25 tài khoản mới | Thêm 25 triệu đồng/tháng |
| Tái kích hoạt | 0 |

Kết quả:

```text
Giữ chân tài khoản = (100 - 10) / 100 = 90%
GRR = (100 - 10 - 5) / 100 = 85%
NRR = (100 - 10 - 5 + 20) / 100 = 105%
MRR cuối kỳ = 100 + 25 + 20 - 5 - 10 = 130 triệu đồng/tháng
Số tài khoản cuối kỳ = 100 - 10 + 25 = 115
```

Tập khách đầu kỳ tăng ròng 5% về MRR, nhưng mất 10% số tài khoản và mất hoặc thu hẹp 15% doanh thu nền trước mở rộng. Tổng MRR tăng 30% nhờ cả khách mới và mở rộng. Chỉ nói “doanh thu tăng 30% nên giữ chân tốt” sẽ bỏ qua hai vấn đề này.

### 7.5. Phân tích theo nhóm cùng thời điểm và phân khúc

Nhóm cùng thời điểm, hay cohort, có thể gồm các tài khoản bắt đầu trả phí trong cùng tháng. Theo dõi ở cùng tuổi thuê bao giúp tránh so một nhóm mới dùng hai tuần với nhóm đã dùng một năm.

Nên phân tích theo nhu cầu sử dụng, quy mô tài khoản, gói, chu kỳ hợp đồng và kênh thu hút khi có đủ dữ liệu. Không chia quá nhỏ đến mức một khách hàng làm cả đường biểu diễn biến động mạnh mà vẫn coi đó là xu hướng đáng tin.

Với gia hạn năm, mẫu số tỷ lệ gia hạn là các hợp đồng hoặc giá trị thực sự đến hạn trong kỳ theo định nghĩa đã chọn, không phải toàn bộ khách đang trả phí. Nhóm chưa đến tuổi gia hạn chưa cung cấp kết quả gia hạn. Cũng không thể lấy tỷ lệ hủy một tháng nhân 12 để có tỷ lệ hủy năm: dưới giả định xác suất hủy tháng không đổi và các tháng độc lập theo mô hình, tỷ lệ mất trong 12 tháng là `1 - (1 - c)^12`, với `c` là tỷ lệ hủy tháng.

## 8. Giá trị vòng đời: gắn giữ chân với hiệu quả kinh tế

Giá trị vòng đời khách hàng thường được gọi là LTV hoặc CLV. Các tổ chức có thể dùng thuật ngữ này cho doanh thu, lợi nhuận gộp hoặc dòng tiền đóng góp. Trước khi tính, phải ghi rõ đang đo đại lượng nào và đã trừ những chi phí nào.

Trong bài này:

- **LTV theo lợi nhuận gộp** là tổng lợi nhuận gộp kỳ vọng từ một tài khoản trong thời gian quan hệ, trước chi phí thu hút khách hàng.
- **CAC** là chi phí thu hút một tài khoản khách hàng mới theo phạm vi chi phí đã công bố.
- Nếu dùng khái niệm giá trị ròng sau thu hút trong một mô hình đơn giản, có thể lấy LTV theo lợi nhuận gộp trừ CAC. Không trừ CAC hai lần.

### 8.1. Mô hình theo dòng giá trị từng kỳ

Một cách biểu diễn tổng quát ở cấp tài khoản là:

```text
LTV = Tổng từ t = 1 đến T của:
      [S(t) × G(t)] / (1 + d)^t
```

Trong đó:

- `S(t)` là xác suất tài khoản còn tạo doanh thu ở kỳ `t`.
- `G(t)` là lợi nhuận gộp kỳ vọng ở kỳ `t`, với điều kiện tài khoản còn hoạt động thương mại.
- `d` là tỷ lệ chiết khấu mỗi kỳ, cùng đơn vị thời gian với `t`.
- `T` là thời hạn dự báo; nếu còn giá trị sau đó, phải nêu cách ước tính thay vì bỏ qua hoặc cộng tùy ý.

Lợi nhuận gộp cần phản ánh doanh thu sau giảm giá và các chi phí cung cấp dịch vụ được quy vào mô hình, chẳng hạn hạ tầng, phí API bên thứ ba và phần hỗ trợ trực tiếp phù hợp với chính sách chi phí. Phải giữ phạm vi đó nhất quán giữa các phân khúc. LTV theo lợi nhuận gộp không tự bao gồm mọi chi phí phát triển sản phẩm hay chi phí quản lý chung.

Mô hình này cho phép mở rộng làm `G(t)` tăng, thu hẹp làm `G(t)` giảm và rời đi làm xác suất sống sót giảm. Dữ liệu quan sát chỉ là phần đã xảy ra; phần ngoài thời gian quan sát vẫn là dự báo.

### 8.2. Công thức rút gọn và điều kiện sử dụng

Trong mô hình đơn giản có doanh thu mỗi tài khoản không đổi, biên lợi nhuận gộp không đổi, xác suất rời đi cuối mỗi tháng không đổi, không mở rộng, không thu hẹp và không chiết khấu:

```text
ARPA tháng = MRR / Số tài khoản trả phí
Lợi nhuận gộp tháng mỗi tài khoản = ARPA tháng × Biên lợi nhuận gộp
LTV xấp xỉ = ARPA tháng × Biên lợi nhuận gộp / Tỷ lệ mất tài khoản tháng
```

ARPA là doanh thu bình quân mỗi tài khoản, khác với doanh thu bình quân mỗi người dùng. Công thức dùng tỷ lệ mất **tài khoản**, không lấy tỷ lệ mất người dùng hay tỷ lệ mất doanh thu thuần để thay vào.

Với giả định mỗi tài khoản đóng góp ngay tháng đầu và chỉ có thể rời đi cuối tháng, số tháng đóng góp kỳ vọng là `1/c`. Đây là kết quả của mô hình xác suất ổn định, không phải bằng chứng rằng từng khách sẽ ở đúng số tháng đó.

Giả sử một phân khúc có:

| Đầu vào | Giá trị giả định |
|---|---:|
| ARPA | 1 triệu đồng/tài khoản/tháng |
| Biên lợi nhuận gộp | 80% |
| Tỷ lệ mất tài khoản tháng | 4% |
| CAC | 8 triệu đồng/tài khoản |

Khi đó:

```text
Lợi nhuận gộp tháng = 1 × 80% = 0,8 triệu đồng/tài khoản
LTV xấp xỉ = 0,8 / 0,04 = 20 triệu đồng/tài khoản
LTV/CAC = 20 / 8 = 2,5
Thời gian hoàn vốn CAC đơn giản = 8 / 0,8 = 10 tháng
```

Thời gian hoàn vốn trên là thời gian tích lũy lợi nhuận gộp để bù CAC, giả định tài khoản còn trả phí và mức đóng góp không đổi. Nó không phải thời gian hoàn vốn dòng tiền của toàn công ty. Với trả trước năm, thu tiền sớm và tạo lợi nhuận gộp theo thời gian là hai điều cần báo cáo riêng.

Không thể suy ra mức 2,5 hoặc 10 tháng là tốt cho mọi SaaS. Khả năng tài trợ tăng trưởng còn phụ thuộc nguồn vốn, độ ổn định giữ chân, chi phí chưa đưa vào mô hình và thời gian quan sát đủ dài hay chưa.

### 8.3. Những tình huống công thức rút gọn dễ sai

- Tỷ lệ rời đi rất thấp trong một mẫu nhỏ khiến LTV ước tính tăng rất lớn. Chưa thấy khách rời đi không có nghĩa vòng đời vô hạn.
- NRR trên 100% có thể làm mức mất doanh thu thuần bằng không hoặc âm. Không lấy số đó làm mẫu số rồi kết luận LTV vô hạn hay âm.
- Khách mới và khách lâu năm có nguy cơ rời đi khác nhau, nên tỷ lệ tháng hiện tại chưa đại diện cho toàn vòng đời.
- Phí theo mức sử dụng làm doanh thu và chi phí thay đổi cùng lúc. Doanh thu tăng nhưng biên lợi nhuận có thể giảm.
- Gộp phân khúc tự phục vụ với phân khúc có bán hàng và triển khai chuyên sâu làm sai cả CAC lẫn chi phí phục vụ.
- Lấy chi phí marketing trong tháng chia số khách ký trong tháng có thể lệch khi chu kỳ bán hàng dài. Cần phương pháp phân bổ hoặc ghép nhóm chi phí và kết quả phù hợp.
- Chỉ tính kênh quảng cáo mà bỏ chi phí nhân sự bán hàng hoặc triển khai trước mua sẽ khiến CAC có vẻ thấp hơn phạm vi thực tế đã chọn.

Nên trình bày một khoảng kịch bản. Giữ ARPA 1 triệu đồng và biên 80%, nếu tỷ lệ mất tài khoản tháng lần lượt là 3%, 4% và 6%, LTV rút gọn lần lượt khoảng 26,67 triệu, 20 triệu và 13,33 triệu đồng. Đây là độ nhạy theo giả định, không phải ba mức dự báo đều được dữ liệu xác nhận.

## 9. Biến số liệu thành ưu tiên sản phẩm

Mỗi thay đổi cần nối từ vấn đề khách hàng đến một cơ chế tạo giá trị, rồi đến chỉ số có thể quan sát. Một chỉ số kinh doanh tăng không tự giải thích nên xây tính năng gì.

### 9.1. Từ dấu hiệu đến giả thuyết

Giả sử dữ liệu của LịchNhóm cho thấy tài khoản nhỏ rời đi sớm, còn một số tài khoản lớn mở rộng nhanh. Nhóm không nên kết luận ngay rằng bỏ khách nhỏ và chỉ làm tính năng doanh nghiệp là đúng. Cần kiểm tra khách nhỏ có cùng nhu cầu, có được kích hoạt đầy đủ và có chi phí phục vụ phù hợp không.

Một chuỗi lập luận có thể là:

```text
Quan sát: nhiều tài khoản không công bố lịch đầu tiên.
Bằng chứng định tính: nhập danh sách nhân viên mất quá nhiều thao tác.
Giả thuyết: hỗ trợ nhập và sửa lỗi dễ hiểu sẽ giúp hoàn thành công việc đầu tiên.
Kết quả sớm: nhiều tài khoản có lịch thật được xác nhận.
Kết quả trễ: nhóm đã đủ thời gian quan sát giữ chân tốt hơn.
Rào chắn: lỗi dữ liệu, yêu cầu hỗ trợ và chi phí triển khai không tăng quá mức chấp nhận.
```

Cần kiểm chứng từng mắt xích. Tăng số lần bấm nút nhập không có giá trị nếu lịch vẫn sai và khách phải làm lại ngoài hệ thống.

### 9.2. Chọn can thiệp theo nguồn thất thoát

| Vấn đề đã có bằng chứng | Hướng can thiệp | Điều cần tránh |
|---|---|---|
| Không đạt giá trị đầu tiên | Đơn giản hóa thiết lập, mẫu dữ liệu, hỗ trợ đúng chỗ | Mua thêm lưu lượng vào một quy trình đang thất bại |
| Dùng được nhưng không lặp lại | Cải thiện công việc cốt lõi, độ tin cậy, tích hợp | Dùng thông báo dày đặc để thay thế nhu cầu thật |
| Thanh toán thất bại ngoài ý muốn | Cập nhật phương thức, nhắc rõ, thử lại theo chính sách, ân hạn phù hợp | Gộp mọi mất khách vào “không thích sản phẩm” |
| Nhu cầu vượt gói nhưng không mua thêm | Làm rõ giá trị gói, quyền mua và dự toán chi phí | Đột ngột khóa công việc đang làm |
| Mở rộng doanh thu nhưng lợi nhuận giảm | Xem chi phí phục vụ và cấu trúc giá | Chỉ thưởng theo doanh thu tăng thêm |
| Khách muốn giảm quy mô thật | Hỗ trợ giảm gói và giữ giá trị phù hợp | Cản hủy hoặc che giấu lựa chọn rẻ hơn |

Phân biệt mất khách chủ động do quyết định của khách với mất khách ngoài ý muốn do thanh toán là bước chẩn đoán hữu ích. Tuy nhiên, lỗi thanh toán lặp lại do trải nghiệm khó hiểu vẫn là vấn đề của hệ thống sản phẩm, không phải lý do để bỏ khỏi báo cáo.

### 9.3. Kiểm chứng mà không đo nhầm

Với một thử nghiệm nâng cấp hoặc onboarding, cần xác định trước:

- **Đơn vị phân nhóm:** thường là tài khoản nếu các thành viên cùng chia sẻ tính năng và quyết định mua.
- **Tập đủ điều kiện:** ví dụ chỉ tài khoản trả phí tháng chưa dùng tính năng đó; không lẫn khách có hợp đồng riêng.
- **Giả thuyết và kết quả chính:** chẳng hạn tỷ lệ hoàn thành lịch có xác nhận, không chỉ số lượt xem thông báo.
- **Rào chắn:** yêu cầu hỗ trợ, hóa đơn bị khiếu nại, lỗi phân quyền, lợi nhuận gộp và tỷ lệ giảm gói.
- **Thời gian theo dõi:** đủ cho nhịp công việc; kết luận về gia hạn cần các tài khoản đã đến hạn.

Không chia ngẫu nhiên từng người trong cùng tài khoản nếu họ ảnh hưởng trực tiếp đến trải nghiệm của nhau rồi coi các quan sát là độc lập. Khi không thể thử nghiệm ngẫu nhiên, có thể triển khai theo nhóm và phân tích so sánh có điều chỉnh, nhưng cần nêu hạn chế về suy luận nhân quả.

Một thử nghiệm ngắn có thể cho thấy cách giải thích giá tốt hơn làm giảm câu hỏi hỗ trợ. Nó chưa chứng minh LTV đã tăng vì phần lớn vòng đời khách hàng vẫn chưa xảy ra.

## 10. Thiết kế vận hành thuê bao đáng tin cậy

Trải nghiệm tính phí là một phần của sản phẩm. Sai hóa đơn hay mất quyền truy cập khi đã trả tiền có thể phá hỏng giá trị mà nhóm đã mất nhiều tháng xây dựng.

### 10.1. Những quyết định cần mô tả trước khi ra mắt

| Tình huống | Câu hỏi phải có câu trả lời |
|---|---|
| Thêm seat giữa kỳ | Tính ngay, tính kỳ sau hay theo phần thời gian còn lại? Người mua xem trước ở đâu? |
| Giảm gói | Hiệu lực ngay hay cuối kỳ? Tính năng và dữ liệu vượt giới hạn sẽ thế nào? |
| Hủy gia hạn | Khách còn dùng đến ngày nào? Có xác nhận và trạng thái rõ không? |
| Thanh toán lỗi | Nhắc ai, thử lại khi nào theo chính sách, ân hạn ra sao? |
| Gia hạn hoặc đổi giá | Ai nhận thông tin, báo trước thế nào theo điều khoản áp dụng? |
| Kết thúc dịch vụ | Xuất dữ liệu, thời hạn lưu và việc xóa dữ liệu được giải thích thế nào? |

Các điều kiện thương mại và thời hạn thông báo cần được kiểm tra theo hợp đồng và yêu cầu pháp lý áp dụng. Bài học không ấn định một chính sách pháp lý chung cho mọi thị trường.

### 10.2. Dữ liệu tối thiểu để đo đúng

Nhóm sản phẩm cần thống nhất với kỹ thuật, tài chính và các nhóm thương mại về nguồn dữ liệu và khóa liên kết. Tối thiểu cần nhận diện được tài khoản, thuê bao, gói, đơn vị tính phí, chu kỳ, tiền tệ, thời điểm hiệu lực và lý do thay đổi.

Phải phân biệt thời điểm sự kiện được ghi nhận với thời điểm thay đổi có hiệu lực. Một khách hủy gia hạn hôm nay nhưng còn trả phí đến hết tháng sau không giống khách đã kết thúc hôm nay. Định nghĩa báo cáo phải thể hiện đúng sự khác biệt này.

Thông báo từ cổng thanh toán có thể đến lặp hoặc đến muộn. Thiết kế xử lý cần tránh cộng cùng một lần nâng cấp hai lần, đồng thời có đối soát giữa hệ thống tính phí, quyền truy cập và bảng chỉ số. Các sự kiện hành vi sản phẩm không nên tự thay thế sổ ghi nhận thanh toán.

Chỉ thu dữ liệu cần thiết cho quyết định và hạn chế quyền truy cập phù hợp. Khi xem sức khỏe tài khoản, tổng hợp mức sử dụng ở cấp tổ chức thường hữu ích hơn việc phơi bày hoạt động cá nhân không cần thiết.

## 11. Sản phẩm mẫu: bản quyết định SaaS từ số liệu đến thử nghiệm

### 11.1. Bối cảnh và yêu cầu đầu vào

LịchNhóm có 80 tài khoản trả phí ở đầu một tháng, tổng MRR là 160 triệu đồng/tháng. Trong tập này:

- 8 tài khoản rời đi, tương ứng mất 16 triệu đồng MRR.
- Các tài khoản còn lại giảm gói, tổng thu hẹp 8 triệu đồng MRR.
- Một số tài khoản còn lại mua thêm, tổng mở rộng 32 triệu đồng MRR.

Trong cùng tháng, có 12 tài khoản mới, tổng MRR mới 24 triệu đồng. Không có tái kích hoạt, tác động ngoại tệ hoặc khoản thu một lần. Số liệu giảm gói và mua thêm đã được tổng hợp thành các biến động không trùng lặp theo chính sách báo cáo.

Một phân khúc riêng đang được dùng để lập mô hình kinh tế có ARPA 2 triệu đồng/tài khoản/tháng, biên lợi nhuận gộp 75%, tỷ lệ mất tài khoản tháng 5% và CAC 12 triệu đồng/tài khoản. Chỉ trong mô hình rút gọn này, giả định các đại lượng không đổi, không mở rộng, không thu hẹp và không chiết khấu. Không coi các giả định của phân khúc riêng là mô tả đầy đủ cho tập 80 tài khoản ở trên.

Nhóm cần hoàn thành các phần sau của bản quyết định:

1. Tính giữ chân tài khoản, GRR, NRR, MRR cuối tháng và số tài khoản cuối tháng.
2. Giải thích vì sao NRR có thể lớn hơn 100% trong khi mất khách vẫn đáng quan tâm.
3. Tính LTV theo lợi nhuận gộp, LTV/CAC và thời gian hoàn vốn CAC đơn giản cho phân khúc riêng.
4. Đề xuất hai câu hỏi nghiên cứu trước khi ưu tiên một tính năng nâng gói mới.
5. Chọn một kết quả chính và hai rào chắn cho thử nghiệm cải thiện giá trị đầu tiên.

### 11.2. Bảng kết quả đã đối soát

```text
Giữ chân tài khoản = (80 - 8) / 80 = 90%
GRR = (160 - 16 - 8) / 160 = 85%
NRR = (160 - 16 - 8 + 32) / 160 = 105%
MRR cuối tháng = 160 + 24 + 32 - 8 - 16 = 192 triệu đồng/tháng
Số tài khoản cuối tháng = 80 - 8 + 12 = 84

Lợi nhuận gộp tháng mỗi tài khoản của phân khúc riêng = 2 × 75% = 1,5 triệu đồng
LTV rút gọn = 1,5 / 0,05 = 30 triệu đồng/tài khoản
LTV/CAC = 30 / 12 = 2,5
Hoàn vốn CAC đơn giản = 12 / 1,5 = 8 tháng
```

NRR đạt 105% vì phần mua thêm của các tài khoản đầu kỳ vượt phần mất và thu hẹp. Chỉ số không cho biết vấn đề của tám tài khoản đã rời đi, cũng không chứng minh phần mở rộng sẽ tiếp tục. Cần xem khách rời đi thuộc nhu cầu nào, ai mở rộng và việc mở rộng có lợi nhuận không.

Hai câu hỏi nghiên cứu có thể là: “Các tài khoản rời đi đã hoàn thành công việc đầu tiên chưa, và điều gì khiến họ dừng?” và “Tài khoản mua thêm đang mở rộng vì có thêm nhu cầu thật hay vì thay đổi giá?” Câu hỏi nên được trả lời bằng dữ liệu kết hợp trao đổi với đúng vai trò trong tài khoản, không chỉ dựa vào suy đoán của nhóm nội bộ.

Một kết quả chính cho thử nghiệm onboarding có thể là tỷ lệ tài khoản đủ điều kiện công bố lịch thật và nhận xác nhận ca trong thời hạn đã định trước. Hai rào chắn có thể là tỷ lệ lịch phải sửa do nhập sai và số yêu cầu hỗ trợ trên mỗi tài khoản. Gia hạn và lợi nhuận gộp vẫn cần được theo dõi về sau để kiểm chứng tác động dài hạn.

### 11.3. Đầu ra hoàn chỉnh: bản quyết định LN-ONB-01

Bản dưới đây là **đề xuất thử nghiệm**, chưa phải kết quả quan sát hay bằng chứng rằng nhập dữ liệu là nguyên nhân rời đi. Các ngưỡng được chọn để minh họa cách viết điều kiện quyết định, không phải chuẩn SaaS.

| Thành phần | Nội dung chốt trong bản quyết định |
|---|---|
| Chẩn đoán | NRR 105% cùng GRR 85% và giữ chân tài khoản 90% cho thấy mở rộng đang bù thất thoát; chưa biết nguyên nhân mất khách. Không dùng tổng MRR 192 triệu để kết luận onboarding tốt. |
| Quyết định ưu tiên | Trước khi xây thêm tính năng nâng gói, kiểm tra lịch sử giá trị đầu tiên của tám tài khoản rời đi và trao đổi với người triển khai cùng người mua. Chỉ đưa mẫu cải thiện nhập dữ liệu vào thử nghiệm nếu bằng chứng xác nhận đây là trở ngại đáng kể. |
| Giả thuyết cần kiểm chứng | Với tài khoản mới cần nhập danh sách nhân viên, cho xem trước lỗi và sửa từng dòng giúp hoàn thành lịch thật, thay vì bỏ dở thiết lập. |
| Phạm vi | Tài khoản mới bắt đầu dùng thử gói tháng, có nhu cầu phân ca thật, chưa công bố lịch; loại tài khoản trình diễn, hợp đồng năm và hợp đồng tùy chỉnh. Phân nhóm ở cấp tài khoản, giữ nhóm đến hết cửa sổ quan sát. |
| Thay đổi đưa ra thử nghiệm | Luồng xem trước dữ liệu, thông báo lỗi theo dòng và lưu bản nháp; không đổi giá, gói hay tự cấp thêm seat trả phí. Có cờ tắt để quay về luồng cũ. |
| Kết quả chính | Số tài khoản trong nhóm công bố lịch cho ít nhất một tuần làm việc thật và có ít nhất một nhân viên xác nhận trong 14 ngày từ lúc bắt đầu dùng thử, chia cho toàn bộ tài khoản đủ điều kiện đã được phân vào nhóm. Chỉ tính các nhóm đã đủ 14 ngày. |
| Rào chắn | Tỷ lệ lịch đã công bố phải sửa do nhập sai trong 14 ngày không quá 2%; số yêu cầu hỗ trợ về thiết lập trên mỗi tài khoản trong 14 ngày không tăng quá 0,2 so với đối chứng. Theo dõi riêng mọi lỗi mất dữ liệu hoặc truy cập sai quyền. |
| Quy tắc ra quyết định | Mục tiêu minh họa là cải thiện ít nhất 10 điểm phần trăm so với đối chứng và không vi phạm rào chắn. Trước chạy phải chốt cỡ mẫu và cách đánh giá độ bất định dựa trên tỷ lệ nền, không dừng sớm chỉ vì một ngày đẹp số. Thiếu mẫu thì kết luận chưa đủ bằng chứng; có lỗi mất dữ liệu hoặc sai quyền thì dừng ngay. |
| Theo dõi sau thử nghiệm | Nếu đạt điều kiện mới mở rộng từng nhóm; kiểm tra giữ chân ở cùng tuổi thuê bao và gia hạn khi đến hạn. Chưa công bố LTV tăng từ kết quả kích hoạt trong 14 ngày. |

Tiêu chí nghiệm thu sản phẩm và phép đo:

| Mã | Given (điều kiện có trước) | When (hành động) | Then (kết quả phải kiểm chứng được) |
|---|---|---|---|
| AC-1 | Tài khoản đủ điều kiện, tệp nhập có dòng trùng mã nhân viên | Người quản lý xem trước | Dòng lỗi được chỉ rõ, dữ liệu chưa được ghi chính thức; người quản lý sửa hoặc bỏ dòng trước khi xác nhận. |
| AC-2 | Tệp hợp lệ và người quản lý có quyền nhập | Người quản lý xác nhận cùng một yêu cầu hai lần do mạng chậm | Chỉ tạo một bộ dữ liệu hợp lệ, không nhân đôi nhân viên; dữ liệu cũ không bị mất. |
| AC-3 | Một tài khoản trong nhóm đã công bố lịch và có nhân viên xác nhận trong cửa sổ 14 ngày | Tác vụ tổng hợp chạy lại | Tài khoản chỉ đóng góp một lần vào tử số; mẫu số và nhóm thử nghiệm không đổi. |
| AC-4 | Tài khoản mới được theo dõi 7 ngày, chưa đạt giá trị đầu tiên | Nhóm xem báo cáo | Hiển thị là chưa đủ cửa sổ, không coi là thất bại 14 ngày; chỉ so sánh các tài khoản đã đủ tuổi quan sát. |

**Ba lựa chọn thiết kế và lý do:**

1. **Ưu tiên chẩn đoán trước xây nâng gói:** tỷ lệ giữ chân thấp không cho biết nguyên nhân; tránh đầu tư vào mở rộng khi một nhóm khách còn chưa nhận giá trị ban đầu.
2. **Tách thử nghiệm khỏi giá và quyền mua:** giữ thay đổi ở nhập dữ liệu giúp giải thích tác động dễ hơn, đồng thời tránh phát sinh phí ngoài mong đợi khi mời nhân viên.
3. **Đo kết quả cấp tài khoản theo cùng tuổi quan sát:** các thành viên chia sẻ một lịch và ảnh hưởng nhau, nên số lượt nhấp hay phân nhóm từng người không đại diện cho quan hệ thuê bao.

**Nhánh ngoại lệ vận hành:** nếu tài khoản đặt lịch hủy hôm nay nhưng còn quyền đã trả đến cuối kỳ, nó tiếp tục có quyền theo điều khoản và chỉ chuyển sang đã kết thúc tại thời điểm hiệu lực. Thông báo thanh toán gửi lặp không tạo thêm lần mở rộng; hệ thống đối soát trước khi cập nhật chỉ số. Nếu sự cố thử nghiệm gây mất dữ liệu hoặc sai quyền, tắt thay đổi, bảo toàn lịch đã có và điều tra; không bỏ các tài khoản bị lỗi khỏi mẫu để làm kết quả tốt lên. Đây là quy tắc nghiệm thu cho thiết kế tương lai, không phải biến động mới cộng vào tập 80 tài khoản đã tính.

## 12. Kết nối vào lộ trình và quyết định ra mắt

Một lộ trình SaaS cần cân bằng khả năng giành khách mới, giúp khách đạt giá trị, duy trì chất lượng dịch vụ và mở rộng hợp lý. Không có một tỷ lệ nguồn lực đúng cho mọi giai đoạn. Quyết định nên phản ánh nút thắt đã có bằng chứng và chi phí cơ hội.

Trước khi đưa một sáng kiến vào lộ trình, hãy viết ngắn gọn:

1. **Ai đang gặp vấn đề gì?** Xác định vai trò, loại tài khoản và công việc.
2. **Giá trị nào sẽ thay đổi?** Nêu kết quả khách nhận thay vì chỉ tên tính năng.
3. **Vì sao điều đó tác động đến thuê bao?** Chỉ ra cơ chế với kích hoạt, giữ chân, mở rộng hoặc chi phí phục vụ.
4. **Đo bằng tập nào và trong bao lâu?** Thống nhất mẫu số, cohort và chu kỳ hợp đồng.
5. **Điều gì không được xấu đi?** Đặt rào chắn về trải nghiệm, hóa đơn, độ tin cậy và hiệu quả kinh tế.
6. **Khi nào điều chỉnh hoặc dừng?** Nêu tín hiệu bác bỏ giả thuyết và cách thu hẹp triển khai.

Khi ra mắt một thay đổi gói hoặc thuê bao, phải kiểm tra cả thông tin khách nhìn thấy, quyền sử dụng thực tế, hóa đơn và dữ liệu đo lường. Kết quả sau ra mắt cần được đọc cùng phản hồi định tính và thời gian đủ trưởng thành của nhóm khách.

Điểm cốt lõi là quản trị một quan hệ tạo giá trị qua nhiều kỳ. Mở rộng lành mạnh đến từ việc khách giải quyết thêm nhu cầu bằng sản phẩm. Giá trị vòng đời giúp đánh giá hệ quả kinh tế của quan hệ đó, nhưng chỉ hữu ích khi định nghĩa, giả định và độ bất định đều được trình bày rõ.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Lấy 25 người dùng ngừng đăng nhập làm 25 tài khoản mất khách | Trộn người thao tác với đơn vị mua; một doanh nghiệp nhiều người bị đếm nhiều lần | Lập khóa tài khoản thương mại và kiểm tra trạng thái trả phí có hiệu lực. Sai: đếm người không đăng nhập → Đúng: đếm tài khoản đầu kỳ đã kết thúc, rồi dùng hoạt động cá nhân để chẩn đoán. |
| Cộng MRR khách mới vào NRR hoặc trộn tập tháng với hợp đồng năm chưa đến hạn | Mẫu số và tử số không cùng tập; tăng trưởng thu hút khách che mất giữ chân yếu | Khóa danh sách tài khoản đầu kỳ; phân loại riêng mới, mở rộng, thu hẹp, mất và tái kích hoạt. Báo cáo gia hạn năm chỉ trên hợp đồng thực sự đến hạn. |
| Đưa toàn bộ tiền trả trước năm và phí triển khai vào MRR tháng thu tiền | Nhầm tiền thu với doanh thu định kỳ chuẩn hóa, gây đỉnh giả trong báo cáo | Ví dụ phí định kỳ năm 12 triệu và triển khai 3 triệu → MRR 1 triệu, khoản triển khai báo riêng; đối soát tiền thu và kế toán bằng báo cáo khác. |
| Dùng tỷ lệ mất doanh thu thuần âm hoặc tháng không mất khách để chia ra LTV | Công thức rút gọn mất điều kiện áp dụng; kết quả âm hoặc vô hạn không có ý nghĩa | Dùng mất tài khoản với giả định ổn định nếu có cơ sở; nếu mẫu nhỏ thì báo chưa đủ dữ liệu, trình bày độ nhạy theo kịch bản hoặc mô hình dòng giá trị có thời hạn. |
| Mời thêm thành viên là tự tính phí ngay, kể cả người mời không có quyền mua | Đồng nhất cộng tác với đồng ý thương mại; có thể tăng MRR ngắn hạn nhưng tạo khiếu nại và hạn chế sử dụng | Tách quyền mời khỏi quyền phê duyệt phí; cho người mua xem số tiền hiện tại, kỳ sau và ngày hiệu lực, chỉ áp dụng sau bước xác nhận phù hợp chính sách. |
| Ghi nhận mất khách ngay ngày đặt lịch hủy hoặc cộng nâng cấp hai lần vì sự kiện lặp | Bỏ qua ngày hiệu lực và khóa sự kiện; lệch quyền truy cập, hóa đơn và chỉ số | Lưu cả ngày nhận và ngày hiệu lực; chống trùng theo định danh giao dịch/sự kiện, đối soát định kỳ. Đặt lịch hủy → giữ quyền đã trả đến hết kỳ, sau đó mới ghi nhận kết thúc theo định nghĩa báo cáo. |
| Tuyên bố LTV tăng ngay khi tỷ lệ hoàn tất hướng dẫn tăng | Dùng chỉ số gần thay cho kết quả dài hạn, chưa kiểm tra quan hệ nhân quả | Đo hoàn tất công việc thật, theo dõi nhóm đủ tuổi và rào chắn; báo “kích hoạt cải thiện” trước, chỉ cập nhật mô hình LTV khi có bằng chứng giữ chân và đóng góp kinh tế. |

## Bài thực hành

Các bài dưới đây độc lập với nhau và với tập dữ liệu của Sản phẩm mẫu. Tất cả số tiền là giả định, cùng tiền tệ; không có thuế hoặc biến động tỷ giá trừ khi đề nói khác.

### Bài 1. Chọn đơn vị và chuẩn hóa doanh thu

Tài khoản doanh nghiệp AnCa có 20 seat đã mua, 8 người dùng hoạt động, một thuê bao năm. Phí định kỳ sau giảm giá là 24 triệu đồng cho 12 tháng; phí triển khai một lần là 4 triệu đồng, cùng thu ở đầu kỳ. AnCa đặt lịch không gia hạn khi vẫn còn 15 ngày quyền sử dụng đã trả. Chính sách không hoàn tiền và cho dùng đến hết kỳ.

**Đầu ra:** chỉ ra đơn vị đo giữ chân, tính MRR và tiền thu đầu kỳ, xác định tài khoản có mất ngay ngày đặt lịch hủy không, cùng hai trường dữ liệu thời gian cần lưu để giải thích kết quả.

### Bài 2. Đối soát giữ chân và tăng trưởng

Đầu tháng có 50 tài khoản trả phí, MRR 100 triệu đồng/tháng. Trong tập đầu kỳ, 5 tài khoản kết thúc làm mất 10 triệu MRR, các tài khoản khác giảm gói 5 triệu và mua thêm 15 triệu. Có 6 tài khoản mới tạo 12 triệu MRR. Không tái kích hoạt, không thay đổi tiền tệ; biến động không trùng lặp.

**Đầu ra:** tính giữ chân tài khoản, GRR, NRR, MRR cuối tháng và số tài khoản cuối tháng; viết hai câu phân biệt tình trạng tập khách cũ với tăng trưởng toàn bộ. Ghi đơn vị và mẫu số.

### Bài 3. Xử lý mẫu nhỏ và LTV không xác định

Một phân khúc mới có 20 tài khoản, quan sát hai tháng chưa thấy tài khoản nào rời đi. ARPA tháng là 1,2 triệu đồng/tài khoản, biên lợi nhuận gộp 75% và CAC 9 triệu đồng/tài khoản. Nhóm bán hàng đề nghị ghi LTV vô hạn. Để lập kế hoạch, nhóm sản phẩm được yêu cầu xét riêng các kịch bản mất tài khoản tháng 2%, 4% và 6%, không mở rộng, không thu hẹp, không chiết khấu, các đại lượng không đổi và đóng góp ngay từ tháng đầu.

**Đầu ra:** giải thích có chấp nhận LTV vô hạn không; tính LTV theo lợi nhuận gộp cho ba kịch bản và hoàn vốn CAC đơn giản; nêu hai dữ liệu cần bổ sung trước khi dùng mô hình để tăng ngân sách thu hút khách.

### Bài 4. Thiết kế mở rộng có xác nhận và xử lý ngoại lệ

Một tài khoản đang dùng 10 seat với giá 100.000 đồng/seat/tháng. Kỳ giả định dài đúng 30 ngày; tại lúc thêm 4 seat còn đúng 15 ngày. Chính sách bài tập: tính ngay phần thời gian còn lại theo ngày, không làm tròn thêm, không thuế, không chiết khấu; chu kỳ sau tính đủ số seat mới. Chỉ người có quyền thanh toán được xác nhận; chỉ cấp seat bổ sung khi khoản điều chỉnh thanh toán thành công. Thanh toán lỗi giữ nguyên 10 seat cũ, không tự thử lại nếu người mua chưa chọn lại thao tác. Cổng thanh toán có thể báo cùng giao dịch hai lần.

**Đầu ra:** viết bản xem trước gồm tiền trả ngay và phí định kỳ kỳ sau; tính MRR trước/sau và phần mở rộng khi thay đổi thành công. Viết ít nhất bốn tiêu chí Given–When–Then bao phủ đúng quyền, thành công, thất bại và thông báo trùng; thêm một rào chắn cho đợt triển khai. Phân biệt khoản thu điều chỉnh giữa kỳ với MRR mở rộng.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Đơn vị giữ chân là **một tài khoản doanh nghiệp**, không phải 20 seat hay 8 người hoạt động. MRR = 24/12 = **2 triệu đồng/tháng**; tiền thu đầu kỳ = 24 + 4 = **28 triệu đồng**. Phí triển khai không định kỳ nên không đưa vào MRR. Ngày đặt lịch không gia hạn chưa phải ngày mất tài khoản vì quyền đã trả vẫn còn; lưu thời điểm yêu cầu hủy và thời điểm kết thúc có hiệu lực. Việc phân loại MRR khi có thông báo hủy cũng cần được ghi rõ trong chính sách báo cáo, không suy ra từ tiền thu.

**Bài 2.** Dùng tập **50 tài khoản đầu kỳ**, MRR đầu kỳ **100 triệu đồng/tháng**:

- Giữ chân tài khoản = (50 − 5)/50 = **90%**.
- GRR = (100 − 10 − 5)/100 = **85%**.
- NRR = (100 − 10 − 5 + 15)/100 = **100%**.
- MRR cuối tháng = 100 − 10 − 5 + 15 + 12 = **112 triệu đồng/tháng**.
- Số tài khoản cuối tháng = 50 − 5 + 6 = **51**.

Tập cũ giữ nguyên tổng MRR nhờ mở rộng bù đúng mất và thu hẹp, nhưng đã mất 10% số tài khoản. Tổng MRR tăng 12% nhờ khách mới, nên không thể diễn giải mức tăng này thành giữ chân tài khoản tốt hơn.

**Bài 3.** Không chấp nhận LTV vô hạn: chưa quan sát rời đi trong mẫu nhỏ và thời gian ngắn chỉ là thiếu bằng chứng về đuôi vòng đời. Lợi nhuận gộp tháng mỗi tài khoản = 1,2 × 75% = **0,9 triệu đồng**. Với các giả định đã cho, LTV lần lượt là 0,9/0,02 = **45 triệu**, 0,9/0,04 = **22,5 triệu**, 0,9/0,06 = **15 triệu đồng/tài khoản**. Hoàn vốn đơn giản = 9/0,9 = **10 tháng**, có điều kiện tài khoản còn đóng góp đều, không bảo đảm mọi tài khoản sẽ hoàn vốn. Cần lịch sử giữ chân theo tuổi thuê bao đủ dài và chi phí phục vụ/thu hút được phân bổ cùng phân khúc; ba kịch bản là độ nhạy, không phải ba ước lượng đã được kiểm chứng.

**Bài 4.** Xem trước: tiền điều chỉnh trả ngay = 4 × 100.000 × 15/30 = **200.000 đồng**; kỳ sau = 14 × 100.000 = **1.400.000 đồng/tháng**. MRR trước = **1.000.000**, sau = **1.400.000 đồng/tháng**; mở rộng = **400.000 đồng/tháng** khi thay đổi có hiệu lực. Khoản thu cho nửa kỳ là dòng tiền điều chỉnh, không phải nhịp doanh thu chuẩn hóa.

| Tiêu chí | Given | When | Then |
|---|---|---|---|
| Đúng quyền | Thành viên không có quyền thanh toán | Đề nghị thêm 4 seat | Cho gửi yêu cầu đến người có quyền; không thu tiền hoặc đổi quyền lợi. |
| Thành công | Người có quyền thấy bản xem trước nêu trên | Xác nhận và thanh toán thành công | Áp dụng 14 seat một lần; lưu thời điểm hiệu lực, số tiền và MRR mở rộng 400.000 đồng/tháng. |
| Thất bại | Người có quyền xác nhận cùng thay đổi | Thanh toán bị từ chối | Giữ 10 seat và MRR 1.000.000 đồng/tháng, thông báo lỗi có thể xử lý; không cấp thêm rồi âm thầm đòi phí. |
| Trùng lặp | Giao dịch thành công đã áp dụng | Nhận lại thông báo cùng định danh | Không thu thêm, không cấp thành 18 seat, không cộng thêm một lần mở rộng; kết quả vẫn 14 seat. |

Rào chắn phù hợp là **không có trường hợp thu tiền hai lần hoặc cấp thêm seat cho người không có quyền mua**; khi phát hiện thì dừng mở rộng triển khai để đối soát. Nó ngăn tăng trưởng doanh thu giả bằng trải nghiệm tính phí sai.

</details>

## Câu hỏi tự kiểm tra

1. Một tài khoản có 40 người dùng nhưng chỉ 10 người hoạt động tháng này có đồng nghĩa đã mất 30 khách hàng không? Vì sao?
2. Vì sao GRR theo định nghĩa trong bài không vượt 100%, trong khi NRR có thể vượt 100%?
3. Nếu chuyển nhiều khách tháng sang trả trước năm, có thể tuyên bố giữ chân cải thiện ngay không? Cần đợi hoặc xem thêm gì?
4. Cùng tăng MRR 10%, tăng giá và thêm seat có cho thấy cùng một loại giá trị khách hàng không?
5. Vì sao không dùng tỷ lệ mất doanh thu thuần âm làm mẫu số trong công thức LTV rút gọn theo mất tài khoản?
6. Tài khoản đạt giá trị đầu tiên có tỷ lệ gia hạn cao hơn có đủ chứng minh ép mọi khách theo đúng luồng kích hoạt sẽ tăng gia hạn không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không.** Người dùng và tài khoản là hai đơn vị khác nhau; cần xác định tài khoản còn quan hệ trả phí hay đã kết thúc. Hoạt động giảm là tín hiệu để tìm hiểu giá trị và mức triển khai, chưa phải số khách mất.
2. **GRR chỉ trừ mất và thu hẹp khỏi nền đầu kỳ**, nên tối đa bằng nền khi các khoản trừ không âm. NRR cộng mở rộng của cùng tập, vì vậy mua thêm có thể vượt phần mất và đưa tỷ lệ lên trên 100%.
3. **Chưa thể tuyên bố.** Cam kết năm làm lùi cơ hội hủy được quan sát và có thể giữ doanh thu dù khách đã ngừng dùng. Cần xem công việc lặp lại, nhóm cùng tuổi và kết quả của các hợp đồng thực sự đến kỳ gia hạn.
4. **Không.** Tăng giá có thể không tăng phạm vi sử dụng; thêm seat có thể phản ánh nhu cầu mở rộng nhưng cũng có thể là mua dư. Tách động lực tăng trưởng rồi kiểm tra mức dùng, kết quả và khả năng duy trì sau thay đổi.
5. **Vì sai đại lượng và sai mô hình.** Tỷ lệ mất doanh thu thuần có chứa mở rộng, không đại diện xác suất tài khoản rời đi. Chia lợi nhuận gộp tháng cho số âm không tạo ra ước lượng vòng đời có nghĩa; cần mô hình phù hợp với mở rộng hoặc giả định mất tài khoản đáng tin cậy.
6. **Chưa đủ.** Tài khoản có động lực hoặc nhu cầu mạnh có thể vừa kích hoạt sớm vừa dễ gia hạn. Cần giả thuyết cơ chế, thử nghiệm cấp tài khoản hoặc thiết kế so sánh có nêu hạn chế, cùng dữ liệu gia hạn đủ trưởng thành và rào chắn.

</details>

## Checklist nghiệm thu

- [ ] Xác định đơn vị tài khoản, người dùng, thuê bao và seat; không đếm trùng doanh nghiệp khi tổng hợp.
- [ ] Công bố chu kỳ, tiền tệ, tập đầu kỳ và ngày hiệu lực cho từng chỉ số giữ chân.
- [ ] Cầu nối MRR khớp đầu/cuối kỳ; khách mới, tái kích hoạt, mở rộng, thu hẹp và mất không chồng lấn.
- [ ] Phí định kỳ năm đã chuẩn hóa theo tháng; tiền thu, phí một lần và kế toán được tách khỏi MRR.
- [ ] Báo cáo đồng thời giữ chân tài khoản, GRR và NRR, có phân khúc đủ mẫu và nhóm cùng tuổi thuê bao.
- [ ] Mẫu số gia hạn chỉ chứa hợp đồng đến hạn; nhóm chưa đủ thời gian được đánh dấu rõ, không coi là thành công hoặc thất bại sớm.
- [ ] Mô hình LTV ghi phạm vi lợi nhuận/chi phí, đơn vị thời gian và giả định; không chia cho tỷ lệ mất bằng không hoặc tỷ lệ mất doanh thu thuần âm.
- [ ] Người có quyền mua xem được tiền trả ngay, phí kỳ sau, thời điểm hiệu lực và xác nhận trước thay đổi thương mại.
- [ ] Đã kiểm tra thanh toán lỗi, thông báo lặp và đặt lịch hủy; hóa đơn, quyền truy cập và chỉ số không mâu thuẫn.
- [ ] Thử nghiệm có tập đủ điều kiện, phân nhóm cấp tài khoản, kết quả công việc thật, cửa sổ quan sát, rào chắn và điều kiện dừng.
- [ ] Có cách giảm gói, kết thúc và xuất dữ liệu theo chính sách đã công bố; dữ liệu cá nhân không cần thiết không được đưa vào báo cáo sức khỏe tài khoản.

## Tài liệu tham khảo

1. [Stripe Docs: How subscriptions work](https://docs.stripe.com/billing/subscriptions/overview)  
   Tra cứu vòng đời thuê bao, quan hệ giữa trạng thái thanh toán và quyền truy cập; dùng để đối chiếu thiết kế ở mục 3 và 10, không coi cấu hình một nhà cung cấp là chính sách bắt buộc cho mọi SaaS.
2. [Stripe: Net revenue retention for SaaS businesses](https://stripe.com/resources/more/net-revenue-retention)  
   Đối chiếu công thức NRR, sự khác nhau với GRR và vai trò mở rộng trong tập khách hiện hữu ở mục 7; các số liệu bài tập trong bài này là giả định độc lập.
3. [Stripe Support: Calculating subscriber lifetime value in Billing](https://support.stripe.com/questions/calculating-subscriber-lifetime-value-in-billing)  
   Tra cách công cụ này dùng doanh thu bình quân và tỷ lệ mất thuê bao để ước lượng LTV; phân biệt LTV theo doanh thu của công cụ với LTV theo lợi nhuận gộp được định nghĩa ở mục 8, không sao chép ngầm giả định khi tỷ lệ mất bằng không.
4. [Curiskis và cộng sự: A novel approach to predicting customer lifetime value in B2B SaaS companies, Journal of Marketing Analytics (2023)](https://link.springer.com/article/10.1057/s41270-023-00234-6)  
   Nghiên cứu gốc về dự báo CLV cho B2B SaaS khi có nhiều sản phẩm, khách hàng khác nhau và lịch sử ngắn; dùng để tra giới hạn của mô hình vòng đời đơn giản, lưu ý định nghĩa CLV trong nghiên cứu dựa trên doanh thu dự báo chiết khấu.
