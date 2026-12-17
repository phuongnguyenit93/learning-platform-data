# Nghiệm thu đổi lớp giữa hai nhóm có mức thu khác nhau

> **Trọng tâm bài học:** Nghiệm thu một lần đổi lớp phải đối chiếu đồng thời quyền học, khoản phải thu và thanh toán, không chỉ kiểm tra tên lớp đích hoặc số chênh lệch giá. **Nguyên tắc cốt lõi:** Mọi kết quả phải truy về đúng cơ sở, chương trình áp dụng cho khóa, lần đăng ký và phiên bản chính sách; chỉ thông báo hoàn tất khi đào tạo và tài chính đã nhất quán.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ, lần đăng ký và lần thi khi xác định phạm vi đổi lớp.
- Lập bộ bằng chứng lựa chọn biểu phí và chính sách đổi theo cơ sở, khóa và thời điểm hồ sơ hợp lệ.
- Tính nghĩa vụ sau đổi, chênh lệch nghĩa vụ, nợ và số dư có trong các nhánh giữ lại học phí khác nhau.
- Thiết kế ca nghiệm thu cho mốc thời gian, tranh suất cuối, gửi lặp và cập nhật tài chính dở dang.
- Đối soát hồ sơ đào tạo, giảm trừ nguồn, khoản đích và chứng từ thu để kết luận đạt hoặc chưa đạt.

## 1. Mục tiêu và phạm vi nghiệm thu

Trong nghiệp vụ quản lý đào tạo từ tuyển sinh đến tốt nghiệp, đổi lớp học phần có thể thay đổi cả chỗ học, nghĩa vụ học phí và số tiền người học còn phải thanh toán. Bài này thuộc phạm vi **BUSINESS_DOMAIN_EDUCATION**, tập trung vào cách nghiệm thu kết quả đổi lớp giữa hai nhóm mức thu trong chương **Biểu phí đào tạo**.

Một giao dịch chỉ được coi là đúng khi có thể trả lời đồng thời:

1. Người học đã chuyển từ lớp nào sang lớp nào, trong kỳ nào, theo lần đăng ký nào?
2. Cơ sở đào tạo nào quyết định mức thu nguồn, mức thu đích và quyền được đổi lớp?
3. Phiên bản biểu phí và chính sách đổi lớp nào đã được áp dụng?
4. Nghĩa vụ của lớp nguồn được giữ lại, giảm trừ hay thay thế ra sao?
5. Khoản phải thu mới, số dư thanh toán và quyền hoàn tiền được xác định thế nào?
6. Hồ sơ có đủ bằng chứng để giải thích lại kết quả sau này không?

Nghiệm thu không dừng ở việc màn hình hiển thị tên lớp đích. Việc chuyển đúng lớp nhưng sai nhóm thu, sửa mất nghĩa vụ cũ, hoặc tạo hai khoản thu cho một lần đổi đều là lỗi nghiệp vụ.

Các mức tiền, cơ sở và mốc thời gian trong bài là **dữ kiện giả định phục vụ học tập**, không phải quy định áp dụng chung cho cơ sở giáo dục hay quy định pháp luật hiện hành.

## 2. Xác định đúng đối tượng được đổi

| Khái niệm | Ý nghĩa trong giao dịch | Điều không được suy diễn |
|---|---|---|
| Học phần | Đơn vị học thuật trong chương trình, có mã, số tín chỉ và điều kiện học | Cùng học phần không có nghĩa mọi lớp đều có cùng giá |
| Lớp học phần | Lớp mở để tổ chức dạy một học phần trong kỳ, tại cơ sở và nhóm dịch vụ cụ thể | Đổi lớp học phần không mặc nhiên là đổi học phần |
| Kỳ đào tạo | Phạm vi tổ chức lớp, thời hạn đăng ký và các mốc áp dụng chính sách | Hai kỳ có mã lớp gần giống nhau vẫn là hai phạm vi khác nhau |
| Lần đăng ký học | Một lần người học đăng ký học phần, có liên kết lớp và lịch sử điều chỉnh | Đổi lớp trong cùng lần đăng ký không tự tạo một lần học lại |
| Lần thi | Một lần dự thi hoặc đánh giá theo quy chế học thuật | Đổi lớp không tự hủy kết quả thi hay tạo phí thi lại |
| Nhóm mức thu | Nhóm phân loại để xác định mức học phí, ví dụ chuẩn hoặc tăng cường | Nhóm mức thu không thay thế định danh lớp học phần |
| Phiên bản chính sách | Bộ quy tắc có hiệu lực và phạm vi áp dụng xác định | Không dùng một giá trị “hiện tại” để giải thích mọi giao dịch trong quá khứ |

Trong ví dụ chính, người học chuyển giữa hai lớp của **cùng học phần, cùng kỳ và cùng lần đăng ký học**. Lịch sử phải thể hiện liên kết lớp nguồn được kết thúc và lớp đích bắt đầu có hiệu lực. Dù cơ sở lưu hồ sơ bằng một bản đăng ký có lịch sử hay hai bản ghi liên kết, giao dịch không được bị hiểu thành hai lần học độc lập.

Nếu lớp đích thuộc học phần khác, kỳ khác hoặc cơ sở khác, cần xác định một nghiệp vụ khác hoặc một nhánh chính sách riêng. Không kéo dài quy tắc đổi lớp cùng học phần để xử lý ngầm các trường hợp đó.

## 3. Hồ sơ quyết định mức thu

### 3.1. Hai phần cần chụp lại tại thời điểm xét đổi

**Phần đào tạo** gồm:

- Người học, chương trình, khóa và cơ sở quản lý hồ sơ.
- Học phần, số tín chỉ tính phí, kỳ đào tạo và lần đăng ký học.
- Lớp nguồn, lớp đích, nhóm mức thu của từng lớp.
- Tình trạng lớp nguồn, điều kiện tham gia lớp đích, chỗ còn nhận và kết quả xét trùng lịch.
- Thời điểm yêu cầu, thời điểm hồ sơ hợp lệ, thời điểm phê duyệt và thời điểm chuyển có hiệu lực.

**Phần tài chính** gồm:

- Khoản phải thu gốc và phiên bản biểu phí đã dùng khi xác lập khoản đó.
- Khoản thanh toán, khoản được tài trợ hoặc giảm trừ đã được phân bổ.
- Phiên bản chính sách đổi lớp, lý do đổi và thẩm quyền phê duyệt.
- Mức thu đích và điều kiện chọn phiên bản: theo kỳ, khóa, cơ sở, ngày đăng ký hay ngày phê duyệt.
- Cách xử lý học phí nguồn, phí riêng, ưu đãi và số dư sau chuyển.
- Đồng tiền, đơn vị tính, quy tắc làm tròn và thứ tự áp dụng giảm trừ nếu có.

Chỉ lưu mã chính sách là chưa đủ nếu nội dung của mã đó có thể bị sửa tại chỗ. Hồ sơ cần nhận diện được phiên bản đã phê duyệt và giữ được căn cứ tính tiền tương ứng.

### 3.2. Gắn quy tắc với cơ sở và phiên bản

Một quy tắc có thể áp dụng tại cơ sở A nhưng không áp dụng tại cơ sở B. Ngay trong cùng cơ sở, chính sách dành cho khóa cũ có thể khác khóa mới.

Bảng quyết định cần xác định rõ:

| Câu hỏi nghiệm thu | Bằng chứng cần có |
|---|---|
| Chính sách thuộc cơ sở nào? | Mã cơ sở ban hành hoặc phạm vi được phép áp dụng |
| Áp dụng cho ai? | Chương trình, khóa, đối tượng thu hoặc điều kiện ngoại lệ |
| Có hiệu lực khi nào? | Phiên bản, khoảng hiệu lực và mốc thời gian dùng để lựa chọn |
| Nguồn được giảm bao nhiêu? | Công thức, tỷ lệ và cơ sở tính giảm |
| Đích được tính theo giá nào? | Biểu phí đích và dữ kiện xác định giá |
| Có ngoại lệ không? | Lý do, người phê duyệt và phạm vi điều chỉnh |
| Có hiệu lực hồi tố không? | Điều khoản hoặc quyết định riêng, không mặc định theo giá mới |

Trường hợp có nhiều phiên bản cùng khớp nhưng không có thứ tự ưu tiên, kết quả phải là **chưa đủ căn cứ để chốt**, không phải tự lấy phiên bản mới nhất. Trường hợp không có mức thu đích hợp lệ cũng không được thay bằng mức nguồn để hoàn tất giao dịch.

### 3.3. Kiểm chứng quyền học theo chương trình của khóa

Đối với khóa K27 trong ca mẫu, dùng **CT-KD-K27-v1**, phiên bản chương trình giả định tại CS-A, và quy định học vụ giả định **HV-CS-A-K27-v1**. Hồ sơ ghi cả hai phiên bản áp dụng cho lần xét; không lấy chương trình của khóa mới hơn để quyết định quyền học của K27. Các nhánh dưới đây là điều kiện nghiệm thu bổ sung, không tự đặt thêm mức thu.

| Điểm kiểm chứng | Bằng chứng và kết luận cần có |
|---|---|
| Điều kiện tiên quyết | Đối chiếu điều kiện của EDU203 trong CT-KD-K27-v1 với kết quả đã được công nhận tại thời điểm xét; có tiền nộp không thay được điều kiện học thuật |
| Trùng lịch | Xét toàn bộ các buổi bắt buộc của lớp đích và lịch đang có hiệu lực, loại liên kết lớp nguồn sẽ kết thúc theo đúng mốc chuyển; không chỉ so tên ca học |
| Tranh suất cuối | Tại thời điểm chốt, chỉ một yêu cầu được nhận suất cuối; yêu cầu còn lại không được báo hoàn tất hoặc tạo học phí đích chính thức |
| Danh sách chờ | Chỉ ghi chờ nếu quy định của CS-A cho phép; trạng thái chờ chưa phải quyền học lớp đích. Khi có suất, xét lại điều kiện, thời hạn và căn cứ giá theo chính sách trước khi chốt |
| Học lại | Phân biệt lần đăng ký học lại đã có với đổi lớp trong lần đó; không tạo thêm lần học lại hay áp giá học lại chỉ vì chuyển nhóm thu |
| Phúc khảo | Giữ liên kết lần thi và hồ sơ phúc khảo cũ; không tự hủy, sửa điểm hoặc sinh phí thi lại từ thao tác đổi lớp. Nếu điểm sau phúc khảo làm thay đổi điều kiện học, xét theo quyết định và hiệu lực của cơ sở |
| Công nhận tín chỉ | Dùng quyết định công nhận có hiệu lực và bảng tương đương của chương trình K27 để xét điều kiện hoặc nhu cầu học; không tự miễn khoản thu đã xác lập khi chưa có chính sách tài chính tương ứng |

## 4. Bộ dữ kiện nghiệm thu mẫu

### 4.1. Phạm vi đào tạo

| Thuộc tính | Giá trị giả định |
|---|---|
| Cơ sở áp dụng | CS-A |
| Chương trình và khóa | Cử nhân Kinh doanh, khóa K27 |
| Phiên bản chương trình áp dụng | CT-KD-K27-v1 tại CS-A; các điều kiện tham gia lớp đích trong ca chính đã được xác nhận đạt |
| Quy định học vụ áp dụng | HV-CS-A-K27-v1, dữ kiện giả định riêng của CS-A cho khóa K27 |
| Kỳ | HK1-2027 |
| Học phần | EDU203, 3 tín chỉ tính học phí |
| Người học | HV-071 |
| Lần đăng ký học | DK-071-EDU203-01 |
| Lớp nguồn | EDU203-A01, nhóm Chuẩn |
| Lớp đích | EDU203-A09, nhóm Tăng cường |
| Trạng thái ban đầu | Đang học tại lớp nguồn; chưa có lần thi phát sinh trong ca mẫu |
| Điều kiện lớp đích | Còn chỗ, không trùng lịch, được phép nhận người học này |

### 4.2. Biểu phí và chính sách

- Biểu phí **BP-CS-A-HK1-2027-v1** áp dụng cho đúng cơ sở, chương trình và khóa nêu trên.
- Nhóm Chuẩn: **650.000 VND/tín chỉ**.
- Nhóm Tăng cường: **900.000 VND/tín chỉ**.
- Không có phí đổi lớp, phụ phí thực hành, học bổng hoặc miễn giảm trong ca chính.
- Chính sách **DL-CS-A-HK1-2027-v1** chọn nhánh theo **thời điểm tiếp nhận yêu cầu hợp lệ**, với múi giờ của cơ sở là Asia/Ho_Chi_Minh.
- Yêu cầu hợp lệ trước **00:00 ngày 15/09/2027**: giảm trừ toàn bộ học phí nguồn; tính toàn bộ học phí đích.
- Từ **00:00 ngày 15/09/2027** đến trước **00:00 ngày 22/09/2027**: chỉ giảm trừ 75% học phí nguồn; 25% còn lại giữ nguyên nghĩa vụ; tính toàn bộ học phí đích.
- Từ **00:00 ngày 22/09/2027**: không chấp nhận đổi theo luồng thông thường. Ngoại lệ phải có quyết định riêng và quy tắc tài chính được phê duyệt.
- Phê duyệt sau mốc đổi không tự thay nhánh nếu yêu cầu đã hợp lệ trước mốc đó.
- Nộp thiếu hồ sơ trước mốc và bổ sung đủ sau mốc được tính theo thời điểm hồ sơ trở thành hợp lệ. Lịch sử bổ sung phải được lưu để tránh sửa lùi thời điểm.

Học phí nguồn là **3 × 650.000 = 1.950.000 VND**. Học phí đích là **3 × 900.000 = 2.700.000 VND**. Đầu ca chính, người học đã thanh toán **1.500.000 VND** cho nghĩa vụ nguồn.

Mọi ca kiểm thử phía sau đều **khởi tạo lại dữ kiện ban đầu tương ứng**, trừ khi ghi rõ là chuỗi thao tác. Không cộng kết quả của các ca độc lập.

## 5. Cách xác định kết quả tài chính mong đợi

### 5.1. Tách thay đổi nghĩa vụ khỏi số tiền còn phải trả

Trong các ca chỉ có học phí của một lần đăng ký:

- **Nghĩa vụ sau đổi = nghĩa vụ trước đổi − giảm trừ nguồn + học phí đích.**
- **Chênh lệch nghĩa vụ = học phí đích − giảm trừ nguồn.**
- **Số dư = nghĩa vụ sau đổi − giá trị thanh toán còn hiệu lực được ghi nhận cho nghĩa vụ đó.**

Nếu số dư dương, đó là khoản còn phải thanh toán. Nếu số dư âm, đó là số dư có của người học trong phạm vi hồ sơ mẫu, chưa đồng nghĩa đã chi tiền hoàn.

Các công thức trên không thay thế đối soát toàn tài khoản khi người học còn các khoản học phí, tài trợ, hoàn tiền hoặc phân bổ khác. Khi có chúng, phải chỉ rõ khoản nào được chuyển phân bổ và không đếm cùng một khoản tiền hai lần.

### 5.2. Ca chính: đổi sớm từ nhóm Chuẩn sang nhóm Tăng cường

| Thành phần | Giá trị |
|---|---:|
| Nghĩa vụ nguồn trước đổi | 1.950.000 VND |
| Giảm trừ nguồn 100% | −1.950.000 VND |
| Học phí đích | +2.700.000 VND |
| Nghĩa vụ sau đổi | 2.700.000 VND |
| Đã thanh toán còn hiệu lực | −1.500.000 VND |
| Còn phải thanh toán | **1.200.000 VND** |
| Tăng nghĩa vụ so với trước đổi | **750.000 VND** |

Trước đổi, người học còn nợ 450.000 VND. Vì vậy, số phải nộp sau đổi bằng nợ cũ 450.000 cộng phần tăng 750.000, tức 1.200.000 VND. Hiển thị “cần nộp thêm 750.000” như tổng nợ sẽ làm thiếu 450.000 VND.

Không được giữ cả khoản học phí nguồn nguyên vẹn và học phí đích, vì kết quả sai sẽ thành 4.650.000 VND nghĩa vụ cho ca đổi sớm.

### 5.3. Đổi trong giai đoạn giữ lại 25% học phí nguồn

- Giảm trừ nguồn: 1.950.000 × 75% = **1.462.500 VND**.
- Phần nguồn giữ lại: 1.950.000 − 1.462.500 = **487.500 VND**.
- Nghĩa vụ sau đổi: 487.500 + 2.700.000 = **3.187.500 VND**.
- Đã thanh toán: **1.500.000 VND**.
- Còn phải thanh toán: **1.687.500 VND**.
- Tăng nghĩa vụ: 2.700.000 − 1.462.500 = **1.237.500 VND**.

Phần giữ lại là nghĩa vụ theo chính sách đổi muộn, không phải “phí đổi lớp” mới nếu chính sách không quy định như vậy. Nhãn khoản thu phải giúp người học hiểu đúng nguồn phát sinh.

### 5.4. Đổi sớm theo chiều giảm giá

Đây là ca độc lập: lớp nguồn thuộc nhóm Tăng cường, học phí nguồn 2.700.000 VND; người học đã trả đủ 2.700.000 VND; lớp đích thuộc nhóm Chuẩn, học phí 1.950.000 VND.

Sau giảm trừ toàn bộ nguồn và ghi nhận đích:

- Nghĩa vụ mới: **1.950.000 VND**.
- Số dư có: **750.000 VND**.
- Tiền thực hoàn tại thời điểm đổi: **0 VND**, nếu chưa có nghiệp vụ hoàn tiền được phê duyệt và thực hiện.

Số dư có có thể được xử lý bằng hoàn tiền hoặc bù trừ theo chính sách áp dụng. Nghiệm thu phải kiểm tra đúng phương án được cơ sở cho phép, không mặc định tự hoàn hoặc tự cấn sang một khoản khác.

## 6. Luồng nghiệp vụ và điều kiện hoàn tất

Sơ đồ phân biệt quyết định cho phép đổi với kết quả đã hoàn tất. Nhánh chờ chỉ tồn tại khi chính sách cơ sở cho phép và chưa làm kết thúc lớp nguồn.

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu đổi lớp"] --> B["Xác định hồ sơ hợp lệ và phiên bản áp dụng"]
    B --> C{"Đạt điều kiện học và còn trong hạn?"}
    C -->|Không| D["Từ chối có lý do và giữ hồ sơ nguồn"]
    C -->|Có| E["Lập dự tính nghĩa vụ và xin phê duyệt"]
    E --> F["Kiểm chứng lại lịch học và suất tại lúc chốt"]
    F --> G{"Được nhận lớp đích?"}
    G -->|Không| H["Giữ nguồn và chờ hoặc từ chối theo chính sách"]
    H -->|Có suất và được xét lại| B
    G -->|Có| I["Ghi lịch sử lớp và điều chỉnh tài chính một lần"]
    I --> J{"Đối soát đào tạo và tài chính khớp?"}
    J -->|Không| K["Chờ xử lý dở dang có người chịu trách nhiệm"]
    K -->|Khắc phục có kiểm soát| J
    J -->|Có| L["Thông báo hoàn tất và số dư đã chốt"]
```

### 6.1. Các trạng thái có ý nghĩa nghiệp vụ

| Trạng thái | Điều đã được xác lập | Điều chưa được phép kết luận |
|---|---|---|
| Tiếp nhận | Có yêu cầu đổi và thời điểm nhận | Người học đã đủ điều kiện đổi |
| Hợp lệ | Đã đủ hồ sơ theo chính sách | Giá xem trước đã trở thành nghĩa vụ chính thức |
| Chờ phê duyệt | Có phương án lớp đích và dự tính tài chính | Lớp nguồn đã được kết thúc |
| Đã phê duyệt | Có thẩm quyền cho phép chuyển, xác định phiên bản và điều kiện | Tất cả hồ sơ đào tạo, tài chính đã cập nhật xong |
| Đang hoàn tất | Đang ghi nhận thay đổi và đối soát kết quả | Có thể thông báo “đổi thành công” như giao dịch đã khép lại |
| Hoàn tất | Đào tạo và tài chính nhất quán; có bằng chứng đối soát | Tiền hoàn đã chi nếu chỉ mới có số dư có |
| Từ chối hoặc hủy | Không thực hiện hoặc đã hủy đúng thẩm quyền | Có thể xóa lịch sử phê duyệt, điều chỉnh trước đó |

Tên trạng thái có thể khác theo hệ thống, nhưng ý nghĩa “đã phê duyệt” và “đã hoàn tất” cần phân biệt. Nếu cập nhật tài chính chưa xong, phải có trạng thái chờ xử lý được nhận diện rõ và đơn vị chịu trách nhiệm, thay vì để người học nhận hai thông báo trái nhau.

### 6.2. Điều kiện chốt giao dịch

Một giao dịch hoàn tất trong ca mẫu phải bảo đảm:

- Lớp nguồn không còn là lớp đang tham gia của lần đăng ký kể từ thời điểm chuyển.
- Lớp đích được ghi nhận đúng học phần, kỳ, cơ sở và nhóm mức thu.
- Không tạo hai lượt đăng ký hiệu lực song song cho cùng lần đổi.
- Chỗ học không bị tính hai lần; số chỗ được giải phóng và tiếp nhận phù hợp trạng thái thực tế.
- Khoản giảm trừ nguồn có liên kết đến khoản phải thu gốc.
- Khoản phải thu đích liên kết được với lần đăng ký và giao dịch đổi.
- Các khoản đã nộp không mất dấu, không bị biến thành lần nộp mới.
- Tổng nghĩa vụ và số dư khớp với kết quả được phê duyệt.
- Hồ sơ lưu được lý do đổi, người phê duyệt, phiên bản và cách tính.
- Thông báo kết quả nêu đúng số phải trả hoặc số dư có; không hứa hoàn tiền khi chưa được xác nhận.

## 7. Ma trận ca nghiệm thu trọng yếu

| Mã | Biến thể độc lập | Kết quả mong đợi |
|---|---|---|
| AC-01 | Ca chính, hồ sơ hợp lệ ngày 10/09/2027 | Nghĩa vụ 2.700.000; còn nợ 1.200.000; một lần đổi hoàn tất |
| AC-02 | Cùng ca chính nhưng chưa nộp tiền | Nghĩa vụ và nợ đều 2.700.000; không chỉ thu chênh lệch 750.000 |
| AC-03 | Nguồn Chuẩn đã nộp đủ 1.950.000, đổi sớm lên Tăng cường | Còn nợ 750.000; tiền nộp cũ được giữ dấu vết |
| AC-04 | Nguồn Tăng cường đã nộp đủ, đổi sớm xuống Chuẩn | Nghĩa vụ 1.950.000; số dư có 750.000; chưa ghi tiền hoàn nếu chưa chi |
| AC-05 | Ca chính, hồ sơ hợp lệ đúng 00:00 ngày 15/09/2027 | Áp dụng nhánh giảm 75%; nghĩa vụ 3.187.500; nợ 1.687.500 |
| AC-06 | Hồ sơ hợp lệ 23:59:59 ngày 14/09, duyệt ngày 16/09 | Dùng nhánh giảm 100%; không đổi nhánh theo ngày duyệt |
| AC-07 | Nhận hồ sơ thiếu ngày 14/09, đủ điều kiện ngày 16/09 | Dùng nhánh giảm 75%; lưu cả hai mốc và lý do chọn |
| AC-08 | Hồ sơ hợp lệ đúng 00:00 ngày 22/09, không có ngoại lệ | Từ chối đổi thông thường; không tạo nghĩa vụ đích |
| AC-09 | Lớp đích hết chỗ trước lúc chốt | Không hoàn tất chuyển; không thu chính thức theo lớp đích chưa được nhận |
| AC-10 | Lớp đích trùng lịch hoặc không đáp ứng điều kiện học | Chặn theo quy định đào tạo; không dùng thanh toán để vượt điều kiện |
| AC-11 | Đổi sang lớp thuộc cơ sở CS-B | Không dùng ngầm DL-CS-A; phải có chính sách và thẩm quyền liên cơ sở |
| AC-12 | Không tìm được mức thu đích hợp lệ | Chưa đủ căn cứ chốt; không lấy giá nguồn, giá 0 hoặc giá bất kỳ |
| AC-13 | Cùng yêu cầu hoàn tất được gửi lại | Trả về kết quả đã có; không ghi giảm hoặc tạo học phí đích lần hai |
| AC-14 | Đã phê duyệt nhưng đối soát tài chính thất bại | Không báo hoàn tất; có hồ sơ chờ xử lý và không để số dư sai được coi là cuối cùng |
| AC-15 | Chính sách đổi sang v2 trong lúc hồ sơ đang chờ | Chọn theo quy tắc chuyển tiếp đã xác định; giữ được bằng chứng phiên bản áp dụng |
| AC-16 | Lớp đích thuộc kỳ khác hoặc học phần khác | Không xử lý như đổi lớp của ca mẫu; chuyển đúng nghiệp vụ hoặc từ chối có lý do |

Với AC-15, không thể kết luận chỉ từ tên “v2”. Cơ sở phải quy định hồ sơ đang xử lý được giữ v1, xét lại theo v2 hay theo một quyết định chuyển tiếp. Nghiệm thu cần có dữ kiện chuyển tiếp rõ trước khi xác nhận kết quả.

AC-09 phải được kiểm tra tại thời điểm chốt thực tế, không chỉ tại thời điểm xem trước. Có thể giữ chỗ trong quá trình phê duyệt nếu cơ sở quy định; khi đó phải kiểm tra thêm thời hạn giữ và cách giải phóng chỗ hết hạn.

## Sản phẩm mẫu: kịch bản nghiệm thu có bằng chứng đối chiếu

Bộ nghiệm thu đầu-cuối dưới đây dùng nguyên dữ kiện mục 4 và kết quả mục 5. Ca 8.1 là đường thành công; các ca 8.2–8.4 là nhánh độc lập hoặc kiểm tra tiếp nối được ghi rõ, không cộng dồn nghĩa vụ giữa các ca độc lập.

### 8.1. Chuyển sớm thành công, đã nộp một phần

**Cho trước**

- Hồ sơ DK-071-EDU203-01 tại CS-A có học phí nguồn 1.950.000 VND.
- Có khoản nộp 1.500.000 VND được phân bổ còn hiệu lực.
- Yêu cầu đổi hợp lệ ngày 10/09/2027, đủ điều kiện đào tạo.
- Phiên bản BP-CS-A-HK1-2027-v1 và DL-CS-A-HK1-2027-v1 áp dụng.

**Khi** người có thẩm quyền phê duyệt và giao dịch được hoàn tất sang EDU203-A09.

**Thì**

1. Có lịch sử nguồn A01 sang đích A09 trong cùng lần đăng ký.
2. Học phí nguồn được giảm 1.950.000 VND, không bị xóa mất bản gốc.
3. Học phí đích 2.700.000 VND được ghi nhận đúng một lần.
4. Khoản nộp 1.500.000 VND vẫn truy nguyên được đến chứng từ thu cũ.
5. Nghĩa vụ sau đổi bằng 2.700.000 VND; còn phải trả 1.200.000 VND.
6. Hồ sơ, bảng kê của người học và báo cáo đối soát thể hiện cùng kết quả.

**Bằng chứng nghiệm thu:** mã giao dịch đổi, lịch sử lớp, căn cứ chính sách, chi tiết giảm trừ, khoản đích, liên kết thanh toán và bảng đối soát trước/sau. Một ảnh “đổi thành công” không thay thế các bằng chứng này.

### 8.2. Gửi lại yêu cầu sau khi đã thành công

**Cho trước** giao dịch của ca 8.1 đã hoàn tất.

**Khi** người dùng gửi lại cùng yêu cầu do bấm nhiều lần hoặc không nhận được phản hồi trước đó.

**Thì** nghĩa vụ vẫn là 2.700.000 VND, còn nợ vẫn 1.200.000 VND, chỉ có một bộ thay đổi tài chính hợp lệ. Hồ sơ phải nhận diện đây là yêu cầu đã xử lý, không coi nó là một lần đổi mới.

Nếu người học thực sự muốn đổi tiếp sang lớp khác, đó là yêu cầu mới với liên kết đến trạng thái hiện hành và chính sách tương ứng. Không dùng cơ chế chống lặp để chặn nhầm một giao dịch mới hợp lệ.

### 8.3. Thu tiền phát sinh trong lúc đang chờ chốt

**Cho trước** ca chính đã xem trước với tiền nộp 1.500.000 VND.

**Khi** người học nộp thêm 450.000 VND và khoản thu được xác nhận trước khi giao dịch đổi hoàn tất.

**Thì** nghĩa vụ mới vẫn là 2.700.000 VND, tổng đã nộp còn hiệu lực là 1.950.000 VND, nợ sau đổi là **750.000 VND**. Không được khóa số nợ 1.200.000 VND chỉ vì đó là kết quả xem trước.

Nếu khoản thu vẫn đang chờ xác nhận, màn hình phải phân biệt tiền đã xác nhận và tiền chờ xử lý theo chính sách của cơ sở. Không ghi nhận cùng khoản thu ở cả nguồn và đích.

### 8.4. Ngoại lệ tranh suất cuối và danh sách chờ

Biến thể độc lập của ca chính: EDU203-A09 chỉ còn một suất; HV-071 và một người học khác cùng đủ điều kiện, cùng được phê duyệt. Giả định nhánh **DL-CS-A-HK1-2027-v1** cho phép ghi danh sách chờ và giữ nguyên lớp nguồn khi chưa có suất. Nếu người học kia được nhận suất trước, hồ sơ HV-071 phải chuyển sang chờ, giữ EDU203-A01 có hiệu lực, nghĩa vụ nguồn 1.950.000 VND và tiền đã nộp 1.500.000 VND, còn nợ 450.000 VND. Không giảm nguồn hoặc tạo khoản đích 2.700.000 VND chỉ vì đã phê duyệt dự tính.

Khi suất được mở lại, đây chưa phải sự đảm bảo được đổi: phải kiểm chứng lại điều kiện, lịch và hiệu lực hồ sơ chờ. Việc có suất hoặc duyệt sau mốc không tự thay nhánh của DL-CS-A-HK1-2027-v1 vốn chọn theo thời điểm hồ sơ hợp lệ; không tự tính lại theo ngày cấp suất. Nếu cơ sở đặt thời hạn riêng cho danh sách chờ, phải có điều khoản và phiên bản cụ thể trước khi kết luận hết hiệu lực, không tự suy diễn từ mốc tính tỷ lệ giảm. Nếu chính sách không cho danh sách chờ, kết quả là không nhận lớp đích và trả lời có lý do, không tự phát sinh trạng thái chờ.

### 8.5. Phiếu kết quả hoàn chỉnh và lý do thiết kế

Phiếu kỳ vọng cho ca 8.1 có thể dùng trực tiếp để so với kết quả trên hệ thống:

| Trường nghiệm thu | Kết quả kỳ vọng phải truy nguyên được |
|---|---|
| Phạm vi | HV-071; CS-A; CT-KD-K27-v1; HV-CS-A-K27-v1; HK1-2027; EDU203; DK-071-EDU203-01 |
| Yêu cầu | Mã mẫu YC-071-EDU203-20270910-01; hồ sơ hợp lệ ngày 10/09/2027; thẩm quyền phê duyệt có bằng chứng |
| Căn cứ | BP-CS-A-HK1-2027-v1 và DL-CS-A-HK1-2027-v1; nhánh giảm 100% nguồn |
| Quyền học | Kết thúc liên kết EDU203-A01, bắt đầu EDU203-A09 tại mốc chuyển đã ghi nhận; không tạo lần đăng ký mới |
| Điều chỉnh | Khoản nguồn 1.950.000 VND được giữ lịch sử và giảm đúng 1.950.000 VND; tạo khoản đích 2.700.000 VND đúng một lần |
| Thanh toán | 1.500.000 VND còn hiệu lực, liên kết được chứng từ thu cũ và lịch sử phân bổ |
| Số dư cuối | Nghĩa vụ 2.700.000 VND; nợ 1.200.000 VND; chưa phát sinh tiền hoàn |
| Ký nhận | Đào tạo xác nhận lớp và suất; tài chính xác nhận khoản thu và số dư; chỉ khi cả hai khớp mới ghi hoàn tất |

Ba lựa chọn thiết kế cần giải thích khi ký nhận:

1. **Lưu khoản gốc và giảm trừ có liên kết thay vì ghi đè:** giúp tái dựng nghĩa vụ trước và sau đổi, phân biệt giá niêm yết với điều chỉnh cá nhân và ngăn giảm lại khoản đã giảm hết.
2. **Tách mã yêu cầu đổi khỏi mã lần đăng ký:** mã yêu cầu nhận diện gửi lặp, còn lần đăng ký giữ ý nghĩa học thuật. Đổi tiếp hợp lệ có mã yêu cầu mới nhưng không tự thành lần học lại mới.
3. **Đối soát trước thông báo hoàn tất:** giá xem trước, phê duyệt và số tiền đã nộp có thể thay đổi trong lúc chờ; chốt lại quyền học cùng số dư tránh thu cho lớp chưa được nhận hoặc thông báo số nợ cũ.

## 9. Các nhánh chính sách cần chốt trước khi nghiệm thu mở rộng

### 9.1. Ưu đãi, học bổng và miễn giảm

Không được lấy giá niêm yết trừ nhau rồi kết luận số phải thu nếu khoản nguồn có ưu đãi. Cần xác định:

- Ưu đãi đi theo người học, học phần, lần đăng ký hay nhóm lớp?
- Phần đã hưởng ở nguồn có bị thu hồi khi chuyển nhóm không?
- Tỷ lệ giữ lại tính trên giá niêm yết hay nghĩa vụ sau giảm?
- Khoản tài trợ chỉ được dùng tại nguồn có được chuyển sang đích không?
- Ưu đãi nào cần phê duyệt lại và kết quả chờ duyệt được trình bày ra sao?

Ví dụ, “giảm 10% cho nhóm Chuẩn” không tự áp dụng cho nhóm Tăng cường. Khi đề bài chưa cho chính sách tương ứng, kết quả đúng là cần bổ sung căn cứ, không tự kế thừa hoặc tự thu hồi.

### 9.2. Khoản phí ngoài học phí

Phí vật tư đã sử dụng, phí học liệu, dịch vụ riêng hoặc phí đổi lớp phải được xét từng khoản. Chính sách giảm 100% **học phí** không đủ căn cứ giảm 100% tất cả phí.

Mỗi khoản cần có căn cứ nguồn, khả năng hoàn/bù trừ, cách tính và liên kết với giao dịch. Không gộp một khoản không được hoàn vào học phí còn giữ lại để che mất bản chất.

### 9.3. Đổi lớp do cơ sở tổ chức lại

Nếu lớp nguồn bị hủy hoặc cơ sở chủ động điều chuyển, không mặc định áp dụng tỷ lệ giữ lại của người học tự xin đổi muộn. Cần nhánh chính sách theo lý do và thẩm quyền cụ thể.

Nếu cơ sở cam kết không thu chênh lệch khi điều chuyển, khoản miễn phần tăng phải có căn cứ và dấu vết riêng. Không sửa giá niêm yết của cả nhóm đích chỉ để làm số phải trả bằng 0 cho một người học.

### 9.4. Đổi nhiều lần hoặc hủy quyết định đổi

Đổi từ A sang B rồi B sang C phải dựa trên trạng thái đã chốt sau lần trước. Không tiếp tục giảm lại khoản học phí A đã giảm hết.

Nếu hủy một giao dịch đổi đã hoàn tất, cần xác định đó là sửa sai nghiệp vụ hay người học xin đổi ngược. Hai trường hợp có thể khác nhau về hiệu lực, quyền giữ chỗ và điều chỉnh học phí. Không xóa lịch sử hoặc tự khôi phục lớp cũ khi lớp đó không còn nhận học viên.

## 10. Xử lý dở dang và đối soát

Khi đào tạo đã chuyển nhưng tài chính chưa cập nhật, rủi ro là người học xuất hiện đúng lớp nhưng mang sai khoản phải thu. Khi tài chính đã cập nhật mà đào tạo chưa nhận lớp đích, rủi ro là đã phát sinh nghĩa vụ cho một chỗ học chưa được xác lập.

Nghiệm thu phải có phương án xử lý dở dang được cơ sở phê duyệt:

1. Nhận diện giao dịch chưa hoàn tất bằng mã và trạng thái cụ thể.
2. Ngăn việc coi số dư tạm thời là số dư cuối cùng.
3. Xác định đầu mối xử lý của đào tạo và tài chính.
4. Hoàn tất phần còn thiếu hoặc thực hiện điều chỉnh bù trừ có kiểm soát.
5. Giữ lịch sử thao tác, căn cứ và lý do; không xử lý bằng xóa dấu vết.
6. Đối soát lại cả lớp hiệu lực, chỗ học, khoản phải thu và thanh toán.
7. Chỉ phát thông báo thành công sau khi đạt điều kiện hoàn tất.

Phương án khắc phục không nhất thiết luôn là quay về lớp cũ. Nếu chỗ cũ đã cấp cho người khác, cần quyết định nghiệp vụ mới về bố trí học; bộ phận tài chính không thể tự quyết định lớp học thay thế chỉ để cân số.

### Bảng đối soát tối thiểu

| Nhóm đối soát | Câu hỏi bắt buộc |
|---|---|
| Đào tạo | Chỉ lớp đích có hiệu lực từ mốc chuyển? Có giữ đúng lần đăng ký? |
| Biểu phí | Đơn giá, số tín chỉ và nhóm thu khớp phiên bản áp dụng? |
| Giảm trừ | Có trỏ đúng khoản nguồn, đúng tỷ lệ và không giảm trùng? |
| Thanh toán | Tiền cũ có nguyên nguồn chứng từ, không mất hoặc đếm đôi? |
| Số dư | Nghĩa vụ trừ tiền được ghi nhận có ra đúng số nợ hoặc số dư có? |
| Hoàn tiền | Đã phân biệt đề nghị hoàn, phê duyệt hoàn và tiền thực chi? |
| Lịch sử | Tái dựng được người quyết định, lý do, phiên bản và thời điểm? |

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Báo tổng nợ ca chính là 750.000 VND | Nhầm tăng nghĩa vụ với nợ cuối, bỏ sót 450.000 VND nợ cũ | Tính nghĩa vụ mới trừ tiền đã nộp còn hiệu lực: 2.700.000 − 1.500.000 = 1.200.000 VND |
| Giữ nguyên khoản nguồn và thu cả khoản đích khi đổi sớm | Bỏ bước giảm nguồn, tạo nghĩa vụ sai 4.650.000 VND | Giữ khoản gốc để truy vết nhưng ghi giảm 1.950.000 VND có liên kết; nghĩa vụ cuối đúng 2.700.000 VND |
| Dùng ngày duyệt hoặc ngày nhận hồ sơ thiếu để chọn tỷ lệ | Chọn sai mốc DL-CS-A-HK1-2027-v1, làm sai nhánh 100% và 75% | Lưu riêng mốc nhận, mốc hợp lệ và mốc duyệt; xét nhánh bằng mốc hợp lệ trong múi giờ cơ sở |
| Lấy biểu phí mới nhất cho hồ sơ cũ | Không giữ phiên bản và quy tắc chuyển tiếp, không giải thích lại được số thu | Chốt phạm vi cơ sở, khóa, kỳ và hiệu lực; nếu nhiều phiên bản cùng khớp thì dừng chốt để làm rõ thứ tự áp dụng |
| Gọi số dư có 750.000 VND là tiền đã hoàn | Gộp giảm nghĩa vụ với dòng tiền ra, báo sai tình trạng thanh toán | Tách số dư có, đề nghị hoàn, phê duyệt hoàn và chứng từ thực chi; ca giảm giá chưa chi có tiền hoàn bằng 0 |
| Gửi lại cùng yêu cầu tạo thêm khoản đích | Không nhận diện yêu cầu đã xử lý, làm tăng nợ sai 2.700.000 VND | Tra kết quả theo mã yêu cầu, trả lại kết quả cũ và kiểm tra chỉ một bộ điều chỉnh; yêu cầu đổi tiếp dùng mã mới |
| Cho hai người cùng nhận suất cuối vì đều đã trả tiền | Dùng dự tính hoặc phê duyệt thay cho quyền học thực tế, dẫn tới quá sĩ số | Kiểm tra và xác nhận suất tại mốc chốt; người chưa có suất giữ nguồn và chỉ vào danh sách chờ nếu chính sách cho phép |
| Gọi đổi lớp là học lại hoặc tự hủy lần thi cũ | Đánh đồng lớp với lần đăng ký và lần thi, gây sai lịch sử điểm/phúc khảo hoặc thu phí thi lại sai | Giữ định danh lần đăng ký và liên kết lần thi; thay liên kết lớp theo hiệu lực, chỉ điều chỉnh điểm hoặc phí bằng nghiệp vụ có căn cứ riêng |

## Bài thực hành

Sử dụng đúng bộ dữ kiện của mục 4, trừ thay đổi nêu riêng. Mỗi bài là một ca độc lập; trình bày phép tính bằng VND và căn cứ phiên bản. Các bài đi từ tính số dư đến xử lý biên và thiết kế nghiệm thu tổng hợp.

1. Người học chưa nộp tiền, hồ sơ hợp lệ ngày 12/09/2027 và chuyển từ Chuẩn sang Tăng cường. Xác định chênh lệch nghĩa vụ và tổng nợ sau chuyển. Vì sao hai số không bằng nhau?
2. Người học đã nộp 1.500.000 VND, hồ sơ hợp lệ ngày 17/09/2027. Xác định phần giữ lại, nghĩa vụ mới và số phải thanh toán.
3. Người học đang ở nhóm Tăng cường đã nộp đủ 2.700.000 VND, xin đổi xuống Chuẩn, hồ sơ hợp lệ ngày 12/09/2027. Chưa có nghiệp vụ chi hoàn. Hãy lập kết quả gồm giảm nghĩa vụ, số dư có, tiền thực hoàn và điều kiện để được chi hoàn.
4. Hồ sơ được nhận ngày 14/09/2027 nhưng thiếu chứng từ bắt buộc; ngày 16/09/2027 mới hợp lệ. Nhân viên lấy ngày nhận đầu tiên để áp dụng giảm 100%. Hãy kết luận đạt hay không đạt, tính số nợ đúng với khoản đã nộp 1.500.000 VND và liệt kê bằng chứng cần giữ.
5. Sau khi ca chính đổi thành công, gửi lại cùng yêu cầu làm phát sinh thêm một khoản học phí đích nhưng không ghi thêm giảm nguồn. Hãy tính nghĩa vụ và nợ sai, mức chênh sai và viết tiêu chí nghiệm thu khi gửi lại yêu cầu sau khắc phục.
6. Ca độc lập: học phí nguồn Chuẩn 1.950.000 VND đã nộp đủ, học phí đích Tăng cường 2.700.000 VND, hồ sơ hợp lệ ngày 16/09/2027. Lớp đích còn một suất; một người khác cũng đủ điều kiện và cạnh tranh suất đó. Chính sách mẫu cho phép chờ và giữ nguồn khi chưa có suất, không giảm nguồn hoặc thu đích chính thức lúc chờ. Lập bảng kết quả cho ba nhánh: nhận suất và đối soát đạt; không nhận suất; nhận suất nhưng tài chính chưa đối soát xong. Với mỗi nhánh nêu lớp hiệu lực hoặc trạng thái cần kiểm tra, nghĩa vụ/nợ có thể công bố và điều kiện thông báo hoàn tất; thêm tiêu chí chống ghi trùng khi gửi lại yêu cầu.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. Giảm nguồn 1.950.000, thu đích 2.700.000 nên tăng nghĩa vụ **750.000 VND**. Vì chưa nộp gì, tổng nợ là **2.700.000 VND**; nợ nguồn 1.950.000 chưa được trả không thể biến mất chỉ vì bảng báo chênh 750.000.
2. Giảm nguồn 1.950.000 × 75% = 1.462.500; giữ lại **487.500 VND**; nghĩa vụ mới **3.187.500 VND**; còn phải thanh toán **1.687.500 VND**. Ngày 17/09 thuộc khoảng giữ lại 25%, nên không chỉ lấy chênh lệch giá niêm yết.
3. Giảm toàn bộ nguồn 2.700.000, ghi đích 1.950.000 nên giảm nghĩa vụ ròng **750.000 VND**; số dư có **750.000 VND**; tiền thực hoàn **0 VND**. Cần quyền được hoàn theo chính sách, phê duyệt và chứng từ chi để xác lập tiền đã hoàn; giảm nghĩa vụ không tự tạo một lần tiền ra.
4. Không chấp nhận. Chính sách mẫu dùng thời điểm hồ sơ hợp lệ nên ngày 16/09 thuộc nhánh giảm 75%; nghĩa vụ đúng 3.187.500, nợ **1.687.500 VND**. Giữ dấu nhận hồ sơ ngày 14/09, danh mục chứng từ thiếu, lần bổ sung ngày 16/09, phiên bản chính sách và kết quả tính; muốn áp dụng khác phải có căn cứ ngoại lệ đúng thẩm quyền, không sửa ngầm ngày.
5. Vi phạm xử lý một yêu cầu đúng một lần. Nghĩa vụ sai **5.400.000 VND**, nợ sai **3.900.000 VND**, cao hơn kết quả đúng **2.700.000 VND**. Cho trước yêu cầu đã hoàn tất hợp lệ, khi gửi lại cùng mã, thì trả lại cùng kết quả 2.700.000 nghĩa vụ và 1.200.000 nợ, một bộ điều chỉnh và một lịch sử chuyển có hiệu lực. Phần sai đã phát sinh phải được điều chỉnh có dấu vết, không xóa khoản để che lỗi.
6. Bảng kỳ vọng của bài tổng hợp:

   | Nhánh | Lớp hoặc trạng thái | Nghĩa vụ và nợ công bố | Điều kiện hoàn tất |
   |---|---|---|---|
   | Nhận suất, đối soát đạt | Nguồn kết thúc, đích có hiệu lực trong cùng lần đăng ký | Giữ nguồn 487.500 + đích 2.700.000 = 3.187.500; trừ đã nộp 1.950.000, nợ 1.237.500 VND | Quyền học, suất, điều chỉnh và phân bổ khớp thì thông báo hoàn tất |
   | Không nhận suất | Giữ nguồn, vào chờ theo chính sách đề bài | Nghĩa vụ nguồn 1.950.000; đã nộp đủ nên nợ 0; không có khoản đích chính thức | Chưa hoàn tất đổi; có suất phải xét lại điều kiện và thời hạn |
   | Đã nhận suất nhưng tài chính chưa khớp | Giao dịch đang hoàn tất/chờ xử lý; kiểm tra thực tế liên kết lớp và suất, không mặc định đã khép lại | 3.187.500 nghĩa vụ và 1.237.500 nợ chỉ là kết quả kỳ vọng nếu hoàn tất đúng dữ kiện; không công bố số tạm như số dư cuối | Phải khắc phục, đối soát lại cả đào tạo và tài chính trước thông báo |

   Khi gửi lại cùng mã yêu cầu, không tạo thêm giảm nguồn, học phí đích hoặc giữ thêm suất; trả kết quả/trạng thái hiện có. Nhánh ngày 16/09 giữ lại 25% nguồn dù người học đã nộp đủ, vì thanh toán không quyết định tỷ lệ giảm nghĩa vụ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng học phần nhưng đổi nhóm lớp có thể thay đổi học phí, còn định danh lần đăng ký không nhất thiết thay đổi?
2. Chỉ lưu mã chính sách nhưng cho phép sửa nội dung dưới cùng mã đó gây thiếu bằng chứng gì?
3. Nếu người học đã thanh toán toàn bộ dự tính cho lớp đích, khoản thanh toán có đủ để vượt điều kiện tiên quyết hoặc trùng lịch không?
4. Một quyết định công nhận tín chỉ vừa có hiệu lực khi hồ sơ đang chờ có thể làm thay đổi những kiểm tra nào? Có được tự kết luận xóa mọi khoản học phí không?
5. Hồ sơ phúc khảo của lần thi trước có mặc nhiên mất hiệu lực khi người học đổi lớp trong lần đăng ký hiện tại không?
6. Tổng tiền hiển thị đúng có đủ để ký nghiệm thu nếu không truy được khoản giảm nguồn và chứng từ thu không? Vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Học phần xác định nội dung học thuật, còn nhóm lớp có thể gắn dịch vụ và biểu phí khác nhau. Nếu chỉ đổi lớp trong cùng học phần, kỳ và lần đăng ký, cần đổi liên kết lớp có lịch sử thay vì tự tạo lần học mới.
2. Không tái dựng được quy tắc thực sự dùng lúc chốt và không kiểm tra được hồi tố hay chuyển tiếp. Cần phiên bản bất biến hoặc căn cứ nội dung được lưu cùng phạm vi, thời điểm áp dụng.
3. Không. Quyền học phải được kiểm chứng bằng chương trình của khóa, quy định học vụ và lịch thực tế; tiền nộp chỉ giải quyết nghĩa vụ thanh toán theo quy định, không cấp quyền bỏ qua điều kiện đào tạo.
4. Cần xét lại học phần tương đương, điều kiện tiên quyết, nhu cầu tiếp tục học và hiệu lực của quyết định theo chương trình áp dụng. Không tự xóa học phí, vì xử lý nghĩa vụ còn phụ thuộc quy định tài chính, thời điểm và quyết định có thẩm quyền riêng.
5. Không. Lần thi, phúc khảo và lần đăng ký có liên kết riêng; đổi liên kết lớp không tự hủy các hồ sơ đó. Kết quả sau phúc khảo chỉ ảnh hưởng xét học hoặc phí theo căn cứ và hiệu lực được cơ sở quy định.
6. Không. Cùng tổng tiền có thể che việc đếm trùng khoản thu hoặc giảm nhầm nguồn; thiếu liên kết thì không chứng minh được chỉ một giao dịch hợp lệ và không thể xử lý đổi tiếp hay đối soát sau này.

</details>

## Checklist nghiệm thu

Chỉ ký nhận khi có bằng chứng cho từng tiêu chí sau:

- [ ] Đối chiếu đúng học phần, lớp nguồn/đích, kỳ, lần đăng ký và liên kết lần thi; đổi lớp không tự tạo lần học lại hoặc hủy hồ sơ phúc khảo.
- [ ] Xác nhận CT-KD-K27-v1 và HV-CS-A-K27-v1 của CS-A được dùng để xét tiên quyết, công nhận tín chỉ và quyền tham gia lớp đích.
- [ ] Ghi đúng cơ sở, khóa, đối tượng, hiệu lực và phiên bản biểu phí/chính sách đổi, kể cả cách xử lý khi có phiên bản chuyển tiếp.
- [ ] Kiểm chứng kết quả các nhánh giá tăng, giảm, chưa nộp, nộp một phần và nộp đủ bằng phép tính cùng bằng chứng thanh toán.
- [ ] Thử đúng hai biên 00:00 ngày 15/09 và 00:00 ngày 22/09 trong múi giờ cơ sở; phân biệt ngày nhận, ngày hợp lệ và ngày duyệt.
- [ ] Đối soát khoản nguồn, giảm trừ, khoản đích, tiền nộp và số dư; từng khoản có liên kết tới giao dịch và chứng từ, không chỉ khớp tổng tiền.
- [ ] Thử tranh suất cuối và kiểm tra trùng lịch tại lúc chốt; người chưa có suất chỉ vào chờ khi được phép và không phát sinh khoản đích chính thức theo chính sách mẫu.
- [ ] Thử gửi lặp, đổi tiếp và xử lý dở dang; không thu/giảm trùng, có trạng thái chờ xử lý và người chịu trách nhiệm.
- [ ] Tách số dư có khỏi tiền đã hoàn và dự tính khỏi nghĩa vụ đã chốt; thông báo nêu đúng số nợ hoặc số dư có đã đối soát.
- [ ] Lưu đầy đủ lý do, thời điểm, thẩm quyền, phiên bản và phiếu kết quả để người học tra cứu, đào tạo và tài chính cùng xác nhận.

Giá trị cốt lõi của nghiệm thu là chứng minh **một thay đổi lớp học đã tạo ra đúng quyền học và đúng nghĩa vụ tài chính theo chính sách có căn cứ**, thay vì chỉ chứng minh thao tác đổi lớp chạy được.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cấu trúc quy định và cách công bố điều kiện, không phải căn cứ ban hành các tỷ lệ giả định của CS-A. Khi áp dụng thật phải kiểm tra văn bản còn hiệu lực và chính sách được chính cơ sở phê duyệt; không nhập quy định của trường khác vào ca mẫu.

1. **Bộ Giáo dục và Đào tạo – Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra các nội dung tổ chức đào tạo, đăng ký học tập và quy chế của cơ sở để xác định phạm vi kiểm tra quyền học khi đổi lớp. Tra cứu văn bản và văn bản sửa đổi tại [Cổng thông tin Bộ GDĐT](https://moet.gov.vn/).
2. **University of British Columbia – Vancouver Academic Calendar, phần Tuition Refunds.** Tra cách trường công bố điều kiện và mốc điều chỉnh học phí để lập ca kiểm thử ranh giới thời gian; không dùng tỷ lệ của UBC cho CS-A. Trang chính thức: [UBC Vancouver Academic Calendar](https://vancouver.calendar.ubc.ca/).
3. **University of Melbourne – Student information, phần Fees và Changing subjects.** Tra mối liên hệ giữa thay đổi đăng ký học, thời hạn chịu nghĩa vụ phí và quy trình yêu cầu hoàn để tách số dư có khỏi tiền đã hoàn. Cổng sinh viên chính thức: [University of Melbourne Students](https://students.unimelb.edu.au/).
