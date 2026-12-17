# Đối soát hồ sơ, đăng ký, lần thi, công nợ và quyết định đầu ra

> **Trọng tâm bài học:** Kiểm chứng quan hệ giữa hồ sơ, quyền học, lần thi, kết quả và khoản tài chính trước khi chốt từng quyết định đầu ra. **Nguyên tắc cốt lõi:** Chỉ đóng phần đã có chứng cứ đúng đối tượng và đúng hiệu lực; không biến một trạng thái thuận lợi thành kết luận hoàn tất cho toàn bộ chuỗi.

## Mục tiêu học tập

- Lần ngược một quyết định tới đúng sinh viên, chương trình, lần đăng ký, lần thi và chứng cứ tài chính liên quan.
- Tính và đối chiếu sức chứa, mức hoàn, trạng thái đạt và phần tín chỉ còn thiếu mà không gộp các ca độc lập.
- Phân loại sai quan hệ, sai hiệu lực, sai quyền, xử lý chưa xong và thiếu chứng cứ để chọn đúng việc cần khắc phục.
- Thiết kế phiếu chênh lệch có nguồn, người xử lý theo chức năng, tiêu chí đóng và bản kết quả thay thế truy được lịch sử.
- Viết tiêu chí nghiệm thu ngăn cấp trùng chỗ, hoàn trùng tiền, đếm sai lần thi hoặc công nhận đầu ra vượt chứng cứ.

## 1. Mục tiêu: một kết luận phải đứng vững trên cả chuỗi hồ sơ

Trong quản lý đào tạo, một màn hình “đã đạt” chưa đủ để kết luận sinh viên đã hoàn thành chương trình. Kết quả đó phải thuộc đúng sinh viên, đúng học phần, đúng lần đăng ký và lần thi; có hiệu lực theo chương trình áp dụng cho khóa; đồng thời các quyền học, nghĩa vụ tài chính và quyết định học vụ liên quan phải nhất quán.

Bài thực hành này thuộc **BUSINESS_DOMAIN_EDUCATION**, tập trung vào đối soát nghiệp vụ từ hồ sơ đào tạo đến quyết định đầu ra. Không lặp lại kỹ thuật BA cơ bản. Người học cần trả lời được:

- Hồ sơ nào cho phép sinh viên đăng ký và hồ sơ đó có hiệu lực từ lúc nào?
- Ai thực sự có chỗ học, ai chỉ đang chờ hoặc được mời nhận chỗ?
- Một kết quả điểm thuộc lần thi nào, và có bị đếm nhầm thành hai lần thi không?
- Khoản phải thu, khoản đã thu, khoản phải hoàn và khoản đã hoàn có đang bị nhập làm một?
- Chứng cứ hiện có cho phép đưa ra quyết định nào, và quyết định nào vẫn chưa được phép kết luận?

**Nguyên tắc xuyên suốt:** đối soát không phải làm cho mọi bản ghi giống nhau. Các bản ghi có thể biểu diễn những giai đoạn khác nhau của cùng quá trình. Việc cần làm là giải thích được quan hệ, thứ tự hiệu lực và những chênh lệch còn mở.

## 2. Phạm vi chính sách và bộ khóa nối hồ sơ

### 2.1. Cố định cơ sở đào tạo, chương trình và thời điểm

Toàn bộ tình huống mang mã **hoc-phan-csdl**, diễn ra tại **Trường Minh Sơn**, với bộ quy định học vụ **giả lập HV-2026.1**, kỳ **2026-1**, múi giờ **UTC+7**. Đây là dữ liệu học tập, không phải quy định chung của các trường hoặc quy định pháp luật.

Khi viết kết luận, cần giữ cùng một khung đối chiếu:

| Chiều đối chiếu | Giá trị hoặc cách sử dụng trong bài |
|---|---|
| Cơ sở đào tạo | Trường Minh Sơn |
| Phiên bản chính sách | HV-2026.1, giả lập |
| Kỳ học | 2026-1 |
| Chương trình theo khóa | SV0241 áp dụng CT2024; SV0242 áp dụng CT2025 |
| Học phần | CSDL; tách khỏi các lớp mở để giảng dạy học phần |
| Lớp học phần tranh suất | CSDL-261-01 |
| Thời gian | Mọi mốc giờ trong tình huống đều là UTC+7 |
| Phạm vi ca | A, B, C và ca học vụ riêng phải được đối soát độc lập |

HV-2026.1 không thay thế CT2024 hoặc CT2025. Chính sách quy định cách xử lý nghiệp vụ; chương trình áp dụng cho từng khóa xác định những yêu cầu học tập cần kiểm tra. Không được dùng điều kiện của SV0241 làm điều kiện mặc định của SV0242.

Mỗi kết luận cần có **thời điểm chốt đối soát**. Kết luận tại 08:55 có thể khác tại 09:01 mà không có bản ghi nào sai: một quyết định công nhận tín chỉ có thể mới bắt đầu có hiệu lực lúc 09:00.

### 2.2. Không nối hồ sơ chỉ bằng “mã sinh viên + tên môn”

| Đối tượng | Ý nghĩa khi đối soát | Nhầm lẫn cần tránh |
|---|---|---|
| Hồ sơ sinh viên | Danh tính, chương trình đang áp dụng và các quyết định liên quan | Một sinh viên chỉ có một bộ điều kiện bất biến |
| Học phần | Đơn vị kiến thức, tín chỉ và điều kiện trong chương trình | Học phần chính là một lớp cụ thể |
| Lớp học phần | Một lần mở lớp của học phần trong kỳ, có lịch và sức chứa | Hai lớp CSDL dùng chung số chỗ |
| Kỳ học | Phạm vi tổ chức đăng ký và đào tạo | Tên học phần đủ để xác định kỳ |
| Lần đăng ký | Một yêu cầu học cụ thể, có thời điểm nộp và diễn biến xử lý | Nộp lại vẫn được hưởng thời điểm của yêu cầu đã bị từ chối |
| Lời mời nhận chỗ | Quyền phản hồi có thời hạn sau khi có chỗ trống | Được mời đồng nghĩa đã xác nhận học |
| Lần thi | Một lần đánh giá kết quả gắn với đăng ký học liên quan | Mỗi lần sửa điểm hoặc mỗi lịch thi đều là một lần thi mới |
| Quyết định học vụ | Công nhận tương đương, hoãn thi, phúc khảo, rút học và các quyết định khác | Ngày nhập dữ liệu luôn là ngày có hiệu lực |
| Khoản tài chính | Nghĩa vụ thu, thanh toán, điều chỉnh hoặc hoàn tiền có tham chiếu | “Không còn nợ” đồng nghĩa tiền hoàn đã về tài khoản |

Bộ khóa nối tối thiểu nên thể hiện: cơ sở đào tạo → sinh viên → chương trình áp dụng → học phần → kỳ học → lớp học phần → lần đăng ký → lần thi hoặc khoản tài chính liên quan. Không phải mọi hồ sơ đều có đủ tất cả khóa; quyết định công nhận tín chỉ có thể nối trực tiếp vào hồ sơ học tập, không cần tạo một lần đăng ký lớp giả.

**Đối soát được** nghĩa là có thể lần ngược từ một quyết định đến chứng cứ tạo ra nó, không chỉ có một trạng thái cuối trên màn hình.

## 3. Dữ kiện và yêu cầu của bộ đối soát

### 3.1. Dữ kiện đăng ký chung

- SV0241 thuộc CT2024 và phải đạt HP101.
- SV0242 thuộc CT2025, được chấp nhận HP101 tương đương khi việc công nhận đã được duyệt và có hiệu lực.
- CSDL-261-01 có **40 chỗ**, đang có **39 đăng ký xác nhận**.
- Cả hai sinh viên không nợ trong phạm vi kiểm tra đăng ký của tình huống.
- **Mỗi ca bắt đầu lại ở 39 xác nhận. Không cộng dồn kết quả giữa các ca.**

**Ca A: tranh suất cuối và danh sách chờ**

Cả hai sinh viên đủ điều kiện, không trùng lịch. Thứ tự yêu cầu hợp lệ là 501 của SV0241, rồi 502 của SV0242. Yêu cầu 501 nhận chỗ thứ 40; yêu cầu 502 vào danh sách chờ. Lúc 10:00, 501 rút. Trường mời người đứng đầu danh sách chờ và giữ chỗ trong 30 phút. SV0242 có thể nhận trước 10:30 nếu còn đủ điều kiện.

**Ca B: công nhận tín chỉ có hiệu lực sau khi nộp**

SV0242 nộp lúc 08:55, nhưng quyết định công nhận HP101 chỉ có hiệu lực từ 09:00. Yêu cầu 08:55 không giữ chỗ và không tự vào danh sách chờ. Sinh viên được nộp lại lúc 09:01; hệ thống xét yêu cầu mới theo thời điểm nộp mới.

**Ca C: trùng lịch khi được mời**

Lúc mời SV0242, buổi thực hành của lớp dự kiến học vào thứ Ba 08:00–10:00 trùng với môn khác từ 09:00–11:00. Không xác nhận đăng ký đó. Lớp 02 học thứ Tư còn 2 chỗ; phải kiểm tra lại điều kiện và cần sinh viên đồng ý nếu chuyển.

Ca C không kế thừa số lượng hoặc các hành động phát sinh ở A hay B.

### 3.2. Dữ kiện học vụ riêng

Đây là các phép đối soát riêng, không mặc định cùng một lần đăng ký hoặc cùng một sinh viên với ca A, B, C:

1. Học phần CSDL có 3 tín chỉ, đơn giá 450.000 đồng/tín chỉ. Rút đúng hạn được hoàn 100%, tương ứng **1.350.000 đồng**; đồng thời trả chỗ và thu hồi quyền học của đăng ký đã rút.
2. Ngưỡng đạt trong tình huống là 5,0. Hoãn thi được duyệt chưa tiêu lần thi. Thi bù không đồng nghĩa thi lại.
3. Điểm 4,8 sau phúc khảo thành 5,2: kết quả chuyển thành đạt, phải cập nhật quyền học lại và điểm tích lũy.
4. Nhóm tự chọn cần 9 tín chỉ; hồ sơ hiện có 6 tín chỉ được tính, đã bao gồm phần chuyển đổi. Còn thiếu **3 tín chỉ**.

Không có dữ kiện xác nhận mọi điều kiện tốt nghiệp khác hoặc xác nhận một khoản hoàn tiền đã được ngân hàng chi trả.

### 3.3. Đầu ra cần có của bộ đối soát

Bộ đối soát của tình huống cần thể hiện:

- Bảng nối hồ sơ, lần đăng ký, lần thi, tài chính và quyết định.
- Bảng chênh lệch: điều gì mâu thuẫn, điều gì chỉ là xử lý chưa hoàn tất.
- Kết luận riêng cho A, B, C; không dùng kết quả của ca này làm đầu vào cho ca khác.
- Phiếu đối soát rút học và hoàn tiền, tách nghĩa vụ hoàn khỏi thực chi.
- Phiếu đối soát điểm sau phúc khảo và các quyền học bị ảnh hưởng.
- Kết luận về nhóm tự chọn và giới hạn của kết luận đầu ra.

Ba câu hỏi dùng để rà soát từng dòng kết quả là: **Bằng chứng nào? Có hiệu lực lúc nào? Quyết định nào thực sự được phép đưa ra?**

## 4. Cách đối soát theo chuỗi nghiệp vụ đào tạo

```mermaid
flowchart TD
    A["Chọn ca độc lập, chương trình và mốc chốt"] --> B["Nối đúng hồ sơ và quyết định nguồn"]
    B --> C{"Chứng cứ thiết yếu đủ và đúng hiệu lực?"}
    C -->|Chưa đủ| D["Giữ phần chưa xác minh, giao đầu mối bổ sung"]
    D -->|Có chứng cứ| B
    C -->|Đã đủ| E["Đối chiếu quyền học, chỗ và lần thi"]
    E --> F["Đối chiếu điểm, tích lũy và từng khoản tài chính"]
    F --> G{"Có sai quan hệ, hiệu lực hoặc quyền?"}
    G -->|Có| H["Khoanh phạm vi và sửa theo căn cứ có thẩm quyền"]
    H --> I["Đánh giá lại trên bản nguồn được chấp nhận"]
    I --> B
    G -->|Không| J{"Còn bước xử lý chưa hoàn tất?"}
    J -->|Có| K["Ghi việc mở và bằng chứng cần để đóng"]
    J -->|Không| L["Chốt từng phần đã đủ căn cứ"]
    K --> M["Phát hành phiếu có giới hạn kết luận"]
    L --> M
    M --> N["Giữ lịch sử và kiểm tra lại khi nguồn thay đổi"]
```

Sơ đồ không tự trao thẩm quyền sửa điểm, hoàn tiền hay công nhận tốt nghiệp. Khi một phần chưa đủ chứng cứ, phiếu vẫn có thể chốt các phần độc lập đã xác minh nhưng phải giữ rõ việc đang mở.

### 4.1. Lập một dòng sự kiện, không ghi đè quá khứ

Mỗi sự kiện cần lưu được đối tượng, thời điểm xảy ra, thời điểm có hiệu lực, chứng cứ và kết quả áp dụng. Nếu có độ trễ nhập liệu, giữ riêng thời điểm ghi nhận để không làm sai trình tự nghiệp vụ.

Ví dụ với ca B:

| Mốc nghiệp vụ | Hồ sơ cần kiểm tra | Kết luận tại mốc đó |
|---|---|---|
| 08:55 | Yêu cầu đăng ký và quyết định công nhận chưa có hiệu lực | Chưa đáp ứng điều kiện HP101 ở lần nộp này |
| 09:00 | Quyết định công nhận HP101 bắt đầu có hiệu lực | Từ mốc này có thể dùng quyết định khi kiểm tra điều kiện |
| 09:01 | Yêu cầu nộp lại, gắn quyết định đã có hiệu lực | Xét lại theo thời điểm 09:01 và tình trạng lớp lúc xét |

Không sửa thời điểm nộp 08:55 thành 09:01. Cũng không quay lại biến yêu cầu 08:55 thành một yêu cầu hợp lệ từ đầu. Cần bảo toàn hai lần nộp hoặc ít nhất lịch sử phân biệt được hai sự kiện, theo thiết kế hồ sơ của cơ sở đào tạo.

Tương tự, phúc khảo không xóa dấu vết 4,8; hồ sơ phải còn quan hệ giữa kết quả cũ, quyết định phúc khảo và kết quả 5,2 đang có hiệu lực.

### 4.2. Chỉ rõ nguồn chứng cứ cho từng kết luận

| Nội dung đối soát | Chứng cứ cần có | Điều không được suy ra chỉ từ một nhãn trạng thái |
|---|---|---|
| Chương trình áp dụng | Liên kết sinh viên–CT2024/CT2025 và quyết định áp dụng | Cùng khóa học hiện tại thì cùng chương trình |
| Điều kiện tiên quyết | Kết quả HP101 hoặc quyết định công nhận phù hợp, có hiệu lực | “Đã duyệt” nghĩa là dùng được ở mọi thời điểm trước đó |
| Sức chứa và thứ tự | Danh sách xác nhận, thứ tự yêu cầu hợp lệ, lịch sử cấp/thu hồi chỗ | Màn hình vừa hiện “còn chỗ” thì ai nộp cũng được chỗ |
| Danh sách chờ | Vị trí chờ, lời mời, hạn phản hồi và phản hồi thực tế | Có tên trong danh sách chờ là có quyền học |
| Trùng lịch | Lịch đầy đủ của lớp và các đăng ký liên quan | Không trùng tiết lý thuyết thì chắc chắn không trùng thực hành |
| Lần thi | Đăng ký học liên quan, loại đợt thi, phê duyệt hoãn và kết quả | Có hai lịch thi thì đã tiêu hai lần thi |
| Điểm chính thức | Quyết định phúc khảo và phiên bản điểm có hiệu lực | Điểm mới trong báo cáo đã làm mọi quyền học cập nhật |
| Tài chính | Khoản phải thu, chứng từ thu, quyết định rút và hồ sơ hoàn | Đã tạo lệnh hoàn là đã chi tiền |
| Hoàn thành chương trình | Yêu cầu chương trình và các tín chỉ được chấp nhận vào từng nhóm | Tổng tín chỉ lớn là đủ mọi nhóm bắt buộc/tự chọn |

Đối với một kết luận có nhiều điều kiện, thiếu một chứng cứ thiết yếu thì kết luận phải để mở. Không dùng dữ liệu tài chính thay cho dữ liệu học vụ hoặc ngược lại.

### 4.3. Kiểm tra các ràng buộc giữa phân hệ

Các ràng buộc dưới đây là tiêu chí đối chiếu của tình huống Minh Sơn, không phải chính sách mặc định cho trường khác.

**Hồ sơ và đăng ký**

- Lần đăng ký phải được xét theo đúng chương trình của sinh viên tại thời điểm liên quan.
- Công nhận tương đương chỉ được sử dụng khi phù hợp CT2025 và đã có hiệu lực.
- Không tự tạo chỗ hoặc vị trí chờ cho yêu cầu bị từ chối vì chưa đủ điều kiện.

**Chỗ học và quyền học**

- Số đăng ký xác nhận không vượt quá 40 ở CSDL-261-01.
- Trong thời gian một chỗ đang được giữ cho lời mời còn hiệu lực, chỗ đó không được cấp tiếp cho người khác.
- Người chờ hoặc người đang được mời chưa có quyền học như đăng ký xác nhận.
- Rút đăng ký phải làm chỗ được trả lại và quyền học của chính đăng ký đó bị thu hồi.

Có thể đối chiếu sức chứa bằng:

> Số xác nhận + số chỗ giữ bởi lời mời còn hiệu lực + số chỗ còn có thể cấp = sức chứa.

Công thức chỉ đúng khi ba nhóm không chồng lấn và cùng một thời điểm chốt. Hạn ngạch riêng, nếu có ở một cơ sở thực tế, phải được bổ sung từ chính sách đã xác minh; không tự đưa vào bài này.

**Thi và điểm**

- Số lần thi đã tiêu không được đếm bằng số lịch thi hoặc số phiên bản điểm.
- Hoãn được duyệt chưa tiêu lần thi theo dữ kiện bài.
- Phúc khảo cập nhật kết quả của lần thi đang xét, không tự sinh lần thi mới.
- Kết quả đạt phải được phản ánh ở điều kiện học lại và tính tích lũy theo quy tắc áp dụng.

**Tài chính và quyết định**

- Rút đúng hạn có thể đã hoàn tất về học vụ nhưng khoản hoàn còn đang chờ chi.
- Khoản phải hoàn và khoản đã hoàn cần được phân biệt bằng chứng từ.
- Không dùng trạng thái “không nợ” ở ca đăng ký để kết luận tất cả nghĩa vụ tài chính của một hồ sơ tốt nghiệp đã hoàn thành.

## 5. Phân tích ca đăng ký

### 5.1. Ca A: đúng thứ tự, đúng chỗ, đúng hạn mời

| Mốc | Số xác nhận | Chỗ đang giữ do mời | Hồ sơ cần thấy |
|---|---:|---:|---|
| Bắt đầu ca | 39 | 0 | Sức chứa 40, còn một chỗ có thể cấp |
| 501 được chấp nhận | 40 | 0 | SV0241 có đăng ký xác nhận cho chỗ thứ 40 |
| Xử lý 502 | 40 | 0 | SV0242 ở danh sách chờ, chưa có quyền học |
| 501 rút lúc 10:00 | 39 | 0 trước khi lập lời mời | Chỗ và quyền học của đăng ký 501 được thu hồi |
| Đã mời người chờ đầu | 39 | 1 | Lời mời SV0242 có hạn 10:30, chỗ không được cấp trùng |
| SV0242 nhận hợp lệ trước 10:30 | 40 | 0 | Giữ chỗ chuyển thành đăng ký xác nhận |

Hai dòng giữa có thể thuộc cùng một lần xử lý nghiệp vụ; bảng tách ra để giải thích sự thay đổi, không khẳng định có một khoảng trống mà người khác được chen vào nhận chỗ.

Khi đối soát, không chỉ kiểm tra tổng số vẫn là 40. Phải kiểm tra **đúng người giữ chỗ**: thứ tự hợp lệ 501 rồi 502 là dữ kiện của ca A. Không được đổi người trúng suất chỉ vì yêu cầu 502 được ghi vào báo cáo sớm hơn.

Ở bước phản hồi lời mời, phải kiểm tra lại điều kiện hiện hành. Dữ kiện “đủ điều kiện lúc xếp chờ” không bảo đảm đủ điều kiện ở mọi thời điểm sau đó. Cần xem điều kiện tiên quyết, tài chính trong phạm vi áp dụng và trùng lịch trước khi xác nhận.

Theo đề, việc nhận chỗ phải xảy ra **trước 10:30**. Phản hồi đúng 10:30 không được coi là trước hạn. Nếu không có phản hồi hợp lệ trước hạn, không được ghi SV0242 đã xác nhận. Đề không cung cấp người chờ tiếp theo, nên không tự điền tên người nhận suất sau đó.

**Sai lệch nghiêm trọng cần phát hiện:**

- Cả 501 và 502 cùng xác nhận trong khi chỉ còn một chỗ.
- SV0241 rút nhưng vẫn giữ quyền truy cập học của đăng ký đã rút.
- SV0242 đã được mời nhưng chỗ lại bị cấp cho người khác trong thời hạn giữ.
- Danh sách chờ đã cập nhật, còn bảng quyền học vẫn coi SV0242 là sinh viên đang học.
- Lời mời bị xác nhận sau hạn mà không có một quyết định ngoại lệ có căn cứ.

Không cần bịa một cơ chế ngoại lệ để hợp thức hóa lỗi cuối cùng.

### 5.2. Ca B: đối soát hiệu lực, không hồi tố ưu tiên

Kết luận cho yêu cầu 08:55 là **không đủ điều kiện tại thời điểm nộp**, do công nhận HP101 chưa có hiệu lực. Hệ quả trong ca này được đề quy định rõ:

- Không giữ chỗ.
- Không tự thêm vào danh sách chờ.
- Không tích lũy ưu tiên từ lần nộp không hợp lệ.

Đến 09:01, yêu cầu nộp lại được kiểm tra với quyết định công nhận đã có hiệu lực từ 09:00. Tuy nhiên, chỉ riêng điều đó **chưa chứng minh sẽ nhận được chỗ**. Phải xét thứ tự mới, sức chứa và các điều kiện còn lại tại thời điểm xử lý.

Trong ca B không có dữ kiện một yêu cầu cạnh tranh cụ thể đã lấy suất giữa 08:55 và 09:01. Vì vậy không được tự kết luận “chắc chắn hết chỗ” hoặc “chắc chắn được chỗ”. Kết luận chắc chắn là: yêu cầu mới được xét theo mốc 09:01, không phải 08:55.

Một bản đối soát đúng vẫn giữ được hai sự thật:

1. Lần nộp cũ bị từ chối là đúng theo hiệu lực tại 08:55.
2. Lần nộp mới có thể đáp ứng điều kiện HP101 mà không làm quyết định cũ trở thành sai.

### 5.3. Ca C: lời mời chưa đủ để xác nhận

Khoảng thứ Ba 08:00–10:00 giao với khoảng 09:00–11:00 ở đoạn **09:00–10:00**, trùng một giờ. Buổi thực hành là một phần của lịch lớp, không được bỏ qua khi xét xung đột.

Vì vậy:

- Không xác nhận SV0242 vào lớp đang trùng lịch.
- Ghi rõ nguyên nhân không xác nhận và các buổi học liên quan.
- Không coi việc được mời là bằng chứng đã vượt qua kiểm tra lịch tại thời điểm nhận chỗ.
- Không tự chuyển sang lớp 02 để làm cho báo cáo hết lỗi.

Lớp 02 học thứ Tư và còn 2 chỗ là **phương án cần kiểm tra**, chưa phải một đăng ký đã được chấp nhận. Trước khi chuyển cần đối chiếu lại: cùng học phần hoặc phương án thay thế được chấp nhận, đúng kỳ và phạm vi chương trình, đủ điều kiện tiên quyết, lịch đầy đủ không xung đột, chỗ vẫn còn tại thời điểm xác nhận và sinh viên đồng ý.

Nếu chưa có sự đồng ý, kết luận chỉ là “đề xuất chuyển lớp, chưa xác nhận”. Đề không nêu cách bảo lưu thứ tự chờ hoặc xử lý lời mời khi phát hiện trùng lịch, nên các chi tiết đó phải để mở thay vì tự gán chính sách.

## 6. Phân tích ca học vụ và tài chính

### 6.1. Rút đúng hạn: học vụ và tiền phải cùng có dấu vết

Phép tính của ca riêng:

> Học phí CSDL = 3 tín chỉ × 450.000 đồng/tín chỉ = 1.350.000 đồng.  
> Mức hoàn theo ca = 100% × 1.350.000 đồng = 1.350.000 đồng.

Đây là số tiền hoàn theo dữ kiện, không phải chứng nhận đã chi tiền. Phiếu đối soát cần tách các lớp thông tin:

| Lớp thông tin | Kết quả cần có hoặc cần kiểm chứng |
|---|---|
| Quyết định rút | Đúng lần đăng ký, đúng hạn, đúng HV-2026.1 |
| Trạng thái học | Đăng ký đã rút không còn quyền học |
| Sức chứa | Chỗ được trả về để xử lý cấp lại theo quy trình áp dụng |
| Nghĩa vụ tài chính | Khoản liên quan được điều chỉnh theo quyết định rút |
| Số tiền hoàn theo ca | 1.350.000 đồng, không gộp với hoàn của đăng ký khác |
| Thực chi | Chỉ ghi “đã hoàn” khi có chứng cứ chi trả thành công phù hợp |
| Dấu vết đối soát | Tham chiếu giữa quyết định rút, khoản điều chỉnh và chứng từ hoàn |

Một quyết định rút có thể sinh đồng thời việc điều chỉnh nghĩa vụ thu và xử lý khoản hoàn cho tiền đã thu. Không cộng hai thao tác thành mức ưu đãi gấp đôi. Chẳng hạn, không vừa coi 1.350.000 đồng điều chỉnh giảm là một khoản hoàn tiền, vừa cộng thêm 1.350.000 đồng thực chi để tuyên bố sinh viên được hoàn 2.700.000 đồng.

Nếu hệ thống đang hiện “đã rút, chờ hoàn”, cần xác định đó là một quá trình tài chính chưa xong, không tự sửa học vụ về “đang học”. Ngược lại, hoàn tiền thành công không thay thế thao tác thu hồi quyền học hoặc trả chỗ.

Các mốc thời gian xử lý hoàn, phương thức thanh toán và chứng từ thực chi không được cung cấp. Không tự đặt thời hạn hoặc khẳng định đã hoàn tiền.

### 6.2. Hoãn thi, thi bù, thi lại: đối soát bản chất thay vì tên lịch

Theo dữ kiện, hoãn được duyệt **chưa tiêu lần thi**. Khi rà soát, cần tìm quyết định hoãn gắn với lần đăng ký và lịch thi bị hoãn. Không được lấy một dòng “không dự thi” để tự kết luận đã dùng một lần thi khi đã có phê duyệt hoãn phù hợp.

Thi bù giải quyết việc dự thi thay cho đợt chưa hoàn tất theo quyết định liên quan. Thi lại là một nghiệp vụ khác, không được suy ra chỉ vì ngày thi diễn ra sau lịch đầu tiên.

| Hồ sơ quan sát | Kết luận đúng trong bài | Kết luận không có căn cứ |
|---|---|---|
| Có hoãn được duyệt, chưa thực hiện lần thi liên quan | Chưa tiêu lần thi theo dữ kiện | Đã rớt hoặc đã tiêu lần chỉ vì vắng buổi ban đầu |
| Có lịch thi bù gắn quyết định hoãn | Đối chiếu quan hệ với đợt bị hoãn | Tự tính đó là lần thi lại |
| Có sửa điểm do phúc khảo | Cập nhật kết quả của lần thi được phúc khảo | Tạo thêm một lần thi đã tiêu |
| Có yêu cầu học lại | Kiểm tra kết quả và quyền học hiện hành | Đồng nhất học lại với một lần thi lại |

Bài không cung cấp hạn mức lần thi, phí thi lại hoặc quy tắc xử lý mọi loại vắng thi. Không tự thêm các con số hay suy rộng kết luận “chưa tiêu lần thi” sang trường hợp không có hoãn được duyệt.

### 6.3. Phúc khảo 4,8 thành 5,2: cập nhật một chuỗi hệ quả

Với ngưỡng đạt **5,0** của tình huống:

- 4,8: chưa đạt.
- 5,2 sau phúc khảo: đạt.
- Hai giá trị là hai phiên bản kết quả liên quan đến cùng lần thi được phúc khảo, không phải hai kết quả độc lập để chọn giá trị cao hơn tùy ý.

Cần nối ít nhất năm điểm:

1. Đúng sinh viên, học phần và lần đăng ký.
2. Đúng lần thi, điểm cũ 4,8 và quyết định phúc khảo.
3. Điểm 5,2 đang có hiệu lực, còn dấu vết điểm cũ.
4. Trạng thái đạt được cập nhật tại hồ sơ học tập và các điều kiện liên quan.
5. Quyền học lại và điểm tích lũy được tính lại theo kết quả có hiệu lực.

“Cập nhật quyền học lại” không có nghĩa tự xóa một lần đăng ký học lại đã xác nhận ở kỳ khác. Nếu có hồ sơ như vậy, cần đưa ra chênh lệch để xử lý đúng quy định, ý chí sinh viên và hệ quả tài chính. Tình huống không xác nhận đã tồn tại đăng ký học lại nên không được tự dựng rồi hủy nó.

Không thể tính ra một con số điểm tích lũy mới chỉ từ 5,2. Còn thiếu thang quy đổi, công thức tích lũy, tập học phần được tính và các điểm còn lại. Kết luận đúng là **phải tính lại và đối soát**, không tự bịa một GPA.

Một báo cáo “điểm đã sửa nhưng sinh viên vẫn bị đánh dấu bắt buộc học lại vì chưa đạt” là chênh lệch cần xử lý. Một báo cáo “điểm 5,2 đã được nhập nhưng chưa có chứng cứ phúc khảo có hiệu lực” lại là vấn đề chứng cứ, không được giải quyết bằng cách chọn màn hình thuận tiện hơn.

### 6.4. Tín chỉ tự chọn: tránh tính chuyển đổi hai lần

Nhóm tự chọn cần 9 tín chỉ; 6 tín chỉ hiện có **đã bao gồm chuyển đổi**:

> Thiếu = 9 − 6 = 3 tín chỉ.

Không cộng phần chuyển đổi thêm một lần vào 6. Khi đối soát, phải thấy các học phần hoặc quyết định công nhận được phân bổ vào nhóm tự chọn tương ứng của chương trình, tránh một lượng tín chỉ bị tính hai lần trong chính nhóm này.

Kết luận được phép đưa ra là **nhóm tự chọn chưa đủ, còn thiếu 3 tín chỉ**. Không tự kết luận toàn bộ hồ sơ tốt nghiệp đã sẵn sàng chỉ vì một học phần CSDL đã đạt. Cũng không khẳng định mọi điều kiện đầu ra khác đều thiếu: đề chưa cung cấp chúng.

Các ca học vụ trên độc lập. Không suy rằng điểm CSDL 5,2 mặc nhiên thuộc nhóm tự chọn đang thiếu 3 tín chỉ, hoặc rằng hoàn tiền CSDL làm thiếu thêm 3 tín chỉ trong chính nhóm đó.

## 7. Sản phẩm mẫu: bộ phiếu đối soát tổng hợp Minh Sơn

### 7.1. Mẫu kết luận có thể truy vết

| Phạm vi | Kỳ vọng cần kiểm chứng | Bằng chứng cốt lõi | Kết luận hoặc việc còn mở |
|---|---|---|---|
| A, yêu cầu 501 | Nhận suất cuối trước, sau đó rút lúc 10:00 | Thứ tự hợp lệ, xác nhận, sự kiện rút | Không còn quyền học sau rút; chỗ được trả |
| A, yêu cầu 502 | Chờ, sau đó được mời giữ 30 phút | Vị trí chờ, lời mời, hạn 10:30 | Chỉ xác nhận khi nhận hợp lệ trước hạn và còn đủ điều kiện |
| B, yêu cầu 08:55 | Không đủ hiệu lực HP101 tại lúc nộp | Thời điểm nộp và hiệu lực 09:00 | Không giữ chỗ, không tự xếp chờ |
| B, yêu cầu 09:01 | Xét như lần nộp mới | Yêu cầu mới và công nhận đã có hiệu lực | Kết quả cấp chỗ còn phụ thuộc kiểm tra hiện thời |
| C, lớp đang mời | Không được xác nhận do xung đột | Hai lịch thứ Ba giao nhau 09:00–10:00 | Chưa có đăng ký hợp lệ vào lớp này |
| C, phương án lớp 02 | Kiểm tra lại và có đồng ý | Lịch thứ Tư, số chỗ hiện tại, kiểm tra điều kiện, phản hồi SV | Chưa được tự chuyển |
| Rút đúng hạn, ca riêng | Trả chỗ, thu hồi quyền, hoàn theo ca | Quyết định rút và liên kết tài chính | Số tiền hoàn 1.350.000 đồng; thực chi cần chứng cứ |
| Hoãn, ca riêng | Chưa tiêu lần thi | Quyết định hoãn phù hợp | Không đếm lịch thi bù thành thi lại |
| Phúc khảo, ca riêng | 5,2 có hiệu lực thì đạt | Quyết định và phiên bản điểm | Cập nhật quyền học lại, tính lại tích lũy |
| Nhóm tự chọn, ca riêng | Cần 9, đã có 6 kể cả chuyển đổi | Phân bổ tín chỉ theo chương trình | Thiếu 3; chưa đủ nhóm này |

Bảng này là đáp án đối chiếu nghiệp vụ, không phải xác nhận các giao dịch ngoài dữ kiện đã thực sự hoàn tất. Ví dụ, dòng A của 502 mô tả điều kiện để xác nhận chứ không khẳng định sinh viên đã phản hồi nhận chỗ.

### 7.2. Phiếu bàn giao hoàn chỉnh MS-DS-014-v1

Đây là bộ đầu ra học tập cho đúng các ca đã cho, không phải các giao dịch phát sinh nối tiếp của một sinh viên. Mã MS-DS-014-v1 chỉ nhận diện phiếu minh họa; mỗi dòng giữ mã ca riêng và mốc liên quan. Đầu vào được cố định là Trường Minh Sơn, HV-2026.1, kỳ 2026-1, UTC+7; liên kết CT2024/CT2025 giữ như mục 2. Các quyết định hoặc chứng từ chưa có trong đề được ghi là cần xác minh, không tự tạo mã văn bản có thật.

**Từ tiếp nhận đến kết quả:** chuyên viên tách ca và mốc, nối đối tượng tới nguồn, đối chiếu lần lượt các ràng buộc, phân loại phần sai hoặc chưa xong rồi lập phiếu dưới đây. Đơn vị sở hữu học vụ, khảo thí hoặc tài chính xử lý phần thuộc chức năng được cơ sở phân công; người rà soát chỉ đóng phần đã đọc lại bằng chứng, không tự thực hiện quyết định thay các đơn vị đó.

| Dòng phiếu | Kết quả bàn giao có thể kiểm tra | Căn cứ và phần còn mở |
|---|---|---|
| A, sau khi mời 502 và trước phản hồi | 501 đã rút, không còn quyền học của đăng ký đó; 502 được giữ một chỗ nhưng chưa xác nhận; 39 xác nhận + 1 giữ + 0 có thể cấp = 40 | Thứ tự hợp lệ 501→502, rút lúc 10:00, lời mời trước 10:30; chờ phản hồi và kiểm tra điều kiện hiện hành |
| B, lần nộp 08:55 | Không giữ chỗ, không tự xếp chờ | HP101 chỉ hiệu lực 09:00; giữ nguyên kết luận cũ thay vì hồi tố ưu tiên |
| B, lần nộp 09:01 | Có thể dùng công nhận HP101 khi xét; chưa kết luận cấp chỗ | Cần kết quả kiểm tra hiện thời, thứ tự yêu cầu mới và sức chứa; không lấy trạng thái của A |
| C, lớp đang mời và phương án 02 | Không xác nhận lớp trùng 09:00–10:00 thứ Ba; lớp 02 chưa được chuyển | Cần lịch đầy đủ, điều kiện hiện hành, chỗ tại lúc xử lý và đồng ý; dữ kiện hiện chỉ cho biết thứ Tư còn hai chỗ |
| Rút đúng hạn, ca học vụ riêng | Mức hoàn theo ca 1.350.000 đồng; phải trả chỗ, thu hồi quyền và đối soát khoản điều chỉnh | Chưa có chứng từ chi; không ghi đã hoàn, không cộng điều chỉnh nghĩa vụ thành khoản hoàn thứ hai |
| Hoãn, ca học vụ riêng | Hoãn đã duyệt chưa tiêu lần thi liên quan | Nối quyết định hoãn với lịch/lần đăng ký; chưa có dữ liệu để suy tổng số lần thi khác đã tiêu |
| Phúc khảo, ca học vụ riêng | 5,2 có hiệu lực thì đạt ở ngưỡng 5,0; giữ dấu vết 4,8 | Cần cập nhật hệ quả quyền học lại và tính tích lũy; chưa đủ công thức và dữ liệu cho con số GPA mới |
| Tự chọn, ca học vụ riêng | 6/9, thiếu 3 tín chỉ, đã gồm chuyển đổi | Phân bổ đúng nhóm; không suy CSDL sau phúc khảo thuộc nhóm này hoặc các điều kiện tốt nghiệp khác đã đạt |

**Biên bản đóng từng phần:** phiếu phải lưu phiên bản đầu vào được dùng, liên kết nguồn/chứng cứ, điều kỳ vọng, điều quan sát, kết luận từng dòng, đầu mối theo chức năng, việc còn mở và lần đánh giá thay thế. Chỉ đánh dấu một chênh lệch đã đóng khi điều quan sát sau xử lý khớp căn cứ và mọi đầu ra bị ảnh hưởng trong phạm vi đó đã đối soát; lịch sử kết luận cũ được giữ lại.

Ba lựa chọn thiết kế cần bảo vệ:

1. **Tách mã ca và khóa hồ sơ trước khi nối.** A, B, C cùng có SV0242 nhưng không phải một chuỗi sự kiện cộng dồn; khóa ca ngăn lấy chỗ đã trả ở A để cam kết suất tại 09:01 của B.
2. **Giữ kết quả thành phần và việc mở riêng.** Hoàn tất rút về học vụ không làm chứng từ chi xuất hiện. Cách này cho phép báo đúng phần đã hoàn tất, đồng thời không bỏ mất việc tài chính đang chờ.
3. **Lưu bản nguồn và kết luận thay thế.** Điểm 4,8 và kết quả 5,2 vẫn truy được cùng lần thi. Khi nhận căn cứ mới, lập lần đối soát mới cho đúng phần ảnh hưởng thay vì sửa quá khứ thành như thể đã biết mọi dữ kiện từ đầu.

**Nhánh ngoại lệ:** nếu 502 phản hồi đúng 10:30, phiếu mới không ghi nhận đó là phản hồi trước hạn; không tự đặt người chờ tiếp theo vì đề không có. Nếu có lệnh hoàn mà chưa có chứng từ thực chi, dòng rút giữ phần tài chính đang mở, không khôi phục quyền học để làm trạng thái đồng nhất. Nếu 5,2 được nhập nhưng gắn sang lần thi khác hoặc chưa có căn cứ có hiệu lực, dừng sử dụng nó cho hồ sơ đang xét và xác minh nguồn; không chữa bằng cách tự tạo thêm lần thi.

### 7.3. Phân loại trước khi yêu cầu sửa

**Chênh lệch dữ liệu hoặc quan hệ**

Ví dụ: điểm 5,2 bị gắn sang lần đăng ký khác; tiền hoàn tham chiếu nhầm lớp; công nhận HP101 không gắn đúng sinh viên. Phải sửa quan hệ với chứng cứ, không chữa bằng cách đổi trạng thái đầu ra.

**Chênh lệch về hiệu lực**

Ví dụ: dùng quyết định hiệu lực 09:00 để cho yêu cầu 08:55 giữ suất. Cần phục hồi trình tự và hệ quả đúng, không chỉ bổ sung một ghi chú “đã duyệt”.

**Chênh lệch về quyền**

Ví dụ: đã rút nhưng vẫn được ghi danh hoạt động học; chờ nhưng đã có quyền học; phúc khảo đạt nhưng vẫn bị áp dụng trạng thái chưa đạt. Phải đối chiếu các quyền phát sinh, không dừng ở điểm hay nhãn đăng ký.

**Chênh lệch do xử lý chưa hoàn tất**

Ví dụ: đã chấp thuận rút nhưng khoản hoàn đang chờ chi. Cần chỉ rõ bước còn mở, chứng cứ hoàn tất cần bổ sung và bộ phận nghiệp vụ xử lý; không mặc định đó là lỗi dữ liệu.

**Chênh lệch do thiếu chứng cứ**

Ví dụ: báo cáo ghi “đã hoàn” nhưng không có chứng từ; điểm mới không thấy quyết định phúc khảo. Giữ kết luận chưa xác minh cho phần tương ứng. Không thay dữ liệu gốc chỉ để báo cáo chuyển sang màu xanh.

Một phiếu chênh lệch hữu ích nên có: mã ca, đối tượng, thời điểm chốt, điều kỳ vọng, điều quan sát, chính sách áp dụng, chứng cứ, phạm vi quyền/quyết định bị ảnh hưởng, việc cần xác minh và tiêu chí đóng.

### 7.4. Đóng chênh lệch bằng kiểm chứng lại

Sau khi sửa hoặc bổ sung chứng cứ:

1. Đọc lại đúng hồ sơ đã chỉnh và mối liên kết tới quyết định.
2. Đối chiếu các hệ quả: chỗ, quyền học, lần thi, điểm tích lũy hoặc tài chính.
3. Kiểm tra việc xử lý không tạo hai quyền chỗ học hoặc hai khoản hoàn cho cùng nghiệp vụ.
4. Ghi thời điểm chốt mới và kết quả xác minh.
5. Chỉ đóng phần đã đủ bằng chứng; giữ mở phần đang chờ phản hồi, chứng từ hoặc điều kiện khác.

Nếu sửa một quan hệ sai nhưng báo cáo tích lũy chưa cập nhật, không được coi toàn bộ ca đã đóng. Ngược lại, việc hoàn tiền chưa xong không có nghĩa mọi bước học vụ của ca rút đều chưa hoàn tất.

## 8. Quyết định đầu ra: kết luận đúng mức, không vượt chứng cứ

“Quyết định đầu ra” trong bài có nhiều mức: chấp nhận đăng ký, xác nhận chỗ, hoàn tất rút, công nhận kết quả học phần, hoặc xét hoàn thành chương trình. Không gom tất cả thành một cờ “hoàn tất”.

| Quyết định | Điều kiện tối thiểu trong phạm vi bài | Giới hạn kết luận |
|---|---|---|
| Xác nhận lớp | Đúng chương trình, đủ điều kiện hiện hành, không trùng lịch, còn quyền cấp chỗ | Không chứng minh sẽ đạt học phần |
| Hoàn tất phần học vụ của rút | Quyết định rút hợp lệ, trả chỗ, thu hồi quyền liên quan | Không tự chứng minh đã hoàn tiền |
| Ghi nhận đạt sau phúc khảo | Kết quả 5,2 có hiệu lực cho đúng lần thi | Chưa đủ để tính ra điểm tích lũy nếu thiếu dữ liệu |
| Công nhận nhóm tự chọn đủ | Tín chỉ hợp lệ, được phân bổ đúng nhóm, đủ 9 | Hiện mới có 6 nên chưa thể công nhận đủ |
| Xét hoàn thành chương trình/tốt nghiệp | Phải có toàn bộ yêu cầu của chương trình và chính sách áp dụng | Bài chưa cung cấp đủ để ra quyết định cuối cùng |

Một kết luận đối soát tốt có thể viết:

> Tại thời điểm chốt, nhóm tự chọn của hồ sơ đang xét ghi nhận 6/9 tín chỉ, đã gồm chuyển đổi, còn thiếu 3. Chưa có căn cứ xác nhận nhóm này hoàn thành. Chưa đánh giá đủ các điều kiện đầu ra khác nên không đưa ra quyết định tốt nghiệp.

Không thêm khẳng định “sinh viên còn nợ học phí” vì dữ kiện này không có. Không dùng thông tin “cả hai không nợ” của ca đăng ký để chứng thực toàn bộ hồ sơ đầu ra của ca khác.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Nối các dòng bằng mã sinh viên và tên CSDL mà không có mã ca, kỳ hoặc lần đăng ký | Trộn A/B/C hoặc gắn phúc khảo vào lần thi khác, khiến kết luận đúng số nhưng sai người hoặc sai quyền | Giữ ca độc lập, chương trình, kỳ, lớp, lần đăng ký và lần thi tương ứng; thiếu khóa thì xác minh trước khi tính |
| Dùng nhãn “đã công nhận HP101” để cấp chỗ hồi tố lúc 08:55 | Bỏ qua hiệu lực 09:00 và tạo ưu tiên không có căn cứ | Giữ lần nộp 08:55 bị từ chối; xét lần nộp mới 09:01 bằng nguồn đã có hiệu lực và điều kiện hiện thời |
| Chỉ đếm đăng ký xác nhận mà bỏ chỗ đang giữ cho lời mời | Tổng xác nhận chưa vượt 40 nhưng cùng một chỗ có thể bị cấp cho hai người | Đối chiếu ba tập không chồng lấn: xác nhận, giữ còn hiệu lực và còn có thể cấp; kiểm tra chủ sở hữu từng chỗ |
| Đánh dấu “đã hoàn” từ quyết định rút hoặc lệnh hoàn | Quyền học, nghĩa vụ hoàn và thực chi thuộc các giai đoạn khác nhau; có thể báo sai hoặc hoàn trùng | Giữ mức hoàn 1.350.000 đồng theo ca, liên kết chứng từ thực chi trước khi chốt đã hoàn; không coi điều chỉnh nghĩa vụ là khoản chi thứ hai |
| Đếm lịch thi bù hoặc phiên bản điểm phúc khảo thành lần thi mới đã tiêu | Nhầm lịch tổ chức và sửa kết quả với một lần dự thi độc lập | Nối lịch bù với quyết định hoãn, giữ cùng lần thi khi sửa 4,8 thành 5,2; chỉ đếm lần tiêu theo căn cứ hợp lệ |
| Cộng chuyển đổi vào 6 tín chỉ lần nữa hoặc lấy 5,2 để tính GPA tùy ý | Số 6 đã gồm chuyển đổi; thiếu quy tắc và tập kết quả của GPA | Giữ thiếu tự chọn bằng 9 − 6 = 3, kiểm tra phân bổ nguồn; ghi nhiệm vụ tính lại tích lũy thay vì dựng con số khi thiếu dữ liệu |
| Đóng cả hồ sơ khi một màn hình đã xanh hoặc tệp mới đã gửi | Đầu ra quyền học, tích lũy hoặc chi tiền còn dùng bản cũ; chênh lệch chỉ bị che khỏi báo cáo | Đọc lại từng phần bị ảnh hưởng và căn cứ đóng; chốt phần đã đủ bằng chứng, giữ việc mở có đầu mối, lưu bản kết luận cũ |

## Bài thực hành

Bốn bài là các bộ kiểm thử đối soát độc lập tại Minh Sơn, HV-2026.1, kỳ 2026-1, UTC+7. Các sai lệch quan sát được nêu riêng để luyện phát hiện lỗi, không bổ sung chúng thành sự kiện thật của A/B/C. Không chuyển dữ kiện hoặc kết quả giữa các bài.

### Bài 1. Hai lần nộp, một quyết định có hiệu lực

Dùng đúng ca B: SV0242/CT2025, HP101 được công nhận hiệu lực từ 09:00; nộp lúc 08:55 rồi nộp lại 09:01. Bản báo cáo kiểm thử đang ghi yêu cầu 08:55 “giữ suất chờ từ lúc nộp” và dùng dấu thời gian đó khi xét yêu cầu 09:01. Chưa có dữ liệu xác nhận thứ tự yêu cầu cạnh tranh hoặc số chỗ lúc xử lý lần nộp mới.

Yêu cầu: lập hai dòng kết luận đúng với căn cứ thời gian, chỉ rõ hai chỗ phải sửa trên báo cáo và phần chưa được kết luận. Nêu chứng cứ phải đọc lại để đóng lỗi mà không xóa lần nộp cũ.

### Bài 2. Đối soát lời mời chưa có phản hồi

Dùng ca A ở thời điểm vừa mời người chờ đầu sau khi 501 rút lúc 10:00; chưa có phản hồi của 502. Dữ liệu kiểm thử trên màn hình quyền học đã cấp quyền cho 502, trong khi sổ đăng ký chỉ ghi 39 xác nhận và một chỗ giữ cho lời mời. Đến đúng 10:30 vẫn không có phản hồi hợp lệ trước hạn.

Yêu cầu: lập bảng kỳ vọng cho đăng ký, quyền học và sức chứa ở hai mốc nêu trên. Phân loại sai lệch; ghi điều không được khẳng định và điều phải xác minh trước khi cấp suất cho người khác. Không tự tạo tên người chờ tiếp theo hoặc chính sách gia hạn.

### Bài 3. Quyền rút đã đóng nhưng tài chính còn mở

Ca học vụ riêng có CSDL 3 tín chỉ, 450.000 đồng/tín chỉ; rút đúng hạn hoàn 100%. Quyết định rút hợp lệ đã được phản ánh: chỗ đã trả, quyền học đã thu hồi. Trong bộ kiểm thử độc lập này, hồ sơ đã tạo lệnh hoàn đúng số tiền nhưng chưa có chứng từ chi trả thành công; báo cáo lại ghi “đã hoàn 1.350.000 đồng”. Một thông báo tiếp nhận lệnh được gửi lại, không có giao dịch chi thứ hai.

Yêu cầu: tính mức hoàn, lập trạng thái riêng của học vụ và tài chính, nêu kết luận phải sửa và kiểm soát thông báo lặp. Viết điều kiện tối thiểu để sau này đổi sang “đã hoàn”, không đặt thời hạn chi.

### Bài 4. Thiết kế cổng chốt cho bốn hồ sơ học vụ độc lập

Thiết kế bộ nghiệm thu gồm bốn hồ sơ riêng, không coi là lịch sử của cùng sinh viên:

- HS-HOAN: có hoãn được duyệt, lịch thi bù liên quan, chưa có chứng cứ đã dự thi bù.
- HS-PK: đúng lần thi có quyết định phúc khảo đang hiệu lực đổi 4,8 thành 5,2 ở ngưỡng đạt 5,0; báo cáo quyền học lại vẫn đánh dấu bắt buộc học lại vì chưa đạt. Chưa có công thức hoặc tập điểm để tính GPA.
- HS-TC: nhóm tự chọn yêu cầu 9, hiện 6 đã gồm chuyển đổi, các điều kiện đầu ra khác chưa cung cấp.
- HS-QUYEN: nguồn phúc khảo 5,2 đang bị bản sao tổng hợp gắn sang một lần thi khác; đơn vị sở hữu chưa xác minh quan hệ của bản sao.

Yêu cầu: thiết kế phiếu kết luận cho từng hồ sơ, nguồn cần kiểm và việc phải giữ mở. Viết ít nhất bốn tiêu chí Given–When–Then tương ứng bốn lỗi dễ xảy ra; nêu quy tắc phiên bản để một lần sửa không làm thay kết luận hồ sơ độc lập khác.

<details>
<summary>Đáp án gợi ý Bài thực hành</summary>

1. **Bài 1:** tại 08:55 chưa có hiệu lực HP101 nên không giữ chỗ, không tự xếp chờ. Tại 09:01 có thể dùng quyết định đã hiệu lực nhưng phải xét lần nộp mới; chưa đủ bằng chứng để cam kết có suất hoặc chắc chắn hết chỗ. Sửa nhãn giữ suất từ 08:55 và bỏ việc kế thừa mốc ưu tiên đó cho lần mới. Để đóng, đối chiếu hai yêu cầu, hiệu lực 09:00, sổ chỗ/chờ và quyền học liên quan; giữ lịch sử yêu cầu cũ bị từ chối, xác nhận bản báo cáo mới không hồi tố.
2. **Bài 2:** ngay sau lời mời: 501 đã rút và mất quyền của đăng ký đó, 502 chưa xác nhận và chưa có quyền học; 39 xác nhận + 1 giữ + 0 có thể cấp = 40. Quyền đã cấp cho 502 là sai lệch về quyền cần xử lý theo căn cứ, không sửa sổ đăng ký thành xác nhận để làm khớp. Ở đúng 10:30, không có phản hồi trước hạn nên không ghi nhận 502 đã nhận chỗ; giữ 39 xác nhận trong phạm vi dữ kiện và không duy trì quyền giữ chỉ dựa vào lời mời cũ đã hết hạn. Việc giải phóng hoặc cấp lại phải đối soát hiệu lực lời mời, phản hồi, điều kiện hiện tại và quy trình áp dụng; đề không có người kế tiếp nên không tự chọn người nhận. Không đồng nhất “chưa có người nhận mới được xác minh” với “đã hoàn tất cấp lại”.
3. **Bài 3:** mức hoàn theo ca là 3 × 450.000 × 100% = 1.350.000 đồng. Học vụ đã hoàn tất phần rút theo dữ kiện; tài chính đang chờ chứng cứ thực chi. Sửa nhãn “đã hoàn” thành khoản hoàn đang xử lý, giữ lệnh và tham chiếu quyết định rút. Thông báo lặp cùng lệnh không tạo lệnh hoặc khoản chi mới; điều chỉnh giảm nghĩa vụ cũng không cộng vào mức hoàn để thành 2.700.000. Chỉ chốt đã hoàn khi có chứng từ chi thành công, đúng người nhận, đúng khoản, đúng mức và đã đối soát không chi trùng theo quy trình cơ sở; không suy từ một biên nhận tiếp nhận lệnh.
4. **Bài 4:** phiếu giữ HS-HOAN “chưa tiêu lần thi liên quan theo quyết định hoãn”, chờ căn cứ của lần dự thi sau; không suy tổng mọi lần thi khác bằng 0. HS-PK ghi đạt với 5,2, mở việc đồng bộ quyền học lại và tính lại tích lũy khi đủ dữ liệu, không tự hủy một đăng ký học lại không được nêu. HS-TC ghi thiếu 3 tín chỉ ở nhóm, chưa đánh giá đủ điều kiện tốt nghiệp. HS-QUYEN giữ chờ xác minh quan hệ, không dùng bản sao sai khóa để kết luận đạt cho lần thi khác. Bốn tiêu chí mẫu:
   - **Given** HS-HOAN có hoãn đã duyệt, **When** nhận thêm lịch bù nhưng chưa có kết quả dự thi, **Then** không tăng số lần thi đã tiêu chỉ từ lịch.
   - **Given** HS-PK có 5,2 có hiệu lực đúng lần thi, **When** đối soát hồ sơ, **Then** kết quả đạt và lỗi quyền học lại được nêu; không bịa GPA hoặc tạo lần thi mới.
   - **Given** HS-TC đã có 6 gồm chuyển đổi, **When** xét nhóm cần 9, **Then** thiếu 3 và không tự cộng lại tín chỉ chuyển đổi hoặc công nhận tốt nghiệp.
   - **Given** HS-QUYEN chưa xác minh quan hệ của bản sao, **When** chuẩn bị chốt, **Then** giữ phần liên quan mở, không chọn màn hình thuận lợi để xác nhận đạt.
   
   Mỗi lần đánh giá mang mã hồ sơ, bản nguồn và căn cứ; bản mới chỉ thay kết luận trong đúng phạm vi ảnh hưởng, giữ bản cũ và kiểm tra các đầu ra liên quan. Không lan một sửa chữa của HS-PK sang HS-QUYEN chỉ vì cùng hiển thị 5,2.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng mã sinh viên và học phần vẫn chưa đủ để nối kết quả thi, công nợ và quyết định?
2. Khi nào một khác biệt giữa trạng thái học vụ và tài chính không phải lỗi dữ liệu?
3. Thời điểm nộp, hiệu lực quyết định và thời điểm nhập liệu trả lời ba câu hỏi nào?
4. Vì sao số xác nhận chưa vượt sức chứa vẫn có thể che việc cấp trùng chỗ?
5. Phúc khảo thay kết quả có hiệu lực khác thế nào với phát sinh một lần thi mới?
6. Vì sao phiếu đối soát được phép kết luận “thiếu 3 tín chỉ nhóm tự chọn” nhưng chưa được kết luận toàn bộ hồ sơ tốt nghiệp?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra</summary>

1. Một người có thể có nhiều chương trình, kỳ, lớp, lần đăng ký và lần thi; A/B/C còn là các ca độc lập. Cần giữ khóa và quan hệ nguồn cụ thể, nếu không sẽ gắn đúng số điểm hoặc khoản tiền vào sai quyền/quyết định.
2. Khi các bản ghi mô tả giai đoạn khác nhau đúng quy trình: đã rút và thu hồi quyền nhưng khoản hoàn đang chờ chi là một ví dụ. Phải ghi bước đang mở và chứng cứ cần bổ sung, không làm mọi trạng thái giống nhau bằng sửa dữ liệu đúng.
3. Thời điểm nộp cho biết yêu cầu phát sinh lúc nào; hiệu lực quyết định cho biết căn cứ được áp dụng từ lúc nào; thời điểm nhập liệu cho biết hệ thống biết chứng cứ khi nào. Phân biệt ba mốc mới giải thích được vì sao 08:55 không được ưu tiên dù sau đó có công nhận hiệu lực 09:00.
4. Một lời mời còn hiệu lực đã giữ quyền nhận một chỗ dù chưa tăng số xác nhận. Bỏ phần giữ hoặc không kiểm tra chủ sở hữu có thể cấp tiếp cùng chỗ cho người khác; phải kiểm tra cả số lượng, tập quyền và cùng mốc chốt.
5. Phúc khảo thay phiên bản điểm của lần thi được xử lý, giữ quan hệ với điểm cũ và quyết định; không tự tạo một lần dự thi hoặc lần thi đã tiêu. Kết quả mới còn cần đồng bộ các quyền và phép tính liên quan theo quy tắc áp dụng.
6. Bài chỉ cung cấp yêu cầu 9 và 6 đã có của nhóm đó; phép tính thiếu 3 đủ căn cứ cho nhóm. Điều kiện tốt nghiệp khác, tập điểm và thẩm quyền cuối chưa đủ dữ kiện nên không được suy toàn bộ hồ sơ đã đạt hoặc nợ một khoản khác.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Mọi kết luận đều gắn Trường Minh Sơn, HV-2026.1 giả lập, kỳ 2026-1 và múi giờ UTC+7.
- [ ] Đã phân biệt CT2024 với CT2025 và kiểm tra hiệu lực công nhận HP101.
- [ ] Học phần, lớp học phần, kỳ học, lần đăng ký, lời mời và lần thi không bị nhập làm một.
- [ ] A, B, C đều bắt đầu lại ở 39 xác nhận; các ca học vụ riêng không bị cộng vào.
- [ ] Ca A giữ đúng thứ tự 501 rồi 502, không vượt 40 và không cấp trùng chỗ đang giữ.
- [ ] Không khẳng định 502 đã nhận chỗ khi chưa có phản hồi hợp lệ trước 10:30.
- [ ] Ca B không hồi tố ưu tiên từ 08:55; lần nộp 09:01 được xét theo thời điểm mới.
- [ ] Ca C nhận ra một giờ trùng thực hành, không tự chuyển sang lớp 02.
- [ ] Rút đúng hạn cho mức hoàn 1.350.000 đồng, kèm trả chỗ và thu hồi quyền học; chưa nhầm nghĩa vụ hoàn với thực chi.
- [ ] Hoãn được duyệt chưa tiêu lần thi; thi bù không bị ghi thành thi lại chỉ vì có lịch mới.
- [ ] Phúc khảo 4,8 thành 5,2 chuyển sang đạt, giữ dấu vết và cập nhật các hệ quả liên quan.
- [ ] Không tự tính điểm tích lũy bằng dữ liệu chưa đủ hoặc tự hủy một đăng ký học lại không được nêu.
- [ ] Nhóm tự chọn thiếu 3 tín chỉ; phần chuyển đổi không bị cộng hai lần.
- [ ] Mỗi chênh lệch có chứng cứ và tiêu chí đóng; kết luận đầu ra không vượt phạm vi dữ kiện.

**Điểm cốt lõi:** đối soát hồ sơ đào tạo phải giữ được cả lịch sử và hiệu lực hiện tại. Đúng điểm nhưng sai lần thi, đúng số tiền nhưng sai chứng từ, hoặc đúng tổng số chỗ nhưng sai người nhận vẫn là một kết luận nghiệp vụ sai.

## Tài liệu tham khảo

HV-2026.1 và toàn bộ số liệu Minh Sơn là giả lập. Các nguồn dưới đây giúp tra cứu khung đào tạo, cách diễn giải tín chỉ và dấu vết nguồn; khi áp dụng thật phải kiểm tra phạm vi, hiệu lực, điều khoản chuyển tiếp cùng quy chế cơ sở cho đúng khóa, chương trình và thời điểm. Không quy đổi trực tiếp tín chỉ trong bài sang ECTS hoặc dùng tài liệu tham khảo thay thẩm quyền chi tiền/công nhận tốt nghiệp.

1. **Bộ Giáo dục và Đào tạo, Thông tư 56/2026/TT-BGDĐT, Ban hành Quy chế đào tạo trình độ đại học.** Tra khung đào tạo để đối chiếu quy định đánh giá kết quả, công nhận và tốt nghiệp với quy chế áp dụng tại cơ sở; không suy các ngưỡng hay mốc giả lập thành quy định chung. [Hồ sơ văn bản trên Cổng Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=219044&orggroupid=4&pageid=27160).
2. **European Commission, ECTS Users’ Guide 2015.** Tra nguyên tắc minh bạch hồ sơ, tích lũy và công nhận tín chỉ để phân biệt nguồn kết quả với phần được chương trình đích chấp nhận, tránh cộng trùng. Nguồn không thay thế quy tắc điểm hoặc hoàn phí của cơ sở Việt Nam. [Hướng dẫn trên European Education Area](https://education.ec.europa.eu/document/ects-users-guide-2015).
3. **W3C, PROV-Overview, An Overview of the PROV Family of Documents.** Tra mô hình nguồn gốc dữ liệu, hoạt động và người chịu trách nhiệm để thiết kế liên kết chứng cứ, phiên bản phiếu và quan hệ kết quả thay thế; đây là định hướng truy vết, không phải quy định học vụ. [Tài liệu W3C chính thức](https://www.w3.org/TR/prov-overview/).

