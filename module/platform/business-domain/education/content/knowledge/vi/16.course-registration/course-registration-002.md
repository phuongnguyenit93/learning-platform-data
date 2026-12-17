# Phân biệt chọn lớp với phát sinh lần đăng ký

> **Trọng tâm bài học:** Xác định ranh giới giữa lựa chọn lớp, yêu cầu đang xử lý và lần đăng ký đã được cơ sở đào tạo chấp nhận. **Nguyên tắc cốt lõi:** Chỉ quyết định có hiệu lực theo đúng chương trình, khóa, cơ sở và phiên bản chính sách mới xác lập quyền sử dụng chỗ; thao tác chọn hoặc gửi lại không tự tạo thêm lần đăng ký.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, lựa chọn, yêu cầu, lần đăng ký và lần thi trong một hồ sơ đào tạo.
- Phân loại hành động nào tạo lần đăng ký mới, cập nhật lần hiện có hoặc chỉ thay đổi kế hoạch và danh sách chờ.
- Kiểm chứng tiên quyết, tín chỉ, lịch học và sức chứa tại thời điểm quyết định bằng đúng phiên bản chính sách áp dụng.
- Xử lý tranh suất cuối, gửi lại yêu cầu, chuyển lớp và hủy rồi đăng ký lại mà không tạo thừa quyền học hoặc mất lịch sử.
- Thiết lập bộ tiêu chí nghiệm thu và bằng chứng quyết định, kể cả khi có phúc khảo, công nhận tín chỉ hoặc học lại.

## 1. Vì sao cần tách hai khái niệm này?

Trong một đợt đăng ký học phần, sinh viên có thể xem lớp, đưa lớp vào kế hoạch, bỏ chọn, đổi ý rồi mới gửi yêu cầu đăng ký. Những hành động này thể hiện ý định học. Chúng chưa đủ để kết luận sinh viên có chỗ trong lớp, có nghĩa vụ học phí hoặc được đưa vào danh sách học và đánh giá.

**Chọn lớp** là xác định lớp học phần mong muốn. **Phát sinh lần đăng ký** là việc cơ sở đào tạo ghi nhận một quan hệ đăng ký có định danh, trạng thái và lịch sử giữa người học với một đợt học cụ thể, theo quy định áp dụng. Việc ghi nhận đó phải có kết quả nghiệp vụ rõ ràng.

Phân biệt này giúp trả lời đúng những câu hỏi rất thực tế:

- “Tôi đã bấm chọn, vì sao chưa có tên trong lớp?”
- “Hai sinh viên cùng chọn suất cuối, ai thực sự được nhận?”
- “Gửi lại vì mất mạng có bị tính thành hai lần đăng ký không?”
- “Hủy rồi đăng ký lại có xóa lần trước không?”
- “Học lại học phần cũ có phải chỉ đổi trạng thái bản ghi cũ không?”
- “Đăng ký học phần đã đủ điều kiện dự thi chưa?”

Mục tiêu của bài là xác định **ranh giới từ ý định đến ghi nhận nghiệp vụ**, không đi sâu vào kỹ thuật khóa dữ liệu hay thiết kế giao diện.

## 2. Các đối tượng cần phân biệt

| Đối tượng | Ý nghĩa trong nghiệp vụ đào tạo | Ví dụ |
|---|---|---|
| Học phần | Đơn vị kiến thức trong chương trình, có mã, số tín chỉ và điều kiện học | CSDL201, Cơ sở dữ liệu, 3 tín chỉ |
| Lớp học phần | Một lần tổ chức giảng dạy học phần, thuộc kỳ học cụ thể, có lịch và sức chứa | CSDL201-A thuộc HK1-2027 |
| Kỳ học | Khoảng thời gian tổ chức đào tạo; có thể chứa nhiều đợt đăng ký | HK1-2027 |
| Lựa chọn lớp | Lớp người học đang cân nhắc hoặc đưa vào kế hoạch | Sinh viên S01 chọn CSDL201-A |
| Yêu cầu đăng ký | Đề nghị được gửi để cơ sở đào tạo xử lý; có thể thành công, bị từ chối hoặc đang xử lý | Yêu cầu YC-501 |
| Lần đăng ký | Một quan hệ đăng ký được ghi nhận theo quy ước của cơ sở, có mã và vòng đời riêng | ĐK-801 của S01 vào CSDL201-A |
| Lần thi | Một lần tham gia đánh giá theo kế hoạch thi và điều kiện dự thi | LT-901 của S01 trong đợt thi cuối kỳ |

Một học phần có thể được mở thành nhiều lớp trong cùng kỳ. Cùng sinh viên có thể học lại học phần ở kỳ sau. Vì thế, chỉ lưu cặp “sinh viên + mã học phần” sẽ không thể hiện đủ lịch sử.

Ngược lại, một lần đăng ký có thể liên quan tới nhiều thành phần đánh giá hoặc những lần thi khác nhau theo quy định. Không được dùng số lần đăng ký để suy ra số lần thi.

### 2.1. Phải chốt nghĩa của “lần đăng ký”

Có cơ sở tạo hồ sơ đăng ký ngay khi tiếp nhận yêu cầu, với trạng thái “chờ kiểm tra”. Có cơ sở chỉ tạo lần đăng ký sau khi yêu cầu đã được chấp nhận. Cả hai cách đều có thể mô tả được nghiệp vụ nếu ranh giới và trạng thái được công bố rõ.

Trong bài này, dùng quy ước sau:

1. Lựa chọn nằm trong kế hoạch cá nhân, chưa phải lần đăng ký.
2. Yêu cầu đã gửi có mã theo dõi riêng.
3. **Lần đăng ký chỉ phát sinh khi cơ sở chấp nhận ghi nhận đăng ký.**
4. Lần đăng ký có hiệu lực mới được tính vào danh sách học và số chỗ đã dùng.
5. Yêu cầu bị từ chối được giữ trong lịch sử xử lý, không tính là một lần đăng ký được chấp nhận.

Nếu một hệ thống dùng hồ sơ “chờ xử lý” mang tên lần đăng ký, phải chỉ rõ hồ sơ đó **chưa có hiệu lực**, chưa chiếm chỗ và chưa phát sinh các quyền, nghĩa vụ của đăng ký có hiệu lực, trừ khi chính sách quy định khác.

Đừng để thuật ngữ trên màn hình quyết định nghĩa nghiệp vụ. Một nút tên “Đăng ký” có thể mới chỉ thêm lớp vào giỏ chọn.

## 3. Bối cảnh xuyên suốt: quy định giả lập có phiên bản

Các dữ kiện dưới đây phục vụ học tập, không mô tả quy chế của một trường thật hay quy định pháp luật hiện hành.

### 3.1. Cơ sở, chương trình và chính sách

- Cơ sở đào tạo: **Minh Hòa**, ký hiệu MH.
- Sinh viên ví dụ: S01, thuộc khóa tuyển sinh K2025.
- Chương trình áp dụng: **CT-CNTT-K2025, phiên bản 1.2**.
- Kỳ học đang đăng ký: **HK1-2027**.
- Chính sách đăng ký: **MH-ĐK-2027.1**, áp dụng cho đợt đăng ký chính thức của HK1-2027.
- Chính sách xác định kết quả dùng cho điều kiện học: **MH-KQ-2027.1**.

Chương trình K2026 có thể quy định điều kiện khác. Không lấy chương trình mới nhất của toàn trường thay cho chương trình đang áp dụng cho S01.

### 3.2. Quy tắc được dùng trong ví dụ

| Mã | Nội dung giả lập |
|---|---|
| Q1 | CSDL201 cần hoàn thành CTDL101. Kết quả được công nhận chính thức và ánh xạ hợp lệ về CTDL101 trong chương trình K2025 cũng đáp ứng điều kiện này. |
| Q2 | Mức đăng ký tối đa là 18 tín chỉ có hiệu lực trong kỳ. Ngoại lệ chỉ hợp lệ khi đã được người có thẩm quyền phê duyệt. |
| Q3 | Không chấp nhận hai lớp có buổi học giao nhau về ngày, giờ và tuần học; không chỉ so tên thứ trong tuần. |
| Q4 | Một sinh viên không được có đồng thời hai lần đăng ký có hiệu lực cho CSDL201 trong cùng kỳ, kể cả ở hai lớp khác nhau. |
| Q5 | Việc chọn lớp và vào danh sách chờ không giữ chỗ. Một đăng ký được chấp nhận mới dùng một chỗ. |
| Q6 | Khi có chỗ trống, người đứng đầu danh sách chờ đủ điều kiện được mời xác nhận trong thời hạn ghi trên lời mời. Trước khi chấp nhận vẫn kiểm tra lại điều kiện. |
| Q7 | Hủy trong giai đoạn cho phép kết thúc hiệu lực lần đăng ký cũ. Đăng ký lại sau đó là lần đăng ký mới, nếu được chấp nhận. |
| Q8 | Đổi lớp qua chức năng chuyển lớp giữ nguyên định danh lần đăng ký và lưu lịch sử lớp cũ, lớp mới. Chỉ chuyển khi có thể nhận chỗ ở lớp đích và thỏa điều kiện; nếu không, giữ nguyên lớp nguồn. |
| Q9 | Học lại sau một kết quả không đạt tạo lần đăng ký mới. Việc tính điểm, tín chỉ tích lũy và học phí học lại tuân theo chính sách tương ứng, không tự suy từ số lần bấm đăng ký. |

Chính sách thực tế có thể khác, chẳng hạn tự động nhận người chờ vào lớp, giữ chỗ tạm thời hoặc coi đổi lớp là thay thế lần đăng ký. Khi dùng bài cho một cơ sở cụ thể, phải thay các quy tắc giả lập bằng phiên bản được cơ sở đó ban hành.

## 4. Ranh giới nghiệp vụ: lúc nào lựa chọn trở thành đăng ký?

Có thể mô tả luồng chính như sau:

```mermaid
flowchart TD
    A["Xem lớp học phần"] --> B["Chọn lớp vào kế hoạch"]
    B --> C["Gửi yêu cầu có mã theo dõi"]
    C --> D{"Kiểm tra điều kiện tại thời điểm quyết định"}
    D -->|Không hợp lệ| E["Từ chối yêu cầu và nêu lý do"]
    D -->|Hợp lệ nhưng hết chỗ| F["Đề nghị vào danh sách chờ"]
    D -->|Hợp lệ và còn chỗ| G["Chấp nhận đăng ký"]
    G --> H["Ghi nhận lần đăng ký có hiệu lực và sử dụng chỗ"]
    H --> I["Trả kết quả có mã lần đăng ký"]
```

### 4.1. Khi mới chọn lớp

Sinh viên có thể chọn CSDL201-A dù:

- Chưa hoàn thành học phần tiên quyết.
- Lịch học dự kiến đang trùng với lớp khác.
- Lớp đã đầy nhưng hệ thống cho phép lưu nguyện vọng.
- Sinh viên chưa quyết định gửi yêu cầu.

Tùy sản phẩm, giao diện có thể chặn sớm hoặc cảnh báo sớm. Dù có kiểm tra trước, đó vẫn chỉ là **kết quả tại thời điểm xem hoặc chọn**. Một sinh viên khác có thể nhận chỗ trước khi S01 gửi yêu cầu.

Theo MH-ĐK-2027.1, lựa chọn không làm thay đổi sĩ số, không tạo học phí và không đưa người học vào danh sách lớp chính thức.

### 4.2. Khi đã gửi yêu cầu

Yêu cầu phải cho biết người học muốn gì:

- Đăng ký lớp nào, thuộc học phần và kỳ nào.
- Đăng ký mới, học lại, hay chuyển từ lớp đang học.
- Nếu chọn nhiều lớp, người học yêu cầu xử lý từng lớp hay cả nhóm như một gói.
- Có bằng chứng hoặc phê duyệt ngoại lệ nào cần sử dụng.

“Một gói” phải được định nghĩa rõ. Nếu chính sách cho phép thành công từng phần thì ba lớp có thể cho kết quả hai thành công, một bị từ chối. Không được trả thông báo chung “đăng ký thành công” khiến người học tưởng đã có cả ba lớp.

### 4.3. Khi cơ sở chấp nhận

Với đăng ký mới, kết quả chấp nhận phải đồng thời có ý nghĩa:

- S01 có một lần đăng ký xác định, ví dụ ĐK-801.
- ĐK-801 gắn với CSDL201-A của HK1-2027 và chương trình áp dụng cho S01.
- Trạng thái của ĐK-801 là có hiệu lực.
- Một chỗ của CSDL201-A đã được sử dụng.
- Danh sách lớp và các chức năng nhận dữ liệu sau đó có thể tra cứu cùng một kết quả này.

Đây là một quyết định nghiệp vụ thống nhất. Không thể coi đăng ký đã hoàn tất nếu đã báo thành công nhưng chưa xác định ai có quyền sử dụng chỗ.

Học phí hoặc các danh sách phục vụ giảng dạy có thể được cập nhật qua bước tiếp theo. Nếu cập nhật chậm hoặc lỗi, phải xử lý khâu đồng bộ đó, không tự tạo thêm một lần đăng ký để “làm lại”.

## 5. Ý định, yêu cầu và kết quả có vòng đời riêng

| Loại đối tượng | Trạng thái minh họa | Điều cần tránh |
|---|---|---|
| Lựa chọn lớp | Đã chọn, bỏ chọn | Dùng trạng thái “đã chọn” như bằng chứng có chỗ |
| Yêu cầu đăng ký | Đã tiếp nhận, đang xử lý, được chấp nhận, bị từ chối | Thấy yêu cầu đã tiếp nhận rồi báo đăng ký thành công |
| Mục danh sách chờ | Đang chờ, được mời, đã chuyển thành đăng ký, hết hạn, rút khỏi danh sách | Cộng toàn bộ người đang chờ vào sĩ số chính thức |
| Lần đăng ký | Có hiệu lực, đã hủy, đã rút, đã kết thúc | Xóa lịch sử hoặc dùng trạng thái lớp thay cho trạng thái đăng ký |
| Lần thi | Được lập kế hoạch, đủ điều kiện, có kết quả, hủy theo quyết định | Tự suy rằng có lần đăng ký là được dự mọi lần thi |

Các trạng thái chỉ có tính minh họa. Cơ sở phải định nghĩa khác biệt giữa “hủy”, “rút học phần” và “đã kết thúc”, bao gồm ảnh hưởng đến học phí, bảng điểm và giới hạn học tập.

**Mất kết nối không phải một trạng thái học vụ.** Nếu phản hồi chưa đến, phía sinh viên chỉ biết kết quả còn chưa rõ. Lần đăng ký trên hệ thống có thể đã được chấp nhận hoặc chưa. Cách giải quyết là tra lại kết quả, không mặc định từ chối và cũng không mặc định thành công.

### 5.1. Không biến mọi lần thao tác thành một lần học

Có ít nhất ba cách đếm khác nhau:

1. Số yêu cầu được gửi: phục vụ theo dõi xử lý, lỗi, tải và hỗ trợ.
2. Số lần đăng ký đã được chấp nhận: bao gồm cả những lần sau đó bị hủy, tùy mục đích báo cáo.
3. Số lần học được tính theo quy định học vụ: có thể loại trừ đăng ký hủy đúng hạn.

Ví dụ S01 được nhận, hủy trong thời hạn, rồi đăng ký lại:

- Có hai lần đăng ký được chấp nhận trong lịch sử theo Q7.
- Chỉ có một lần đăng ký đang có hiệu lực.
- Không được tự kết luận đây là lần học thứ hai hay phải thu phí học lại.

Cách đánh số “lần học”, “lần đăng ký” và “lần thi” phải thuộc từ điển nghiệp vụ của cơ sở, không dùng chung một bộ đếm.

## 6. Kiểm tra điều kiện vào đúng thời điểm

Một cảnh báo khi chọn lớp hữu ích cho người học, nhưng quyết định chấp nhận phải dùng dữ liệu đủ mới và đúng phạm vi.

### 6.1. Điều kiện học phần dựa trên chương trình của khóa

Đối với S01, cần xác định:

- Chương trình CT-CNTT-K2025 phiên bản 1.2 có áp dụng cho S01 không.
- CTDL101 là điều kiện tiên quyết, học trước hay song hành của CSDL201.
- Kết quả nào được xem là hoàn thành theo MH-KQ-2027.1.
- Quyết định công nhận tín chỉ hoặc tương đương đã có hiệu lực chưa.
- Có thay đổi chương trình hoặc ngoại lệ được phê duyệt riêng cho S01 không.

Không nên chỉ đọc một ô “đã từng học CTDL101”. Đã đăng ký, đã dự thi và đã hoàn thành là những sự kiện khác nhau.

**Trường hợp phúc khảo:** S01 đang có kết quả CTDL101 không đạt và đã nộp đơn phúc khảo. Theo giả định MH-KQ-2027.1, đơn đang xử lý chưa thay đổi kết quả chính thức, nên S01 chưa đáp ứng Q1. Nếu kết quả phúc khảo chính thức đổi thành đạt trước lúc xét yêu cầu mới, có thể dùng kết quả mới để xét. Yêu cầu bị từ chối trước đó không tự biến thành đăng ký thành công.

**Trường hợp công nhận tín chỉ:** S01 đã học nội dung tương đương ở cơ sở khác. Chỉ khi quyết định công nhận đã có hiệu lực và ánh xạ hợp lệ vào CTDL101 của chương trình S01, điều kiện mới được đáp ứng theo Q1. Hồ sơ xin công nhận đang chờ không đủ thay cho quyết định.

### 6.2. Trùng lịch kiểm tra trên những gì?

Giả sử lịch của hai lớp là:

| Lớp | Buổi học | Phạm vi tuần |
|---|---|---|
| CSDL201-A | Thứ Ba, 08:00–10:00 | Tuần 1–15 |
| WEB210-B | Thứ Ba, 09:00–11:00 | Tuần 8–15 |
| KNN101-C | Thứ Ba, 08:00–10:00 | Tuần 16–18 |

Theo Q3, CSDL201-A trùng WEB210-B trong tuần 8–15. CSDL201-A không trùng KNN101-C theo các dữ kiện đã cho vì không có tuần học chung.

Nếu lịch gồm nhiều buổi, buổi bù hoặc nhóm thực hành bắt buộc, phải kiểm tra toàn bộ phần lịch được chính sách yêu cầu. Đăng ký một lớp có thể kéo theo đăng ký nhóm thực hành; chọn được buổi lý thuyết chưa chứng minh rằng toàn bộ tổ hợp hợp lệ.

Lịch thi là một loại lịch riêng. Nếu cơ sở chặn đăng ký vì trùng lịch thi đã công bố, phải có quy tắc riêng xác định phạm vi và nguồn lịch. Không tự suy rằng kiểm tra trùng lịch học đã bao gồm lịch thi.

### 6.3. Các điều kiện thay đổi trong lúc chờ

Trước khi người chờ được nhận vào lớp, cần kiểm tra lại:

- Lớp còn mở, lịch và sức chứa hiện tại.
- Tín chỉ đang có hiệu lực trong kỳ.
- Các lớp khác mà sinh viên đã đăng ký.
- Điều kiện tiên quyết, tình trạng học vụ, phê duyệt liên quan.
- Thời hạn đợt đăng ký và thời hạn lời mời.

Người đủ điều kiện khi vào danh sách chờ có thể không còn đủ điều kiện sau đó. Ngược lại, một kết quả phúc khảo hoặc quyết định công nhận có thể làm thay đổi điều kiện trước khi có chỗ.

## 7. Những tình huống dễ tạo sai lần đăng ký

### 7.1. Hai người tranh suất cuối

CSDL201-A có sức chứa 40, đã có 39 lần đăng ký có hiệu lực. S01 và S02 cùng nhìn thấy “còn 1 chỗ” rồi cùng gửi yêu cầu.

Kết quả hợp lệ theo Q5:

- Chỉ một người được chấp nhận, sĩ số có hiệu lực lên 40.
- Người còn lại nhận kết quả hết chỗ, hoặc được đề nghị vào danh sách chờ.
- Người chỉ nhìn thấy hoặc chọn chỗ trước không đương nhiên có quyền ưu tiên.
- Nếu cơ sở dùng thứ tự tiếp nhận, phải định nghĩa mốc tiếp nhận và cách xử lý trường hợp đồng thời.

Quy tắc bất biến ở đây là **số đăng ký đang dùng chỗ không vượt sức chứa được phép**, không phải “mỗi người đều từng nhìn thấy một chỗ trống”.

Nếu có suất dành riêng hoặc vượt sĩ số do phê duyệt, phải xác định nhóm suất và thẩm quyền trong chính sách. Không coi việc vượt sĩ số ngoài quy định là một cách hợp thức hóa hai kết quả thành công.

### 7.2. Sinh viên gửi lại vì phản hồi bị mất

Diễn biến:

1. S01 gửi YC-501 để đăng ký CSDL201-A.
2. Cơ sở chấp nhận, tạo ĐK-801.
3. Phản hồi đến máy S01 bị gián đoạn.
4. S01 bấm gửi lại cùng yêu cầu.

Kết quả mong muốn là trả lại ĐK-801, không tạo ĐK-802 cho cùng ý định đang được gửi lại. Sĩ số vẫn chỉ tăng một chỗ và học phí không bị nhân đôi.

Cần có cách nhận diện yêu cầu gửi lại và tra cứu kết quả đã xử lý. Tuy nhiên, không thể chỉ dùng “cùng sinh viên, cùng lớp” để kết luận mọi yêu cầu về sau là trùng, vì sinh viên có thể đã hủy rồi thực sự đăng ký lại.

Ranh giới cần chốt:

- **Gửi lại cùng một yêu cầu chưa rõ kết quả:** dùng kết quả đã có.
- **Yêu cầu mới sau khi lần cũ đã hủy:** đánh giá như giao dịch mới, theo Q7.
- **Yêu cầu mới trong khi đã có đăng ký cùng học phần có hiệu lực:** từ chối trùng hoặc hướng sang chuyển lớp, theo Q4 và Q8.

### 7.3. Danh sách chờ chưa phải đăng ký có hiệu lực

Khi CSDL201-A đã đầy, S03 đồng ý vào danh sách chờ:

- Có một mục chờ gắn với S03 và lớp đích.
- Chưa có lần đăng ký có hiệu lực theo quy ước của bài.
- S03 chưa được tính vào sĩ số, chưa có quyền dự học chỉ nhờ đứng trong danh sách chờ.

Sau đó có chỗ trống. Theo Q6, S03 được mời xác nhận:

- Nếu xác nhận đúng hạn, vẫn đủ điều kiện và việc nhận chỗ thành công: tạo lần đăng ký, kết thúc mục chờ bằng kết quả đã chuyển thành đăng ký.
- Nếu không xác nhận đúng hạn: ghi nhận hết hạn và xử lý người tiếp theo theo chính sách.
- Nếu S03 vừa đăng ký một lớp trùng lịch: không được bỏ qua kiểm tra chỉ vì S03 đứng đầu danh sách.

Theo chính sách giả lập, danh sách chờ không giữ chỗ. Nếu trường muốn dành chỗ tạm cho người đang được mời, đó là một quy tắc giữ chỗ khác, phải xác định thời hạn và cách tính chỗ, không nhập nhằng với đăng ký chính thức.

### 7.4. Hủy rồi đăng ký lại khác với chuyển lớp

| Tình huống | Kết quả theo MH-ĐK-2027.1 |
|---|---|
| S01 hủy ĐK-801 ở A; sau đó gửi đăng ký B | ĐK-801 giữ lịch sử đã hủy. Nếu được nhận ở B, tạo lần mới ĐK-802. Không bảo đảm còn suất B. |
| S01 đề nghị chuyển từ A sang B | Nếu chuyển thành công, giữ ĐK-801 và thêm lịch sử chuyển lớp. |
| S01 đề nghị chuyển nhưng B hết chỗ | ĐK-801 vẫn có hiệu lực ở A. Không tự hủy A. |
| S01 chỉ bỏ chọn A trên kế hoạch cá nhân | Không tác động ĐK-801 đang có hiệu lực. Muốn hủy phải thực hiện đúng giao dịch hủy. |

Đây là lựa chọn chính sách của ví dụ, không phải quy tắc chung cho mọi trường. Một cơ sở dùng định danh mới khi đổi lớp vẫn phải liên kết lần cũ với lần thay thế, tránh báo cáo thành hai lần học độc lập.

### 7.5. Học lại ở kỳ sau

S01 có ĐK-700 học CSDL201 ở HK2-2026, kết quả không đạt. Đến HK1-2027, S01 đăng ký CSDL201-A và được nhận:

- Tạo ĐK-801 thuộc kỳ mới, đánh dấu mục đích học lại theo chính sách.
- Không đổi lớp hoặc kỳ học trên ĐK-700 để biến lịch sử cũ thành lần học mới.
- Khi xét tín chỉ tích lũy, không cộng 3 tín chỉ của cùng học phần hai lần chỉ vì có hai lần đăng ký.
- Không xóa điểm cũ; cách chọn điểm sử dụng và hiển thị các lần học phải theo quy định kết quả.
- Lần thi lại thuộc lần đăng ký cũ, nếu chính sách cho phép, không đương nhiên là một lần học lại.

Nếu S01 đã được công nhận đủ học phần trước khi đăng ký, cần xác định cơ sở có cho học cải thiện hay không. Không tự gán mọi đăng ký sau lần đầu là học lại do không đạt.

## 8. Một lần đăng ký cần để lại bằng chứng gì?

Không cần định sẵn cấu trúc cơ sở dữ liệu để xác định các dữ kiện nghiệp vụ tối thiểu.

| Nhóm thông tin | Cần trả lời được |
|---|---|
| Định danh | Lần đăng ký nào? Yêu cầu nào dẫn tới lần đăng ký này? |
| Người học | Ai đăng ký, thuộc cơ sở, chương trình, khóa nào tại thời điểm xử lý? |
| Đợt học | Học phần nào, lớp nào, kỳ nào? Có nhóm thực hành đi kèm không? |
| Mục đích | Học lần đầu, học lại, học cải thiện hay chuyển lớp theo định nghĩa của cơ sở? |
| Quyết định | Được chấp nhận khi nào, do cơ chế hoặc người có thẩm quyền nào? |
| Căn cứ | Phiên bản chương trình, chính sách và kết quả học tập nào được dùng? |
| Vòng đời | Đang có hiệu lực, đã hủy hay đã kết thúc? Mỗi thay đổi có lý do gì? |
| Liên kết lịch sử | Có lần đăng ký trước, lần thay thế, mục danh sách chờ hoặc quyết định ngoại lệ liên quan không? |

Cần lưu được căn cứ đủ để giải thích quyết định trong tương lai. Chỉ lưu mã chương trình nhưng không biết phiên bản áp dụng sẽ gây khó khi chương trình đã thay đổi.

Không cần sao chép toàn bộ hồ sơ người học vào mỗi lần đăng ký. Mục tiêu là truy vết được quyết định đúng thời điểm, đồng thời giới hạn dữ liệu cá nhân cho người có nhu cầu nghiệp vụ phù hợp.

### 8.1. Mối liên hệ với học phí

Theo ví dụ, chọn lớp và chờ lớp chưa tạo học phí đăng ký. Khi đăng ký có hiệu lực, khâu tài chính có thể lập khoản phải thu theo chính sách học phí của cơ sở.

Cần phân biệt:

- Lần đăng ký: người học đã được nhận học gì.
- Khoản phải thu: phải thanh toán bao nhiêu, căn cứ phiên bản biểu phí nào.
- Giao dịch thanh toán: đã trả bao nhiêu, qua phương thức nào.
- Điều chỉnh hoặc hoàn phí: phát sinh do hủy, rút hay quyết định khác.

Hủy đăng ký không mặc nhiên xóa khoản thu hoặc hoàn toàn bộ tiền. Rút sau hạn cũng không giống hủy đúng hạn. Các kết quả tài chính phải được gắn với chính sách phí và thời điểm có hiệu lực của giao dịch liên quan.

### 8.2. Mối liên hệ với thi và điểm

Có lần đăng ký có hiệu lực chưa chứng minh người học được dự thi cuối kỳ. Cơ sở có thể còn xét chuyên cần, bài tập bắt buộc hoặc nghĩa vụ khác theo chính sách cụ thể.

Phúc khảo làm thay đổi kết quả của một lần đánh giá theo quyết định được ban hành. Nó không tự tạo lần đăng ký mới. Nếu kết quả sau phúc khảo ảnh hưởng tiên quyết của học phần tiếp theo, cần cập nhật việc xét điều kiện theo mốc và quy định áp dụng, không sửa ngược lịch sử quyết định mà không có dấu vết.

## 9. Bảng quyết định để phân loại các hành động

Bảng dùng đúng quy ước và chính sách giả lập ở trên.

| Hành động hoặc kết quả | Có phát sinh lần đăng ký mới? | Có dùng chỗ? | Cần giữ bằng chứng nào? |
|---|---|---|---|
| Xem lịch, xem số chỗ còn | Không | Không | Không phải bằng chứng đăng ký |
| Chọn lớp vào kế hoạch | Không | Không | Lựa chọn, nếu người học muốn lưu |
| Gửi yêu cầu nhưng chưa có kết quả | Chưa thể kết luận | Chưa thể kết luận từ màn hình người học | Mã yêu cầu và kết quả tra cứu |
| Yêu cầu bị từ chối vì thiếu tiên quyết | Không | Không | Lý do từ chối và căn cứ tại lúc xét |
| Được chấp nhận vào lớp còn chỗ | Có | Có | Mã lần đăng ký và quyết định chấp nhận |
| Gửi lại YC-501 đã thành công | Không tạo thêm | Không tăng thêm | Kết quả ĐK-801 của YC-501 |
| Đồng ý vào danh sách chờ | Không | Không | Mục chờ, thứ tự và trạng thái |
| Xác nhận lời mời chờ, được nhận hợp lệ | Có | Có | Liên kết mục chờ với lần đăng ký |
| Chuyển lớp thành công theo Q8 | Không | Chuyển chỗ từ nguồn sang đích | Lịch sử chuyển lớp của cùng lần đăng ký |
| Hủy đăng ký | Không | Giải phóng chỗ nếu lớp còn quản lý suất | Quyết định hủy và thời điểm kết thúc hiệu lực |
| Đăng ký lại sau hủy, được chấp nhận | Có | Có | Liên kết lịch sử, yêu cầu mới |
| Được công nhận tín chỉ | Không tự tạo đăng ký lớp | Không | Quyết định công nhận, ánh xạ chương trình |
| Có kết quả phúc khảo | Không | Không thay đổi chỗ chỉ do sự kiện này | Quyết định điều chỉnh kết quả |
| Đăng ký dự một lần thi lại | Không tự tạo lần đăng ký học phần | Theo kế hoạch thi, không phải suất lớp học | Hồ sơ lần thi theo quy định thi |

Hàng “chưa có kết quả” mô tả sự thiếu thông tin ở phía người học. Nếu hệ thống đã chấp nhận nhưng chưa trả phản hồi, lần đăng ký và chỗ thực tế đã tồn tại. Khi hỗ trợ, phải tra nguồn kết quả chính thức.

## Ví dụ hoàn chỉnh: từ chọn lớp đến xác nhận một lần đăng ký

### Đầu vào và diễn biến

Đây là một ca độc lập trong bối cảnh mục 3. S01 thuộc cơ sở MH, khóa K2025, chương trình CT-CNTT-K2025 phiên bản 1.2; xét theo MH-ĐK-2027.1 và MH-KQ-2027.1. S01 đã hoàn thành CTDL101 bằng kết quả chính thức, chưa từng học hoặc được công nhận CSDL201, chưa có đăng ký CSDL201 trong HK1-2027, đang có 12 tín chỉ có hiệu lực. CSDL201-A có 3 tín chỉ, không trùng lịch với các lớp đang học, sức chứa 40 và đã dùng 39 chỗ. Đợt đăng ký còn mở, không cần ngoại lệ.

1. S01 lưu CSDL201-A vào kế hoạch. Số chỗ dùng vẫn là 39, chưa có lần đăng ký.
2. S01 gửi YC-501. Thông báo tiếp nhận chỉ xác nhận mã theo dõi, chưa hứa có chỗ.
3. Tại lúc quyết định, cơ sở kiểm tra lại Q1–Q5 và phạm vi chính sách. Nếu suất còn, chấp nhận YC-501, tạo ĐK-801 có hiệu lực và ghi nhận dùng chỗ thứ 40 như một kết quả thống nhất.
4. Phản hồi bị mất. S01 tra cứu hoặc gửi lại **cùng YC-501**, nhận lại kết quả ĐK-801; không tăng sĩ số hoặc nghĩa vụ đăng ký lần nữa.
5. Danh sách lớp nhận ĐK-801 làm nguồn quyền học. Khâu tài chính xử lý theo chính sách phí riêng, còn lần thi và điều kiện dự thi chưa được suy ra từ kết quả đăng ký.

### Sản phẩm đầu ra: phiếu kết quả và bộ tiêu chí chấp nhận

| Trường trên phiếu kết quả | Giá trị hoàn chỉnh của ca thành công |
|---|---|
| Người học và phạm vi | S01; MH; K2025; CT-CNTT-K2025 phiên bản 1.2 |
| Yêu cầu / quyết định | YC-501; được chấp nhận trong đợt đăng ký còn mở của HK1-2027 |
| Đối tượng học | CSDL201; CSDL201-A; HK1-2027; 3 tín chỉ |
| Lần đăng ký | ĐK-801; có hiệu lực; học lần đầu trong ca giả lập này |
| Căn cứ | MH-ĐK-2027.1; MH-KQ-2027.1; CTDL101 hoàn thành chính thức; không trùng lịch; không trùng đăng ký |
| Tác động đã xác nhận | Tín chỉ có hiệu lực: 12 → 15; số chỗ dùng của A: 39 → 40 |
| Hành vi khi gửi lại | YC-501 trả ĐK-801; không có lần đăng ký mới; số chỗ vẫn là 40 |
| Phạm vi chưa kết luận | Không khẳng định đã thanh toán, đã đủ điều kiện thi hoặc đã có một lần thi |

Khi áp dụng thực tế, phiếu và lịch sử xử lý còn phải truy được thời điểm quyết định, người hoặc cơ chế ra quyết định và bằng chứng kết quả được dùng. Ca giả lập không gán một mốc thời gian hay số tiền không có trong đầu vào.

| Mã | Given — trạng thái đã biết | When — hành động | Then — kết quả nghiệm thu |
|---|---|---|---|
| AC1 | A dùng 39/40 chỗ; S01 chưa đăng ký | S01 chỉ chọn A | Kế hoạch có A; không có ĐK mới; số chỗ vẫn 39 |
| AC2 | Các điều kiện đầu vào vẫn đúng, suất còn tại quyết định | Xử lý YC-501 hợp lệ | Có duy nhất ĐK-801 có hiệu lực; A dùng 40/40; S01 có 15 tín chỉ |
| AC3 | YC-501 đã được nhận và phản hồi bị mất | Nhận lại cùng YC-501 | Trả kết quả ĐK-801; không tăng chỗ và không nhân đôi tác động đăng ký |
| AC4 | S02 đủ điều kiện và đã được nhận suất cuối trước quyết định của YC-501 | Xử lý YC-501 | Báo hết chỗ, không tạo ĐK-801 cho S01; chỉ đề nghị danh sách chờ nếu phù hợp |
| AC5 | S01 đồng ý vào danh sách chờ sau AC4 | Ghi nhận mục chờ | Có mục chờ, không có đăng ký có hiệu lực; khi được mời phải xét lại trước khi nhận |

Nhánh AC4–AC5 thay thế AC2–AC3, không cộng dồn hai nhánh thành một diễn biến. S02 trong nhánh ngoại lệ cũng phải được xét hợp lệ, không được hợp thức hóa việc vượt sĩ số bằng cách nhận cả S01 và S02.

### Ba quyết định thiết kế nghiệp vụ

1. **Tách lựa chọn, yêu cầu và lần đăng ký:** Giữ được nhu cầu dự kiến nhưng chỉ dùng quyết định nhận làm bằng chứng có chỗ. Nhờ đó người lưu kế hoạch không chiếm chỗ của người đăng ký thật.
2. **Gắn quyết định với phạm vi và phiên bản:** Kết quả tiên quyết phải thuộc chương trình K2025 của S01, không lấy quy tắc mới nhất của K2026. Một quyết định công nhận tín chỉ hợp lệ có thể đáp ứng Q1; hồ sơ đang chờ hoặc đơn phúc khảo chưa có kết quả thì không.
3. **Nhận diện ý định gửi lại và giữ lịch sử:** YC-501 trả cùng ĐK-801 để xử lý mất phản hồi; một yêu cầu mới sau hủy phải được xét mới theo Q7. Cách này không nhầm lỗi truyền tin với việc học lại hoặc thi lại.

Nếu danh sách lớp cập nhật chậm, phải đối chiếu ĐK-801 và xử lý cập nhật tiếp nối. Không dùng thao tác tạo thêm lần đăng ký để chữa lỗi hiển thị.

## Lỗi thường gặp và cách sửa

### 10.1. Dùng một trường “đã đăng ký” cho mọi thứ

Một cờ đúng/sai không phân biệt được đang chọn, đang chờ, đang xử lý, có hiệu lực và đã hủy. Hệ quả là số chỗ, danh sách lớp và học phí có thể dùng các cách hiểu khác nhau.

Cần tách ý nghĩa của từng đối tượng, không nhất thiết ép tất cả vào một chuỗi trạng thái duy nhất.

**Sai → Đúng:** Gắn `đã đăng ký = có` ngay khi lưu kế hoạch → ghi “đã chọn” ở kế hoạch; chỉ hiển thị đăng ký có hiệu lực khi tra được quyết định nhận và mã lần đăng ký.

### 10.2. Xóa bản ghi để xử lý hủy

Xóa làm mất bằng chứng rằng sinh viên từng được chấp nhận, từng có chỗ hoặc đã phát sinh phí. Phải giữ lịch sử theo quy định lưu trữ của cơ sở; trạng thái hiện tại và lịch sử quyết định là hai nhu cầu khác nhau.

**Sai → Đúng:** Xóa ĐK-801 khi S01 hủy → giữ ĐK-801 ở trạng thái đã hủy với thời điểm, lý do và căn cứ; một lần được nhận sau hủy có định danh mới theo Q7.

### 10.3. Lấy lựa chọn làm nguồn tính sĩ số

Số lượt chọn dùng được để dự báo nhu cầu, cân nhắc mở thêm lớp hoặc điều chỉnh kế hoạch. Nó không thay thế số đăng ký có hiệu lực.

Một báo cáo “200 sinh viên quan tâm, 40 sinh viên được nhận, 25 người đang chờ” có giá trị hơn một cột “265 đăng ký” trộn ba nhóm.

Nguyên nhân sai thường là dùng chung nhãn “đăng ký” cho lượt chọn và quyết định nhận. **Cách sửa:** Tách ba chỉ tiêu theo đúng nguồn; đối chiếu 40 người được nhận với 40 chỗ dùng, không cộng người quan tâm hoặc người chờ vào sĩ số.

### 10.4. Đánh đồng nhận yêu cầu với chấp nhận đăng ký

Thông báo “đã nhận yêu cầu” phải đi cùng cách theo dõi kết quả. Kết quả thành công nên nêu lớp, kỳ và mã lần đăng ký; kết quả thất bại cần nêu lý do đủ rõ để người học xử lý.

Ví dụ:

> Yêu cầu YC-501 đã được chấp nhận. Bạn đã đăng ký CSDL201-A, HK1-2027. Mã lần đăng ký: ĐK-801.

Khác với:

> Đã tiếp nhận YC-502. Yêu cầu đang được xử lý; hãy tra cứu bằng mã này trước khi gửi lại.

Nguyên nhân là nhầm bằng chứng gửi tới với quyết định học vụ; hệ quả là người học tưởng có chỗ hoặc gửi thêm yêu cầu mới khi mất phản hồi. **Cách sửa:** Tách thông báo tiếp nhận và thông báo kết quả, cho tra cứu YC-502; chỉ trả thành công cùng mã lần đăng ký khi đã xác nhận quyền dùng chỗ.

### 10.5. Dùng quy định không có phạm vi

Các phát biểu “mọi trường đều cho đăng ký tối đa 18 tín chỉ” hoặc “phúc khảo xong luôn tự động nhận vào lớp” không hợp lệ trong phân tích cụ thể. Cần biết cơ sở nào, người học nào, khóa nào, kỳ nào và phiên bản chính sách nào.

Ngay cả trong một cơ sở, chương trình chính quy, chương trình vừa học vừa làm hoặc các khóa chuyển tiếp có thể có quy định khác nhau.

Hệ quả của quy định không có phạm vi là từ chối sai người đủ điều kiện hoặc nhận sai người chưa đủ điều kiện. **Sai → Đúng:** Áp mức 18 tín chỉ cho mọi sinh viên → ghi rõ mức này chỉ là Q2 của MH-ĐK-2027.1 trong ca giả lập; khi dùng thật, xác định cơ sở, khóa, phiên bản chương trình, thời hạn và ngoại lệ đã phê duyệt trước khi xét.

## Bài thực hành

Mỗi bài dưới đây độc lập với các bài khác và với dữ kiện mục Câu hỏi tự kiểm tra. Dùng phạm vi cơ sở, chương trình và Q1–Q9 ở mục 3; các số chỗ và dữ kiện riêng được nêu lại cho từng bài. Không cần thiết kế kỹ thuật lưu trữ.

### Bài 1. Phân loại nhật ký hành động

**Đầu vào:** S11 đủ điều kiện học CSDL201, chưa đăng ký học phần này. A đang dùng 38/40 chỗ. Nhật ký lần lượt gồm: (a) chọn A; (b) gửi YC-611 và nhận thông báo tiếp nhận; (c) YC-611 được chấp nhận thành ĐK-811; (d) bỏ A khỏi kế hoạch cá nhân. Không có yêu cầu hủy.

**Đầu ra:** Lập bảng bốn hàng, mỗi hàng ghi có phát sinh lần đăng ký hay không, số chỗ dùng đã xác nhận và bằng chứng cần tra. Ở (b), phân biệt thông tin phía người học với trạng thái thực tế chưa được xác minh.

### Bài 2. Kiểm chứng lịch thay vì chỉ so thứ

**Đầu vào:** S12 đã đạt CTDL101, đang có 15 tín chỉ và một lớp WEB210 học Thứ Ba 09:00–11:00 tuần 8–15. S12 chưa đăng ký CSDL201. Hai phương án riêng đều còn chỗ: A học Thứ Ba 08:00–10:00 tuần 1–7; B học Thứ Ba 08:00–10:00 tuần 1–15. Mỗi phương án là một yêu cầu riêng được xét từ cùng trạng thái đầu, không cộng dồn.

**Đầu ra:** Với từng phương án, chỉ ra giao nhau của lịch, mức tín chỉ nếu được nhận và quyết định kèm mã quy tắc. Nêu dữ kiện còn phải kiểm tra nếu lớp có nhóm thực hành bắt buộc chưa công bố lịch.

### Bài 3. Người chờ đã thay đổi tải học

**Đầu vào:** S13 đang đứng đầu danh sách chờ A, đã đạt CTDL101, không trùng lịch. Khi vào chờ S13 có 15 tín chỉ. Trước lúc xác nhận lời mời còn hạn, S13 được nhận thêm một học phần 3 tín chỉ, nên hiện có 18 tín chỉ. A nay còn một chỗ; CSDL201 có 3 tín chỉ; không có ngoại lệ vượt tải. Chính sách không giữ chỗ và không tự hủy lớp khác của người học.

**Đầu ra:** Viết kết quả xử lý lời xác nhận, tác động đến số chỗ, lần đăng ký và bằng chứng. Phân biệt việc từ chối nhận do Q2 với kết thúc mục chờ: nêu phần nào Q6 chưa quy định đủ, không tự bịa cơ chế xóa hay thứ tự mời tiếp.

### Bài 4. Nghiệm thu chuyển lớp có lịch sử

**Đầu vào:** S14 có ĐK-814 có hiệu lực ở A, A đang dùng 40/40 chỗ. S14 đủ mọi điều kiện chuyển sang B. Xét hai nhánh độc lập: nhánh X, B còn 1 chỗ và nhận chuyển thành công; nhánh Y, B đã đầy tại lúc quyết định. Việc chuyển tuân Q8, không phải quy trình hủy rồi đăng ký mới.

**Đầu ra:** Viết ít nhất bốn tiêu chí Given–When–Then, phủ kết quả thành công, thất bại, quyền dùng chỗ ở hai lớp và lịch sử lớp nguồn/đích. Nêu vì sao không tăng số lần đăng ký trong nhánh X và không tự hủy A ở nhánh Y.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Mốc | Lần đăng ký mới | Số chỗ dùng / bằng chứng |
|---|---|---|
| (a) Chọn A | Không | 38; lựa chọn chỉ thể hiện ý định theo Q5 |
| (b) Tiếp nhận YC-611 | Chưa thể kết luận từ thông báo | Chỉ biết mốc xác nhận gần nhất là 38; phải tra kết quả YC-611, không khẳng định số chỗ thực tế chưa đổi |
| (c) Chấp nhận | Có, ĐK-811 | 39; quyết định nhận xác lập quyền dùng một chỗ |
| (d) Bỏ chọn | Không tạo mới, không hủy ĐK-811 | Vẫn 39; bỏ khỏi kế hoạch không phải giao dịch hủy |

Chỉ (c) là mốc chứng minh có lần đăng ký. Việc YC-611 có thể đã được xử lý trước khi người học thấy kết quả giải thích vì sao không được suy trạng thái nghiệp vụ từ phản hồi chậm.

**Bài 2.** A không có tuần học chung với WEB210 nên không trùng theo dữ kiện đã cho; nếu các điều kiện khác vẫn đúng, nhận A đưa tải từ 15 lên 18, đạt Q2 và Q3. B giao nhau Thứ Ba 09:00–10:00 trong tuần 8–15 nên bị từ chối theo Q3 dù tổng tín chỉ dự kiến không vượt 18. Nếu còn nhóm thực hành bắt buộc chưa rõ lịch, chưa thể xác nhận toàn bộ tổ hợp hợp lệ; cần lấy lịch, tuần và cách gắn nhóm theo chính sách trước quyết định cuối.

**Bài 3.** Từ chối nhận đăng ký ở thời điểm này vì 18 + 3 = 21 vượt Q2 và không có ngoại lệ; không tạo lần đăng ký, chỗ trống chưa bị S13 dùng. Lưu căn cứ tải hiện tại, phiên bản chính sách, lời mời, kết quả xét và lý do từ chối. Q6 yêu cầu xét lại nhưng chưa nói mục chờ bị kết thúc hay còn giữ thứ tự khi không đủ tải; phải làm rõ quy tắc này trước khi quyết định trạng thái mục chờ và mời người tiếp theo. Không tự hủy học phần khác để làm S13 đủ điều kiện.

**Bài 4.** Bộ tiêu chí có thể là:

1. Given B còn suất và S14 đủ điều kiện, When chấp nhận chuyển, Then ĐK-814 vẫn có hiệu lực, lớp hiện tại là B và có lịch sử A → B.
2. Given nhánh X đã hoàn tất, When đối chiếu số chỗ, Then A dùng 39/40, B dùng thêm đúng một chỗ; S14 chỉ có một quyền dùng chỗ qua ĐK-814.
3. Given B đã đầy tại quyết định ở nhánh Y, When xử lý đề nghị chuyển, Then từ chối và ĐK-814 vẫn có hiệu lực ở A; A vẫn dùng 40/40, B không tăng chỗ.
4. Given một đề nghị chuyển đã có kết quả, When kiểm tra lịch sử, Then truy được yêu cầu, thời điểm, căn cứ và kết quả; chỉ nhánh X có sự kiện đổi lớp, nhánh Y có dấu vết từ chối nhưng không có sự kiện chuyển thành công.

Q8 giữ định danh nên nhánh X không tạo lần đăng ký thứ hai. Nhánh Y không được làm mất quyền học đang có ở A chỉ vì lớp đích không nhận được.

</details>

## Câu hỏi tự kiểm tra

### Dữ kiện

Dùng cơ sở MH, chương trình CT-CNTT-K2025 phiên bản 1.2 và các chính sách ở mục 3.

CSDL201-A có sức chứa 40, đã đủ 40 sinh viên. CSDL201-B còn 1 chỗ.

- S01 có kết quả CTDL101 đạt, đang có 12 tín chỉ đăng ký có hiệu lực và chưa đăng ký CSDL201.
- S02 đang có 12 tín chỉ, CTDL101 không đạt; đơn phúc khảo chưa có quyết định.
- S03 có ĐK-900 ở CSDL201-A. S03 muốn chuyển sang B nhưng lớp B trùng lịch một lớp khác mà S03 đang học.
- S04 đã có quyết định công nhận tín chỉ CTDL101 hợp lệ cho chương trình áp dụng, đang có 15 tín chỉ và không trùng lịch với CSDL201-B.
- Mỗi lớp CSDL201 có 3 tín chỉ.
- Chưa ai có ngoại lệ được phê duyệt.
- Các tình huống dưới đây độc lập, trừ khi đề nói rõ diễn biến liên tiếp.

### Câu hỏi

1. S01 chọn CSDL201-A và lưu kế hoạch. Sĩ số có tăng không? Có lần đăng ký mới không?
2. S02 gửi yêu cầu vào CSDL201-B. Có thể chấp nhận chỉ vì đã nộp phúc khảo không?
3. S03 gửi yêu cầu chuyển lớp sang B. Nếu từ chối, ĐK-900 ở A phải ra sao?
4. S04 có thể được xét nhận vào B không? Mức tín chỉ sau khi nhận là bao nhiêu?
5. Trong một tình huống riêng, S01 và S04 cùng tranh suất cuối của B, cả hai đủ điều kiện. Có thể chấp nhận cả hai vì đều chọn lúc còn chỗ không?
6. S01 được nhận vào B nhưng không thấy phản hồi, rồi gửi lại cùng mã yêu cầu. Cần tạo bao nhiêu lần đăng ký?
7. S01 được nhận vào B, sau đó hủy đúng hạn, rồi đăng ký lại khi còn chỗ. Có bao nhiêu lần đăng ký được chấp nhận trong lịch sử? Bao nhiêu lần đang có hiệu lực?
8. S02 được phúc khảo thành đạt sau khi yêu cầu ở câu 2 đã bị từ chối. Yêu cầu cũ có tự đổi thành thành công không?
9. S01 được nhận vào lớp. Có thể từ đó kết luận S01 có đúng một lần thi và chắc chắn đủ điều kiện dự thi không?

<details>
<summary>Đáp án gợi ý cho 9 câu hỏi tự kiểm tra</summary>

1. Không tăng sĩ số và không phát sinh lần đăng ký. Đó là lựa chọn; A đang đầy không làm lựa chọn trở thành mục chờ nếu S01 chưa đồng ý vào danh sách chờ.
2. Không. Kết quả chính thức hiện tại vẫn không đạt theo MH-KQ-2027.1. Yêu cầu bị từ chối cần ghi đúng lý do.
3. Từ chối chuyển vì trùng lịch theo Q3. ĐK-900 vẫn có hiệu lực ở A theo Q8.
4. Có thể được xét nhận nếu các điều kiện còn lại đều thỏa và suất vẫn còn khi quyết định. Công nhận tín chỉ hợp lệ đáp ứng Q1; mức sau nhận là 15 + 3 = 18, không vượt Q2.
5. Không. Tối đa một người nhận suất cuối theo chính sách. Người còn lại không có đăng ký có hiệu lực chỉ vì đã chọn.
6. Một lần đăng ký. Lần gửi lại nhận kết quả của yêu cầu đã được xử lý, không cộng thêm chỗ.
7. Hai lần đăng ký được chấp nhận trong lịch sử, một lần đang có hiệu lực. Không đủ dữ kiện để kết luận có hai lần học hoặc phải thu phí học lại.
8. Không theo quy ước của bài. S02 có thể gửi yêu cầu mới để được xét theo kết quả chính thức mới, sức chứa và điều kiện tại lúc đó. Nếu cơ sở có quy trình tự xét lại, quy trình ấy phải được quy định riêng.
9. Không. Lần thi và điều kiện dự thi thuộc quy trình đánh giá, có định danh và căn cứ riêng.

</details>

## Checklist nghiệm thu

- [ ] Từ điển phân biệt được học phần, lớp học phần, kỳ học, yêu cầu, lần đăng ký và lần thi; không dùng chung một bộ đếm.
- [ ] Chọn hoặc bỏ chọn chỉ thay kế hoạch; không thay sĩ số, quyền học hay lần đăng ký có hiệu lực.
- [ ] Kết quả tiếp nhận yêu cầu và kết quả chấp nhận có thông điệp riêng; có cách tra cứu yêu cầu chưa rõ kết quả.
- [ ] Mỗi quyết định truy được cơ sở, khóa, phiên bản chương trình, chính sách và thời điểm áp dụng.
- [ ] Kiểm tra tiên quyết dùng kết quả chính thức hoặc quyết định công nhận đã có hiệu lực; không dùng đơn phúc khảo đang chờ thay kết quả.
- [ ] Trùng lịch được kiểm tra theo ngày, giờ, tuần và các nhóm bắt buộc; mức tín chỉ dùng tải còn hiệu lực tại quyết định.
- [ ] Ca tranh suất cuối chỉ có một quyền dùng chỗ được nhận; số chỗ dùng không vượt sức chứa được phép.
- [ ] Gửi lại cùng yêu cầu đã xử lý trả cùng kết quả; không tăng thêm chỗ hoặc nhân đôi tác động đăng ký.
- [ ] Danh sách chờ không được tính vào sĩ số theo Q5; nhận từ chờ phải xét lại và ghi rõ kết quả lời mời.
- [ ] Chuyển lớp thất bại giữ lớp nguồn; chuyển thành công theo Q8 có lịch sử và không tạo thêm lần đăng ký.
- [ ] Hủy rồi đăng ký mới, học lại và thi lại có dấu vết riêng; không xóa lần cũ, không cộng trùng tín chỉ tích lũy.
- [ ] Phạm vi tài chính, điều kiện thi và điều chỉnh sau phúc khảo không bị suy diễn từ thao tác đăng ký; chỉ người có nhu cầu phù hợp được xem bằng chứng cá nhân.

## 12. Chốt lại

Khi phân tích giao dịch đăng ký, hãy lần theo bốn câu hỏi:

1. Người học **đang lựa chọn**, **đã gửi yêu cầu** hay **đã có quyết định chấp nhận**?
2. Quyết định đó tạo lần đăng ký mới, cập nhật lần hiện có hay chỉ cập nhật một mục chờ?
3. Tại thời điểm quyết định, chương trình theo khóa và phiên bản chính sách nào được áp dụng?
4. Những gì thực sự thay đổi: chỗ học, danh sách lớp, lịch sử học tập, khoản phải thu hay hồ sơ lần thi?

Một thiết kế nghiệp vụ tốt cho phép giải thích được từng thay đổi đó. Nó không lấy số lần nhấp chuột làm số lần đăng ký, không lấy số lần đăng ký làm số lần thi và không coi một lựa chọn trên màn hình là quyền được học đã được xác nhận.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học**. Tra cứu bản gốc, các nội dung tổ chức đào tạo, đăng ký học tập, đánh giá và công nhận kết quả để xác định căn cứ cần cụ thể hóa trong quy định của cơ sở. Cổng chính thức: [Bộ GDĐT](https://moet.gov.vn/).
2. **European Commission, ECTS Users’ Guide 2015**. Tra cứu cách mô tả học phần, chương trình, khối lượng tín chỉ, hồ sơ học tập và công nhận tín chỉ; dùng để phân biệt việc chọn hoạt động học với kết quả được ghi nhận, không thay quy chế đăng ký của cơ sở. Cổng chính thức: [European Education Area](https://education.ec.europa.eu/).
3. **1EdTech Consortium, Edu-API**. Tra cứu mô hình trao đổi dữ liệu giáo dục đại học về người học, hoạt động học được tổ chức và quan hệ ghi danh; tham chiếu khi kiểm tra ranh giới dữ liệu lớp với quan hệ đăng ký, không dùng tiêu chuẩn dữ liệu để suy ra quyền giữ suất hay chính sách tiên quyết. Cổng tiêu chuẩn chính thức: [1EdTech](https://www.1edtech.org/).

Các nguồn trên là điểm tra cứu nền, không phải căn cứ cho các con số hoặc Q1–Q9 giả lập. Khi dùng cho trường thật, phải xác minh văn bản và phiên bản đang áp dụng cho cơ sở, khóa và chương trình đó; URL chỉ dẫn cổng chính thức, không giả định đường dẫn bản tài liệu cụ thể.
