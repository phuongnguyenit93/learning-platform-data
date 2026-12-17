# Học phần song hành và yêu cầu đăng ký cùng kỳ

> **Trọng tâm bài học:** Phân tích điều kiện song hành theo chương trình của từng khóa và kiểm chứng tính hợp lệ của cả giỏ đăng ký, không chỉ nối hai mã học phần. **Nguyên tắc cốt lõi:** Phải phân biệt nguồn đã đạt với lần đăng ký cùng kỳ, rồi kiểm tra lại lịch, lớp ghép và sức chứa tại lúc chốt; mọi quyết định đều gắn với cơ sở đào tạo và phiên bản chính sách áp dụng.

## Mục tiêu học tập

- Phân biệt điều kiện tiên quyết, song hành có thể hoàn thành trước và yêu cầu học đồng thời nghiêm ngặt.
- Xác định đúng đối tượng mà điều kiện áp dụng: học phần, lớp học phần, kỳ học, lần đăng ký hay lần thi.
- Mô tả kết quả xét đăng ký khi có môn tương đương, công nhận tín chỉ, học lại, phúc khảo hoặc lớp ghép.
- Kiểm chứng các thay đổi có thể làm mất điều kiện, nhất là rút học phần bổ trợ, trùng lịch và tranh suất cuối.
- Truy vết quyết định theo cơ sở đào tạo, chương trình của khóa và phiên bản chính sách có hiệu lực.

## 1. Phạm vi nghiệp vụ

Trong danh mục học phần, quan hệ **song hành** cho phép một học phần được học cùng thời gian với học phần bổ trợ mà không nhất thiết phải hoàn tất học phần bổ trợ từ kỳ trước. Tuy nhiên, tên gọi này chưa đủ để quyết định một yêu cầu đăng ký có hợp lệ hay không. Có cơ sở đào tạo chấp nhận “đã đạt trước đó hoặc đang học cùng kỳ”; nơi khác yêu cầu hai học phần thực sự phải được đăng ký đồng thời, thậm chí phải vào hai lớp học phần thuộc một nhóm ghép.

Bài học tập trung vào việc phân tích những khác biệt ấy trong nghiệp vụ quản lý đào tạo: công bố quan hệ trong danh mục, áp dụng chương trình theo khóa, xét một giỏ đăng ký, giữ tính hợp lệ khi đổi lớp hoặc rút học phần, và lưu căn cứ cho các quyết định. Không trình bày lại kỹ thuật BA cơ bản và không coi một quy định giả định là quy chế chung của mọi trường.

## 2. Những đối tượng không được nhập làm một

| Đối tượng | Ý nghĩa trong bài toán song hành | Ví dụ |
|---|---|---|
| Học phần | Đơn vị trong danh mục, có mã, tín chỉ và mô tả học thuật | `ED210 – Phương pháp nghiên cứu` |
| Lớp học phần | Một lần tổ chức dạy học phần, có sức chứa và lịch cụ thể | `ED210-01` mở ở học kỳ `HK1-2028` |
| Kỳ học | Đơn vị thời gian học vụ; có thể chứa nhiều đợt hoặc phân kỳ | `HK1-2028`, gồm đợt A và B |
| Lần đăng ký | Quan hệ một sinh viên đăng ký một lớp học phần tại một thời điểm, có trạng thái riêng | `DK-817` đã xác nhận; `DK-792` đã rút |
| Lần thi | Một lần đánh giá trong hoặc gắn với quá trình học một học phần, theo quy định của trường | Thi chính thức, thi bổ sung hoặc thi lại nếu chính sách cho phép |
| Kết quả học tập | Kết quả được cơ sở đào tạo công nhận, có thể liên quan đến một hay nhiều lần đánh giá | Đạt, chưa đạt, đang phúc khảo, đã được điều chỉnh |
| Chương trình áp dụng | Bộ yêu cầu học thuật dành cho ngành, khóa hoặc diện chuyển tiếp cụ thể | `CT-GD-K28-v1` |
| Phiên bản chính sách | Quy tắc học vụ do cơ sở đào tạo ban hành cho một phạm vi và thời gian cụ thể | `ĐH Minh Hòa / ĐKHP-2028.1` |

Quan hệ “ED210 song hành ED211” nằm ở cấp yêu cầu học thuật của **học phần trong chương trình áp dụng**. Khi sinh viên đăng ký, hệ thống phải tìm một **lần đăng ký hợp lệ** của lớp dạy ED211 trong phạm vi kỳ được chấp nhận, hoặc một **kết quả đã được công nhận** nếu quy tắc cho phép hoàn thành trước.

Một lần thi sắp diễn ra không tự tạo ra lần đăng ký hợp lệ. Tương tự, điểm thi tạm thời không mặc nhiên là kết quả đã đạt để thay thế cho yêu cầu song hành.

### 2.1. Vì sao không chỉ lưu hai mã học phần?

Giả sử ED210 có yêu cầu liên quan ED211:

- Khóa K27 được phép dùng kết quả ED211 đã đạt ở kỳ trước.
- Khóa K28 phải học đồng thời vì hai môn triển khai chung một dự án.
- Một nhóm sinh viên chuyển tiếp được áp dụng quyết định riêng cho phép dùng học phần tương đương.
- Hai lớp ED210-01 và ED211-03 tạo thành nhóm ghép; ED211-02 tuy cùng mã nhưng không đáp ứng yêu cầu ghép này.

Nếu chỉ lưu “ED210 → ED211”, hệ thống không có căn cứ để phân biệt các trường hợp. Cần lưu cả kiểu quan hệ, phạm vi chương trình, cách xác định thời gian, tập học phần được chấp nhận và các ràng buộc lớp ghép nếu có.

## 3. Ba loại điều kiện cần tách biệt

### 3.1. Điều kiện tiên quyết

Dạng thông dụng về mặt ngữ nghĩa:

> Để đăng ký A, sinh viên phải có kết quả B đã được công nhận đạt trước mốc xét mà chính sách quy định.

Việc đồng thời thêm B vào giỏ đăng ký không đáp ứng điều kiện này. Điểm đạt tối thiểu, thời điểm chốt và ngoại lệ đều phải tra theo chính sách cụ thể.

### 3.2. Song hành theo nghĩa “đã đạt trước hoặc học cùng kỳ”

Có thể diễn đạt:

> Để đăng ký A, sinh viên phải đã được công nhận đạt B, hoặc có một lần đăng ký B hợp lệ trong cùng phạm vi thời gian được phép.

Ví dụ, ED220 yêu cầu ED221 song hành nhưng cho phép hoàn thành ED221 trước. Sinh viên đã đạt ED221 không cần đăng ký lại ED221 chỉ để học ED220.

### 3.3. Yêu cầu học đồng thời nghiêm ngặt

Có thể diễn đạt:

> Để đăng ký A, sinh viên phải đăng ký B trong cùng kỳ hoặc cùng đợt được chỉ định; kết quả B từ trước không tự thay thế yêu cầu này.

Loại này có thể dùng khi hoạt động học tập của hai học phần cần diễn ra đồng bộ. Nếu sinh viên đã đạt B nhưng chính sách vẫn buộc học đồng thời, hệ thống phải làm rõ cơ chế xử lý:

- Cho phép học lại B để tham gia cặp học phần hay không?
- Cho phép tham dự phần hoạt động chung mà không tạo thêm tín chỉ hay không?
- Có quyết định miễn yêu cầu đồng thời theo từng sinh viên hay không?

Không tự đăng ký lại một học phần đã đạt khi chính sách chưa cho phép. Khi các quy định tạo ra trường hợp không thể đăng ký hợp lệ, cần chuyển cơ quan học vụ giải quyết, không âm thầm đổi nghĩa “đồng thời” thành “đã từng đạt”.

### 3.4. Bảng đối chiếu nhanh

| Tình trạng học phần B | A có tiên quyết B | A có song hành B, cho hoàn thành trước | A bắt buộc học đồng thời B |
|---|---|---|---|
| Đã có kết quả B được công nhận đạt | Có thể đáp ứng | Có thể đáp ứng | Chưa đủ, trừ ngoại lệ được phê duyệt |
| Đăng ký B đã xác nhận trong cùng kỳ hợp lệ | Chưa đủ | Có thể đáp ứng | Có thể đáp ứng |
| B chỉ nằm trong giỏ nháp | Chưa đủ | Chỉ xét được trong giao dịch đăng ký chung được xác nhận toàn bộ | Tương tự, phải xác nhận đồng thời theo quy tắc |
| B ở danh sách chờ | Chưa đủ | Không đáp ứng theo chính sách mẫu của bài | Không đáp ứng theo chính sách mẫu của bài |
| B đã rút hoặc lớp B bị hủy | Không tạo kết quả đạt | Không còn đáp ứng bằng nhánh đang học | Không còn đáp ứng |
| B vừa có điểm thi dự kiến đạt | Phải chờ kết quả đủ điều kiện công nhận | Chưa chắc đáp ứng bằng nhánh đã đạt | Không thay được yêu cầu đồng thời |

“Có thể đáp ứng” trong bảng chỉ nói về điều kiện liên quan B. Sinh viên vẫn phải qua các điều kiện khác của A như hạn mức tín chỉ, lịch, học phí hoặc trạng thái học vụ nếu cơ sở đào tạo quy định.

## 4. Đọc đúng chiều quan hệ

“A yêu cầu B song hành” là một chiều điều kiện, không tự suy ra “B yêu cầu A”.

Ví dụ:

- ED220 cần ED221 để thực hành công cụ phân tích.
- ED221 là học phần công cụ, có thể đăng ký độc lập.

Khi đó sinh viên có thể học ED221 mà không học ED220. Ngược lại, nếu hai học phần cùng tạo thành một gói bắt buộc, cần công bố rõ quan hệ hai chiều hoặc một quy tắc nhóm.

### 4.1. Quan hệ một chiều, hai chiều và theo nhóm

| Cấu trúc | Ý nghĩa | Lưu ý khi xét giỏ |
|---|---|---|
| A yêu cầu B | Chỉ A phụ thuộc B | Rút A không nhất thiết buộc rút B |
| A yêu cầu B và B yêu cầu A | Cặp đồng thời hai chiều | Không từ chối từng môn đơn lẻ trước khi xét cả cặp |
| A yêu cầu B và C | Phải đủ cả hai điều kiện | Không diễn giải thành chọn một trong hai |
| A yêu cầu một trong B hoặc C | Có ít nhất một lựa chọn đủ điều kiện | Phải chỉ rõ toán tử “hoặc” |
| Nhóm A, B, C phải đăng ký chung | Yêu cầu trọn nhóm theo chính sách | Xác nhận, thay đổi và rút nhóm cần quy tắc riêng |

Hai quan hệ song hành hai chiều không phải lúc nào cũng là dữ liệu lỗi. Có thể đó là chủ đích học thuật và cần một giao dịch đăng ký nhóm. Ngược lại, vòng điều kiện tiên quyết kiểu “A phải đạt trước B, B phải đạt trước A” có thể làm chương trình không thể thực hiện.

Không dùng cùng một quy tắc phát hiện vòng để kết luận mọi vòng quan hệ đều sai. Cần xét loại cạnh, điều kiện thời gian và khả năng hoàn thành nhóm.

## 5. Chính sách mẫu dùng xuyên suốt bài

Các quy định dưới đây **hoàn toàn giả định để học**, không đại diện cho quy chế đào tạo thực tế.

### 5.1. Cơ sở và phạm vi

- Cơ sở đào tạo: **Đại học Minh Hòa**.
- Chương trình: **Cử nhân Giáo dục, khóa K28**, mã `CT-GD-K28-v1`.
- Chính sách đăng ký: `ĐKHP-2028.1`.
- Phạm vi hiệu lực: các quyết định đăng ký cho `HK1-2028` trong chương trình trên.
- Một sinh viên chỉ chuyển sang chương trình hoặc chính sách chuyển tiếp khi có quyết định áp dụng được ghi nhận; không tự dùng chương trình mới nhất cho mọi khóa.
- Trong chính sách mẫu, “cùng kỳ” nghĩa là cùng mã kỳ chính thức. Quy tắc nào yêu cầu cùng đợt hoặc lớp ghép phải khai báo thêm.

### 5.2. Các quan hệ học thuật

| Học phần đích | Điều kiện liên quan | Nghĩa chính xác |
|---|---|---|
| ED220 – Phân tích dữ liệu giáo dục | ED221 – Công cụ phân tích | Đã được công nhận đạt ED221, hoặc đăng ký ED221 đã xác nhận trong cùng kỳ |
| ED230 – Dự án nghiên cứu | ED231 – Xưởng phương pháp | Bắt buộc đăng ký đồng thời, cùng kỳ và cùng đợt; chỉ các cặp lớp được công bố mới hợp lệ |
| ED231 – Xưởng phương pháp | ED230 – Dự án nghiên cứu | Quan hệ ngược để tạo cặp bắt buộc hai chiều |
| ED240 – Chuyên đề đánh giá | ED220 | Phải có kết quả ED220 được công nhận đạt trước thời điểm chốt giao dịch |
| ED250 – Thực hành thiết kế | ED251 hoặc ED252 | Đã đạt một học phần được chấp nhận hoặc đăng ký hợp lệ một học phần đó trong cùng kỳ |

Chính sách mẫu bổ sung:

1. Giỏ nháp và danh sách chờ không phải đăng ký đã xác nhận.
2. Với một giao dịch thêm nhiều môn, có thể dùng trạng thái sau giao dịch dự kiến để xét điều kiện, nhưng chỉ công nhận khi toàn bộ phần phụ thuộc cần thiết được xác nhận thành công.
3. Với ED230/ED231, chỉ cho xác nhận theo gói cặp lớp hợp lệ; không giữ lại một nửa cặp khi nửa còn lại thất bại.
4. Rút một học phần không được làm một lần đăng ký còn lại mất điều kiện. Sinh viên phải chọn phương án khôi phục hợp lệ hoặc gửi yêu cầu ngoại lệ. Không tự xóa học phần còn lại.
5. Kết quả công nhận tín chỉ chỉ có tác dụng từ trạng thái đã phê duyệt, trong đúng chương trình và phạm vi học phần được quyết định chấp nhận.
6. Ngoại lệ phải có người có thẩm quyền phê duyệt, phạm vi rõ ràng và được lưu cùng quyết định đăng ký.

### 5.3. Các lớp mở

| Lớp | Học phần | Kỳ / đợt | Lịch học giả định | Ghi chú |
|---|---|---|---|---|
| ED220-01 | ED220 | HK1-2028 / A | Thứ Hai, 08:00–10:00 | Không bắt buộc ghép lớp ED221 cụ thể |
| ED221-01 | ED221 | HK1-2028 / A | Thứ Ba, 08:00–10:00 | Còn 1 suất trong tình huống tranh suất |
| ED221-02 | ED221 | HK1-2028 / A | Thứ Hai, 09:00–11:00 | Trùng một phần lịch ED220-01 |
| ED230-01 | ED230 | HK1-2028 / A | Thứ Tư, 08:00–10:00 | Ghép với ED231-03 |
| ED231-03 | ED231 | HK1-2028 / A | Thứ Sáu, 08:00–10:00 | Ghép với ED230-01 |
| ED231-04 | ED231 | HK1-2028 / B | Thứ Sáu, 08:00–10:00 | Không thuộc cặp ED230-01 |

Lịch trên là dữ liệu bài tập, không phải lịch thực. “Cùng kỳ” không có nghĩa “được phép trùng giờ”. Song hành mô tả điều kiện học thuật, còn kiểm tra lịch là một điều kiện độc lập.

## 6. Từ mô tả trong danh mục đến quyết định đăng ký

Một yêu cầu song hành cần đủ thông tin để trả lời các câu hỏi dưới đây.

### 6.1. Phạm vi học thuật

- Thuộc cơ sở đào tạo, ngành, chương trình và khóa nào?
- Có áp dụng cho diện chuyển ngành, liên thông hoặc chuyển tiếp không?
- Học phần đích và học phần bổ trợ dùng định danh nào? Mã hiển thị có thể đổi trong khi định danh học phần vẫn cần truy vết.
- Dùng học phần thay thế hoặc tương đương nào, theo quyết định nào?
- Cần tất cả học phần, một học phần trong nhóm hay một số lượng tối thiểu?

### 6.2. Thời gian và trạng thái được chấp nhận

- Chấp nhận đã đạt từ trước hay bắt buộc đang học đồng thời?
- Cùng kỳ là cùng mã kỳ, cùng đợt hay cùng khoảng thời gian học thực tế?
- Có cho phép học ở hai cơ sở hoặc hai lịch năm học khác nhau không? Nếu có, đối chiếu bằng quy tắc nào?
- Trạng thái nào của lần đăng ký được tính? Chỉ đã xác nhận hay cả chấp thuận có điều kiện?
- Một kết quả chưa chốt, phúc khảo đang xử lý hoặc hồ sơ công nhận tín chỉ đang chờ có đủ không?
- Điều kiện chỉ xét tại lúc đăng ký hay còn phải duy trì đến hết thời hạn rút, đến khi khai giảng hoặc trong toàn bộ đợt học?

### 6.3. Lớp ghép và giới hạn vận hành

- Có buộc ghép đúng lớp hoặc đúng nhóm thực hành không?
- Nếu lớp B đầy, có được chọn lớp B khác?
- Khi chuyển lớp B, điều kiện của A có cần xét lại không?
- Khi lớp bị hủy hoặc đổi lịch, ai được quyết định cách xử lý?
- Có chấp nhận ngoại lệ không? Ai phê duyệt, cho sinh viên nào, hiệu lực đến đâu?

Một dòng mô tả như “ED230 học song hành ED231” không trả lời đủ các câu hỏi này. Danh mục có thể trình bày ngắn gọn, nhưng dữ liệu quy tắc và văn bản chính sách phải đủ để đưa ra quyết định nhất quán.

## 7. Cách xét một giỏ đăng ký

```mermaid
flowchart TD
    A["Nhận yêu cầu thêm, đổi hoặc rút lớp"] --> B["Chốt cơ sở, chương trình của khóa và chính sách"]
    B --> C["Lập trạng thái dự kiến sau giao dịch"]
    C --> D["Chọn nguồn: kết quả được công nhận hoặc đăng ký cùng kỳ"]
    D --> E{"Đủ quan hệ, kỳ, đợt và lớp ghép?"}
    E -->|Không| R["Từ chối phần phụ thuộc hoặc chuyển duyệt ngoại lệ"]
    E -->|Có| F["Kiểm tra lịch, tín chỉ và quyền đăng ký"]
    F --> G{"Các điều kiện khác đều đạt?"}
    G -->|Không| R
    G -->|Có| H["Tái kiểm nguồn và chốt sức chứa cho cả nhóm cần thiết"]
    H --> I{"Chốt thành công?"}
    I -->|Không| W["Không xác nhận nửa nhóm; chờ theo chính sách hoặc từ chối"]
    I -->|Có| J["Xác nhận các lần đăng ký và lưu căn cứ"]
    J --> K["Theo dõi đổi lớp, rút lớp và thay đổi nguồn đáp ứng"]
    K --> C
```

Sơ đồ áp dụng cho quy trình mẫu, không mặc định mọi trường cho phép chờ cả gói. Nhánh ngoại lệ chỉ chuyển duyệt; chưa có quyết định có hiệu lực thì chưa được coi là đã miễn điều kiện.

### 7.1. Xét trạng thái sau thay đổi, không chỉ trạng thái trước đó

Giả sử sinh viên chưa học ED221 và gửi một giỏ gồm ED220-01 cùng ED221-01. Nếu xét ED220 riêng trước, hệ thống sẽ thấy chưa có ED221 và từ chối, mặc dù cả giỏ có thể hợp lệ.

Cách diễn đạt nghiệp vụ phù hợp hơn:

> Xét các điều kiện trên trạng thái dự kiến sau giao dịch, rồi chỉ xác nhận nếu các nguồn đáp ứng điều kiện thực sự được xác nhận cùng giao dịch.

Có thể mô tả bằng ký hiệu:

```text
S  = tập lần đăng ký đang có hiệu lực
+  = các lần đăng ký xin thêm
-  = các lần đăng ký xin rút hoặc thay thế
S' = (S bỏ các phần tử trong -) cộng các phần tử trong +

Cho từng lần đăng ký đích còn trong S':
  tìm quy tắc của chương trình/chính sách áp dụng
  kiểm tra điều kiện học thuật trên S' và kết quả được công nhận
  kiểm tra thời gian, lớp ghép, lịch, số tín chỉ, sức chứa, quyền đăng ký
  chỉ xác nhận khi các điều kiện cần thiết vẫn đúng tại lúc chốt
```

Đây là mô tả nghiệp vụ, không thay thế thiết kế kỹ thuật. Một cơ sở có thể cho xử lý thành công từng phần giỏ, nhưng phải quy định rõ phần nào được tách. Không được tách thành công một học phần phụ thuộc khỏi học phần cung cấp điều kiện nếu việc đó tạo đăng ký không hợp lệ.

### 7.2. Hai nguồn đáp ứng khác nhau

Với ED220 trong chính sách mẫu:

```text
Đủ điều kiện liên quan ED221
  = Có kết quả ED221 hoặc tương đương đã được công nhận đạt
    HOẶC
    Có lần đăng ký học phần được chấp nhận:
      - trạng thái đã xác nhận trong S'
      - cùng kỳ hợp lệ
      - không bị rút hoặc bị hủy
```

Với ED230:

```text
Đủ điều kiện liên quan ED231
  = Có lần đăng ký ED231 đã xác nhận trong S'
    VÀ cùng kỳ
    VÀ cùng đợt
    VÀ thuộc cặp lớp được công bố
```

Không thêm nhánh “đã đạt trước” vào biểu thức thứ hai chỉ vì nó thuận tiện cho hệ thống.

### 7.3. Từ chối phải chỉ rõ điều kiện nào thất bại

Ví dụ kết quả hiển thị:

> Không thể xác nhận ED230-01. Lớp ED231-04 thuộc đợt B và không nằm trong cặp lớp được phép. Chương trình CT-GD-K28-v1, chính sách ĐKHP-2028.1 yêu cầu ED230-01 đi cùng ED231-03 ở đợt A.

Với trường hợp có nhiều lý do, cần tách:

- Thiếu điều kiện học thuật.
- Không đúng cặp lớp.
- Trùng lịch.
- Hết chỗ.
- Chưa đến thời gian đăng ký.
- Cần phê duyệt ngoại lệ.

Nếu chỉ báo “Không đủ điều kiện”, sinh viên không biết nên đổi lớp, chờ công nhận tín chỉ hay liên hệ học vụ.

## 8. Tranh suất cuối và danh sách chờ

### 8.1. Rủi ro khi xét đạt nhưng chưa chốt được chỗ

Hai sinh viên An và Bình cùng gửi giỏ ED220-01 + ED221-01. Cả hai đều chưa có kết quả ED221; ED221-01 chỉ còn một suất.

Cả hai lần kiểm tra sơ bộ có thể thấy còn chỗ. Nhưng chỉ một người có thể được xác nhận ED221-01. Kết quả đúng theo chính sách mẫu:

- Người được chốt suất ED221-01 có thể được xác nhận ED220-01 nếu các điều kiện khác đều đạt.
- Người không có suất ED221-01 không được giữ ED220-01 ở trạng thái đã xác nhận chỉ dựa trên kiểm tra sơ bộ.
- Nếu có cơ chế giữ chỗ tạm, phải xác định thời hạn, phạm vi cả gói và cách giải phóng. Giữ chỗ không tự tương đương với đăng ký cuối cùng.
- Hệ thống phải kiểm tra lại điều kiện cùng với sức chứa tại mốc chốt quyết định, tránh bán vượt chỗ hoặc tạo một nửa gói.

Điểm cần kiểm chứng không phải giao diện đã hiện “hợp lệ” hay chưa, mà là trạng thái đăng ký cuối cùng có thỏa quan hệ hay không.

### 8.2. Danh sách chờ không phải nguồn đáp ứng

Trong chính sách mẫu, chờ ED221 không cho phép xác nhận ED220. Có thể có hai cách tổ chức hợp lệ:

1. Chỉ đưa ED221 vào danh sách chờ, giữ ED220 ở trạng thái chưa đăng ký.
2. Cho chờ cả gói ED220 + ED221, đến lượt thì xét lại toàn bộ gói.

Không gọi một giỏ “đã đăng ký” khi thực tế chỉ mới chờ.

### 8.3. Khi một suất được giải phóng

Trước khi mời sinh viên vào ED221-01, cần xét lại dữ liệu hiện tại:

- Sinh viên còn muốn tham gia hay đã hủy yêu cầu?
- ED220-01 còn suất nếu phải xác nhận cả gói không?
- Lịch đăng ký đã thay đổi hay phát sinh lớp khác bị trùng?
- Hạn mức tín chỉ và trạng thái học vụ còn cho phép?
- Thứ tự ưu tiên, hạn phản hồi và chính sách đang áp dụng cho lần xét này là gì?

Thứ tự danh sách chờ có thể dựa trên thời điểm, nhóm ưu tiên hoặc quy tắc khác do trường công bố. Không tự mặc định thứ tự đến trước luôn thắng. Nếu không thể xác nhận trọn gói, phải xử lý theo chính sách chờ đã công bố, không bỏ qua hoặc loại sinh viên không có căn cứ.

## 9. Duy trì điều kiện khi đổi lớp, rút hoặc hủy lớp

### 9.1. Rút học phần đích và rút học phần bổ trợ là hai việc khác nhau

Với quan hệ một chiều ED220 → ED221:

- Rút ED220 không nhất thiết ảnh hưởng ED221.
- Rút ED221 có thể làm ED220 mất điều kiện nếu sinh viên chưa có nguồn đáp ứng khác.

Với cặp hai chiều ED230 ↔ ED231, rút riêng một học phần sẽ làm học phần còn lại mất điều kiện theo chính sách mẫu.

Trước khi xử lý yêu cầu rút, cần xác định **các lần đăng ký bị ảnh hưởng**, không chỉ nhìn học phần sinh viên bấm rút. Nếu có chuỗi quan hệ, phải xét cả ảnh hưởng gián tiếp và các nguồn đáp ứng thay thế.

### 9.2. Đổi lớp không nhất thiết làm mất điều kiện, nhưng phải xét lại

Sinh viên muốn đổi ED221-01 sang ED221-02:

- Vẫn cùng học phần và cùng kỳ nên có thể còn đáp ứng quan hệ học thuật của ED220.
- Nhưng ED221-02 trùng lịch ED220-01 trong dữ liệu mẫu, nên yêu cầu đổi không hợp lệ nếu không có ngoại lệ lịch được cho phép.
- Không rút ED221-01 trước rồi mới thử thêm ED221-02, vì việc thêm có thể thất bại và để ED220 không còn nguồn đáp ứng.
- Phải xét như một giao dịch thay thế: bỏ lớp cũ, thêm lớp mới, kiểm tra trạng thái dự kiến và chỉ chốt khi hợp lệ.

Với ED230-01, chuyển ED231-03 sang một lớp ED231 khác còn phải qua quy tắc cặp lớp. Cùng mã học phần chưa đủ.

### 9.3. Lớp bổ trợ bị cơ sở đào tạo hủy

Lớp ED221-01 bị hủy không phải lỗi của sinh viên nhưng vẫn có thể phá vỡ điều kiện của ED220.

Quy trình cần có:

1. Xác định danh sách đăng ký phụ thuộc và nguồn đáp ứng còn lại của từng sinh viên.
2. Tìm lớp thay thế hợp lệ về kỳ, lịch và sức chứa.
3. Phân biệt đề xuất thay thế với thay đổi đã được phê duyệt.
4. Chuyển học vụ xem xét nếu không có lựa chọn phù hợp.
5. Thông báo rõ ảnh hưởng, lựa chọn và hạn xử lý cho sinh viên.
6. Lưu quyết định cuối cùng và căn cứ; không tự đánh dấu đã đạt ED221 để bỏ qua ràng buộc.

Nếu trường áp dụng cơ chế bảo lưu quyền học hoặc miễn điều kiện do hủy lớp, phải ghi đúng loại quyết định đó thay vì làm sai hồ sơ kết quả học tập.

### 9.4. Đã hoàn thành học kỳ nhưng trượt học phần bổ trợ

Giả sử sinh viên học ED220 và ED221 cùng kỳ, sau đó trượt ED221. Việc đã đáp ứng điều kiện tại lúc đăng ký **không tự trả lời** ED220 có bị hủy kết quả hay không.

Cần một quy định riêng về hậu kiểm:

- Chỉ yêu cầu cùng tham gia học, không yêu cầu cùng đạt?
- Muốn công nhận ED220 phải đạt ED221?
- Có được giữ kết quả ED220 và học lại ED221 sau không?
- Nếu ED221 thay đổi kết quả do phúc khảo, có xét lại ED220 không?

Chính sách mẫu ĐKHP-2028.1 trong bài chỉ xác định điều kiện đăng ký, không quy định tự hủy điểm khi trượt học phần bổ trợ. Không tự suy ra hậu quả điểm số từ một quan hệ trong danh mục. Nếu cần xử lý kết quả, phải tìm đúng phiên bản chính sách đánh giá và công nhận kết quả của cơ sở đào tạo.

## 10. Học lại, lần thi và phúc khảo

### 10.1. Học lại tạo bối cảnh đăng ký mới

Sinh viên từng đăng ký ED221 nhưng chưa đạt:

- Lần đăng ký cũ không còn hiệu lực không thể được dùng như một đăng ký hiện tại.
- Nếu đăng ký học lại ED221 trong cùng kỳ ED220, lần đăng ký mới có thể đáp ứng nhánh song hành theo chính sách mẫu.
- Nếu chỉ đăng ký thi lại, không tự coi đó là đang học ED221. Phải xem chính sách có chấp nhận hình thức đó làm nguồn đáp ứng không.
- Với ED230/ED231 bắt buộc học đồng thời, từng đạt ED231 từ trước vẫn không tự đáp ứng.

Học lại cũng có thể làm thay đổi hạn mức tín chỉ, học phí hoặc quyền đăng ký. Các hệ quả này được xét bằng quy tắc riêng, không gộp vào ý nghĩa “song hành”.

### 10.2. Lần thi không đồng nhất với lần đăng ký

Một lần đăng ký có thể gắn với nhiều lần đánh giá tùy mô hình đào tạo. Ngược lại, một lần thi lại có thể được tổ chức theo quy trình riêng mà không mở lại đầy đủ hoạt động học.

Do đó, câu hỏi “sinh viên có một lần thi ED221 vào kỳ này không?” khác câu hỏi “sinh viên có một lần đăng ký ED221 đủ điều kiện trong kỳ này không?”. Cần quy định rõ nếu trường muốn coi một hình thức thi cụ thể là nguồn đáp ứng.

### 10.3. Phúc khảo không tạo kết quả đạt trước khi có quyết định

Chính sách mẫu chỉ dùng kết quả đã được công nhận. Vì vậy:

- Hồ sơ phúc khảo đang chờ không tự biến kết quả chưa đạt thành đạt.
- Nếu kết quả phúc khảo được phê duyệt trước mốc xét, có thể dùng kết quả mới để đánh giá lại nhánh “đã đạt trước”.
- Nếu kết quả được thay đổi sau hạn đăng ký, việc mở lại đăng ký hoặc phục hồi suất cần quy định riêng. Đạt điều kiện muộn không tự tạo chỗ học hay tự cho phép vượt hạn.
- Khi điểm bị điều chỉnh từ đạt sang chưa đạt, cần phát hiện đăng ký nào từng dựa vào kết quả đó và chuyển xử lý theo chính sách; không âm thầm viết lại lịch sử quyết định.

Cần lưu trạng thái kết quả và thời điểm mà hệ thống biết kết quả có hiệu lực. Một quyết định hợp lệ dựa trên dữ liệu được công nhận lúc chốt phải được phân biệt với một quyết định sai do dùng điểm chưa chốt.

## 11. Công nhận tín chỉ và học phần tương đương

Có hai câu hỏi độc lập:

1. Kết quả bên ngoài hoặc học phần khác có được công nhận để thay thế ED221 trong chương trình của sinh viên không?
2. Loại quan hệ đang xét có cho phép dùng một kết quả hoàn thành trước không?

Đối với ED220, quyết định công nhận ED221 có thể đáp ứng nhánh “đã đạt trước” nếu thuộc đúng chương trình và đã có hiệu lực.

Đối với ED230 bắt buộc học đồng thời ED231, công nhận tín chỉ ED231 không tự miễn yêu cầu tham gia cặp hoạt động. Cần một quyết định miễn hoặc thay thế **yêu cầu đồng thời** nếu chính sách cho phép.

### 11.1. Không suy rộng quá phạm vi quyết định

Ví dụ:

> Quyết định CN-042 công nhận học phần X thay thế ED221 cho sinh viên Lan trong CT-GD-K28-v1.

Không được từ đó suy ra:

- X tương đương ED221 cho mọi sinh viên.
- X thay thế ED231.
- Quyết định cũng áp dụng cho chương trình khác hoặc cho khóa sau.
- Lan được miễn mọi điều kiện thời gian và lớp ghép.

Bản ghi quyết định phải nêu phạm vi, đối tượng, học phần được thay thế và hiệu lực. Một hồ sơ đang chờ duyệt chỉ là yêu cầu, không phải kết quả công nhận.

### 11.2. Thay đổi danh mục theo khóa

Nếu ED221 được đổi thành ED225 trong chương trình K29, sinh viên K28 không tự chuyển sang dùng điều kiện K29. Cần bảng chuyển đổi hoặc quyết định chuyển tiếp có hiệu lực cho đúng nhóm sinh viên.

Khi một điều kiện có nhiều nguồn đáp ứng, nên ghi nguồn thực tế đã dùng cho quyết định: kết quả ED221, quyết định CN-042 hay lần đăng ký ED221-01. Điều đó giúp xác định đúng ảnh hưởng khi một nguồn bị hủy hoặc sửa.

## 12. Hồ sơ quyết định và dữ liệu cần quản lý

### 12.1. Bản ghi quy tắc song hành

Một bản ghi có thể gồm:

| Nhóm dữ liệu | Nội dung cần thể hiện |
|---|---|
| Định danh và chủ thể ban hành | Mã quy tắc, cơ sở đào tạo, văn bản hoặc quyết định nguồn |
| Phạm vi áp dụng | Chương trình, phiên bản, khóa, ngành, diện sinh viên |
| Quan hệ | Học phần đích, tập học phần đáp ứng, điều kiện “và/hoặc” |
| Cách đáp ứng | Đã đạt trước hoặc đang đăng ký; hay bắt buộc đồng thời |
| Thời gian | Cùng kỳ, cùng đợt, yêu cầu giao thời gian nếu có |
| Lớp ghép | Cặp lớp hoặc nhóm tổ chức được phép |
| Trạng thái hợp lệ | Các trạng thái đăng ký, kết quả hoặc công nhận được chấp nhận |
| Hiệu lực | Ngày hiệu lực, kỳ áp dụng, quy tắc chuyển tiếp và thời điểm hết hiệu lực nếu có |
| Duy trì và ngoại lệ | Mốc tái kiểm tra, cách xử lý mất điều kiện, thẩm quyền phê duyệt |

Không nhất thiết mọi dữ liệu đều nằm trong một bảng vật lý. Điều quan trọng là mô hình nghiệp vụ không làm mất các khác biệt cần ra quyết định.

### 12.2. Hồ sơ một lần đánh giá

Cần truy được:

- Sinh viên và chương trình thực tế áp dụng.
- Lần đăng ký đích và giỏ hoặc giao dịch liên quan.
- Quy tắc, phiên bản chính sách và thời điểm xét.
- Nguồn đáp ứng đã chọn, cùng trạng thái tại thời điểm xét.
- Kết quả các kiểm tra kỳ học, lớp ghép, lịch, sức chứa.
- Quyết định chấp nhận, từ chối, chờ hay cần phê duyệt.
- Ngoại lệ đã dùng, người duyệt và phạm vi.
- Các thay đổi sau đó dẫn đến tái xét và kết quả xử lý.

Nếu nguồn đáp ứng có thể sửa, chỉ lưu liên kết đến “dữ liệu mới nhất” là chưa đủ để giải thích lịch sử. Cần dấu vết phiên bản hoặc bằng chứng trạng thái tại lúc ra quyết định.

### 12.3. Ngoại lệ phải có nghĩa nghiệp vụ chính xác

Không dùng một cờ “bỏ kiểm tra” cho mọi trường hợp. Có thể phân biệt:

- Miễn điều kiện học thuật.
- Chấp nhận học phần tương đương.
- Cho phép khác đợt.
- Cho phép cặp lớp thay thế.
- Cho phép đăng ký muộn.
- Cho phép xử lý đặc biệt do cơ sở đào tạo hủy lớp.

Một ngoại lệ học thuật không tự tăng sức chứa lớp, xóa trùng lịch hay miễn học phí. Các quyền đó cần phạm vi phê duyệt riêng.

## 13. Tình huống kiểm chứng theo chính sách mẫu

Mỗi ca dưới đây độc lập. Giả định các điều kiện không được nêu đều đã đạt; không cộng dồn dữ liệu giữa các ca.

| Ca | Dữ kiện | Kết quả mong đợi | Căn cứ |
|---|---|---|---|
| 1 | An đã đạt ED221, xin ED220-01 | Chấp nhận về điều kiện ED221 | Cho hoàn thành trước |
| 2 | An chưa đạt ED221, gửi chung ED220-01 và ED221-01, cả hai còn chỗ | Có thể xác nhận cả giỏ | Xét trạng thái sau giao dịch, không xét từng môn tách rời |
| 3 | ED221-01 chỉ ở giỏ nháp; An chỉ gửi ED220-01 | Từ chối ED220 | Giỏ nháp không phải đăng ký đã xác nhận |
| 4 | ED221-01 đang trong danh sách chờ | Chưa được xác nhận ED220 bằng nguồn này | Chờ không phải đã có chỗ |
| 5 | ED221-01 thuộc HK2-2028, ED220-01 thuộc HK1-2028 | Từ chối nếu không có nguồn khác | Không cùng kỳ |
| 6 | An chọn ED220-01 và ED221-02 | Từ chối giỏ theo quy tắc không trùng lịch | Đạt quan hệ song hành nhưng vướng lịch |
| 7 | Bình từng đạt ED231, chỉ xin ED230-01 | Từ chối nếu chưa có miễn yêu cầu đồng thời | Kết quả cũ không thay đồng thời nghiêm ngặt |
| 8 | Bình xin ED230-01 + ED231-03 | Có thể xác nhận cả cặp | Cùng kỳ, cùng đợt, đúng ghép lớp |
| 9 | Bình xin ED230-01 + ED231-04 | Từ chối | Sai đợt và sai ghép lớp |
| 10 | An đang có ED220/ED221, muốn rút ED221, chưa có nguồn khác | Không cho rút riêng theo chính sách mẫu | Làm ED220 mất điều kiện |
| 11 | An muốn rút ED220 nhưng giữ ED221 | Có thể rút ED220 | Quan hệ chỉ một chiều |
| 12 | Lan được duyệt công nhận X thay ED221 trong đúng chương trình | Có thể dùng cho ED220 | Quyết định đã có hiệu lực và quy tắc cho hoàn thành trước |
| 13 | Hồ sơ công nhận của Lan đang chờ | Không dùng làm nguồn đã đạt | Chưa có quyết định |
| 14 | ED221 chưa đạt, đang phúc khảo | Không dùng như kết quả đạt | Phúc khảo chưa có kết quả được công nhận |
| 15 | An chỉ đăng ký thi lại ED221 | Không mặc định đáp ứng ED220 | Lần thi không phải lần đăng ký học hợp lệ |
| 16 | Hai người tranh suất ED221-01 cuối cùng | Tối đa một giỏ được xác nhận nhờ suất này | Chốt chỗ và điều kiện phải nhất quán |
| 17 | Yêu cầu thêm cả ED230/ED231 bị gửi lại do mất kết nối | Không tạo hai bộ lần đăng ký hoặc chiếm hai suất | Xử lý lặp phải trả đúng kết quả giao dịch đã chốt |
| 18 | ED221-01 bị hủy sau khi ED220 đã xác nhận | Phát hiện ảnh hưởng và đưa vào quy trình xử lý | Không giữ im lặng hoặc tự tạo điểm đạt |
| 19 | ED220 có điểm dự kiến đạt, sinh viên xin ED240 | Chưa đủ nếu kết quả chưa được công nhận | ED240 có tiên quyết, không phải song hành |
| 20 | Sinh viên K27 có quy tắc khác | Tra quy tắc K27, không lấy bảng K28 để kết luận | Chương trình theo khóa quyết định phạm vi |

Các ca 2, 8 và 16 cần kiểm chứng cả lúc xét sơ bộ lẫn lúc chốt. Ca 17 kiểm tra kết quả nghiệp vụ: cùng một yêu cầu không được tạo nghĩa vụ hoặc quyền học hai lần chỉ vì truyền lại thông tin.

## Sản phẩm mẫu: Hồ sơ xét một giỏ song hành đầu-cuối

**Bối cảnh và đầu vào.** An thuộc `CT-GD-K28-v1` của Đại học Minh Hòa, đang đăng ký `HK1-2028` theo `ĐKHP-2028.1`. An chưa đạt ED221, chưa có quyết định công nhận thay thế, không có lần đăng ký ED221 đang hiệu lực và gửi yêu cầu `YC-An-01` thêm ED220-01 + ED221-01. Hai lớp đúng kỳ, không trùng lịch; các kiểm tra tín chỉ, quyền đăng ký và thời hạn đều đạt. ED220-01 còn chỗ; ED221-01 còn một suất lúc kiểm tra sơ bộ. Đây là một ca độc lập, không cộng thêm dữ kiện từ bảng ca kiểm chứng.

**Luồng và sản phẩm đầu ra.** Bộ phận đăng ký tiếp nhận giỏ, chọn đúng quy tắc K28, lập trạng thái dự kiến có cả hai lớp, rồi kiểm tra lại nguồn và chỗ tại lúc chốt. Trong nhánh thành công, An được phân bổ suất ED221-01 theo quy tắc của tình huống và cả giỏ được xác nhận. Hồ sơ kết quả hoàn chỉnh cần thể hiện:

| Trường hồ sơ | Giá trị của nhánh thành công |
|---|---|
| Yêu cầu / sinh viên | YC-An-01 / An |
| Phạm vi | Đại học Minh Hòa / CT-GD-K28-v1 / HK1-2028 / ĐKHP-2028.1 |
| Quy tắc áp dụng | ED220 cho phép ED221 đã đạt trước hoặc đăng ký đã xác nhận cùng kỳ |
| Nguồn thực tế | Lần đăng ký mới DK-An-221-01 vào ED221-01, được xác nhận cùng giao dịch |
| Kiểm tra | Cùng kỳ; lịch không trùng; tín chỉ, quyền đăng ký, thời hạn đạt; sức chứa đạt tại lúc chốt |
| Kết quả | DK-An-220-01 vào ED220-01 và DK-An-221-01 vào ED221-01 đều đã xác nhận |
| Bằng chứng cần lưu | Mốc tiếp nhận và mốc chốt thực tế; phiên bản quy tắc; trạng thái nguồn và sức chứa lúc chốt; kết quả phân bổ suất |
| Theo dõi tiếp | Nếu DK-An-221-01 bị rút, đổi hoặc lớp bị hủy, xét lại DK-An-220-01 cùng nguồn thay thế |

Các mốc thời gian trong hồ sơ vận hành phải là thời gian sự kiện thực tế; không điền thời gian dự kiến vào bằng chứng xác nhận. Mã lần đăng ký trên là định danh minh họa của đầu ra, khác mã học phần và mã lớp học phần.

**Bộ tiêu chí nghiệm thu của hồ sơ:**

| Mã | Given – Bối cảnh | When – Sự kiện | Then – Kết quả bắt buộc |
|---|---|---|---|
| SH-01 | An chưa đạt ED221; cả hai lớp đủ điều kiện và chỗ tại lúc chốt | Gửi YC-An-01 | Xác nhận hai lần đăng ký; ED220 dẫn đến đúng lần đăng ký ED221 làm nguồn |
| SH-02 | Một yêu cầu khác đã lấy suất ED221-01 cuối cùng trước khi YC-An-01 chốt | Chốt giỏ của An | Không xác nhận ED220 bằng nguồn ED221 chưa có chỗ; không giữ nửa giỏ phụ thuộc |
| SH-03 | An ở nhánh SH-02 và cơ sở hỗ trợ chờ cả gói | An chọn chờ cả gói | Ghi trạng thái chờ, không ghi hai lớp đã xác nhận; đến lượt phải xét lại điều kiện và chỗ |
| SH-04 | Giỏ đã chốt thành công nhưng kết nối mất trước khi An nhận phản hồi | An gửi lại đúng YC-An-01 | Trả kết quả đã chốt, không tạo thêm lần đăng ký hoặc chiếm thêm suất |
| SH-05 | An đang có cả hai lần đăng ký và chưa có nguồn ED221 khác | An xin rút riêng ED221-01 | Không chốt rút riêng theo chính sách mẫu; giải thích ảnh hưởng tới ED220 và phương án xử lý |

**Ba lựa chọn thiết kế và lý do:**

1. **Đánh giá trạng thái sau giao dịch:** chấp nhận khả năng đăng ký chung khi chưa có ED221 từ trước, nhưng chỉ xác nhận khi nguồn cùng giỏ thực sự được chốt. Nếu chỉ xét trạng thái trước, một giỏ hợp lệ sẽ bị từ chối oan.
2. **Gắn nguồn ở cấp lần đăng ký:** DK-An-221-01 là bằng chứng chính xác hơn mã ED221 chung chung. Khi đổi hoặc hủy lớp, học vụ biết quyết định ED220 nào cần tái xét.
3. **Tách chốt chỗ khỏi kiểm tra sơ bộ:** dấu “đủ điều kiện” chưa bảo đảm còn suất. SH-02 là nhánh biên bắt buộc để tránh giữ ED220 khi ED221 đã hết chỗ; SH-04 bảo vệ cùng một kết quả nghiệp vụ khi gửi lặp.

Nếu An đã có kết quả ED221 được công nhận trước mốc chốt, phải lập lại căn cứ bằng nhánh “đã đạt trước”; không giữ giả một lần đăng ký ED221 thất bại làm bằng chứng. Chỉ kiểm tra điều kiện song hành đạt không tự cho phép bỏ qua lịch, sức chứa ED220 hoặc quyền đăng ký.

## Bài thực hành

Dùng duy nhất chính sách giả định `ĐH Minh Hòa / ĐKHP-2028.1` và chương trình `CT-GD-K28-v1` đã nêu. Năm bài độc lập, tăng dần từ phân loại nguồn đến thiết kế tái xét; các điều kiện không nêu được giả định đã đạt. Không cộng dồn suất hoặc hồ sơ của bài này vào bài khác.

### Bài 1. Phân loại nguồn đáp ứng

Hà đã có kết quả ED221 được công nhận đạt từ kỳ trước; Huy chỉ có lịch thi lại ED221 trong HK1-2028; Hoa có lần đăng ký ED221-01 đã xác nhận trong HK1-2028. Cả ba xin ED220-01, lớp còn chỗ và không trùng lịch. Bình đã đạt ED231 từ kỳ trước nhưng xin riêng ED230-01, không có miễn đồng thời. Lập bảng bốn sinh viên với cột nguồn đáp ứng, kết luận về điều kiện song hành và lý do; không suy từ lần thi thành lần đăng ký.

### Bài 2. Song hành và tranh suất

- An và Bình đều chưa có kết quả ED221.
- Cả hai gửi giỏ ED220-01 + ED221-01.
- ED220-01 đủ chỗ cho cả hai, ED221-01 chỉ còn một suất.
- Bộ phận đăng ký xác nhận An là người được chốt suất ED221-01 trước theo quy tắc phân bổ của tình huống.

Hãy lập bảng trạng thái được phép của từng học phần trong hai giỏ. Có được xác nhận riêng ED220 cho Bình không? Nếu Bình vào danh sách chờ ED221, điều đó thay đổi câu trả lời thế nào? Đầu ra phải phân biệt đã xác nhận, chờ và chưa đăng ký.

### Bài 3. Học đồng thời và công nhận tín chỉ

- Lan đã có quyết định công nhận tín chỉ thay ED231 trong chương trình đang áp dụng.
- Lan muốn đăng ký ED230-01 mà không đăng ký ED231-03.
- Lan chưa có quyết định miễn yêu cầu đồng thời và chưa rõ cơ chế học lại môn đã được công nhận.

Hãy lập phiếu xử lý nêu điều gì đã được công nhận, điều gì vẫn chưa được đáp ứng và bộ phận nào cần giải quyết. Có nên tự thêm ED231-03 cho Lan không? Ghi rõ bằng chứng còn thiếu trước khi có thể xác nhận ED230-01.

### Bài 4. Đổi lớp làm mất tính hợp lệ

- Minh đang được xác nhận ED220-01 và ED221-01, chưa từng đạt ED221.
- Minh muốn chuyển sang ED221-02.
- Không có ngoại lệ trùng lịch và không có lớp ED221 nào khác.

Hãy mô tả trạng thái trước, trạng thái dự kiến sau đổi và kết quả xử lý trong ba dòng quyết định. Nếu việc thêm ED221-02 thất bại, trạng thái ED221-01 nên thế nào? Nêu lý do từ chối cụ thể để Minh biết vấn đề là lịch, không phải mã học phần.

### Bài 5. Thiết kế tái xét sau hủy lớp và phúc khảo

Mai có ED220-01 và ED221-01 đã xác nhận; ED221-01 là nguồn duy nhất đang dùng cho ED220. Cơ sở đào tạo hủy ED221-01. Lớp thay thế duy nhất ED221-02 trùng lịch ED220-01, không có ngoại lệ lịch. Mai có kết quả ED221 ở lần học trước đang chưa đạt và đang phúc khảo. Sau khi phát hiện hủy lớp nhưng trước hạn xử lý, một quyết định phúc khảo có hiệu lực công nhận kết quả cũ thành đạt; đây là giả định riêng của bài 5, không dùng kết quả dự kiến.

Thiết kế bảng bốn mốc: trước hủy lớp, ngay sau hủy lớp, khi phúc khảo còn chờ, khi quyết định đạt có hiệu lực. Mỗi mốc nêu nguồn, kết luận về điều kiện, hành động và bằng chứng. Đề xuất ít nhất hai tiêu chí nghiệm thu để không tự tạo điểm đạt, không tự chuyển sang lớp trùng lịch và không âm thầm sửa lịch sử quyết định.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** Hà đáp ứng nhờ kết quả ED221 đã được công nhận; Hoa đáp ứng nhờ lần đăng ký ED221-01 đã xác nhận cùng kỳ. Huy không có nguồn hợp lệ chỉ từ lịch thi lại, vì lần thi không phải lần đăng ký học hoặc kết quả đã đạt. Bình chưa đáp ứng ED230 vì quan hệ ED230/ED231 bắt buộc đồng thời đúng cặp, không có nhánh dùng kết quả cũ. Các kết luận chỉ áp dụng cho điều kiện đang xét; vẫn cần kiểm tra các điều kiện khác.

**Bài 2.** An có thể được xác nhận cả hai học phần nếu các điều kiện khác đều đạt. Bình không có nguồn đáp ứng ED221 nên không được xác nhận riêng ED220; hai lớp trong giỏ của Bình chưa được xác nhận nhờ yêu cầu này. Bình vào danh sách chờ ED221 cũng chưa tạo nguồn đáp ứng. Có thể chờ cả gói nếu trường hỗ trợ, hoặc chỉ chờ ED221 với ED220 chưa được đăng ký; không được mô tả là đã có cả hai. Lý do là một suất ED221 không thể làm nguồn đang học cho hai sinh viên.

**Bài 3.** Lan đã được công nhận tín chỉ ED231, nhưng chưa được miễn yêu cầu học đồng thời của ED230. Hồ sơ cần chuyển cơ quan có thẩm quyền về chương trình/học vụ để quyết định miễn, thay thế hoặc xác định cơ chế tham gia được phép. Không tự đăng ký lại ED231-03, vì quyền học lại và cách ghi nhận tín chỉ chưa được xác định. Cần quyết định có hiệu lực về yêu cầu đồng thời hoặc một phương án tham gia cặp hợp lệ, rồi kiểm tra các điều kiện vận hành; chỉ quyết định công nhận tín chỉ không đủ để suy ra mọi loại miễn trừ.

**Bài 4.** Trước đổi: có nguồn song hành hợp lệ và lịch không trùng. Sau đổi dự kiến: vẫn có cùng học phần bổ trợ nhưng lịch ED221-02 trùng ED220-01 từ 09:00 đến 10:00 trong dữ liệu mẫu. Kết quả: từ chối giao dịch đổi do trùng lịch, giữ nguyên ED221-01 đã xác nhận. Không rút lớp cũ trước rồi để hệ thống thất bại khi thêm lớp mới, vì điều đó làm ED220 mất nguồn dù sinh viên chưa đổi thành công.

**Bài 5.** Có thể lập bảng như sau:

| Mốc | Nguồn / kết luận | Hành động và bằng chứng |
|---|---|---|
| Trước hủy | ED221-01 đã xác nhận, đáp ứng nhánh đang học | Giữ hồ sơ xác nhận ban đầu và nguồn đã dùng |
| Ngay sau hủy | Nguồn lớp bị hủy, chưa có nguồn khác | Đánh dấu cần tái xét, chuyển học vụ xử lý; lưu sự kiện hủy, không tự hủy điểm hoặc tự xóa ED220 |
| Phúc khảo còn chờ | Kết quả cũ vẫn chưa đạt, chưa khôi phục điều kiện | Không chuyển sang ED221-02 vì trùng lịch; theo dõi hồ sơ, thẩm quyền và hạn xử lý |
| Quyết định đạt có hiệu lực | Kết quả ED221 được công nhận đáp ứng nhánh đã đạt trước của ED220 | Tái xét, ghi quyết định và thời điểm biết kết quả; kết luận lại điều kiện song hành mà không tạo đăng ký mới |

Tiêu chí nghiệm thu: (1) khi chỉ có hồ sơ phúc khảo chờ, không đổi kết quả thành đạt và không đánh dấu nguồn hợp lệ; (2) khi quyết định đạt có hiệu lực, tạo hồ sơ tái xét dẫn nguồn mới, vẫn giữ hồ sơ quyết định ban đầu; (3) không tự thêm ED221-02 trùng lịch. Chính sách mẫu không nêu trạng thái hành chính cuối cùng khi hủy lớp nên học vụ phải quyết định phần xử lý còn lại; không tự suy ra ED220 đã bị rút hoặc đã được phục hồi suất.

</details>

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dùng từ “song hành” mà không định nghĩa | Hai người hiểu khác nhau về việc đã đạt từ kỳ trước, dẫn đến chấp nhận hoặc từ chối sai | Ghi rõ “đã đạt trước hoặc đăng ký cùng kỳ” như ED220, hay “bắt buộc đồng thời” như ED230 |
| Lấy danh mục mới nhất áp cho mọi khóa | Làm thay đổi quyền và nghĩa vụ không đúng chương trình của sinh viên | Tra CT-GD-K28-v1 cho K28; chỉ chuyển phiên bản khi có quyết định chuyển tiếp |
| Coi cùng kỳ là cùng đợt hoặc cùng lịch | ED231-04 cùng kỳ nhưng khác đợt; đăng ký có thể sai thời gian hoặc trùng giờ | Kiểm tra mã kỳ, mã đợt và xung đột lịch riêng; không dùng một cờ “cùng kỳ” thay cả ba |
| Coi mọi lớp cùng mã thay thế được nhau | Bỏ mất cặp lớp hoặc nhóm thực hành cần phối hợp | Đối chiếu cặp ED230-01/ED231-03; không thay bằng ED231-04 chỉ vì cùng học phần |
| Dùng giỏ nháp, danh sách chờ hoặc lần thi như đăng ký hợp lệ | Những đối tượng này không bảo đảm quyền học và chỗ, tạo nguồn đáp ứng giả | Chỉ dùng lần đăng ký được xác nhận theo chính sách; tách loại bản ghi và trạng thái |
| Xét cặp bắt buộc từng môn một | Từ chối giỏ đúng hoặc tạo một nửa giỏ sai | Xét trạng thái sau giao dịch, xác nhận cặp ED230/ED231 trọn gói hoặc không chốt |
| Xác nhận học phần đích trước khi chốt được học phần bổ trợ | Kiểm tra sơ bộ không bảo đảm suất cuối còn tồn tại | Tái kiểm và chốt nguồn cùng sức chứa; mất suất ED221 thì không giữ ED220 nhờ nguồn này |
| Cho rút học phần bổ trợ mà không xét phụ thuộc | Lần đăng ký còn lại mất điều kiện trong kỳ | Xác định lần đăng ký bị ảnh hưởng, nguồn thay thế và phương án rút nhóm hoặc ngoại lệ đúng thẩm quyền |
| Tự hủy điểm khi học phần bổ trợ bị trượt | Nhầm điều kiện đăng ký với quy tắc công nhận kết quả | Tra chính sách đánh giá có hiệu lực; không suy từ trượt ED221 thành hủy điểm ED220 |
| Coi công nhận tín chỉ là miễn mọi điều kiện | Mở rộng sai phạm vi quyết định, bỏ qua đồng thời nghiêm ngặt | Lưu riêng quyết định công nhận ED231 và quyết định miễn đồng thời nếu được cấp |
| Dùng phúc khảo chưa chốt như kết quả đạt | Yêu cầu sửa điểm chưa phải quyết định, có thể cho đăng ký sai | Chỉ dùng kết quả được công nhận có hiệu lực; khi thay đổi thì tái xét và giữ lịch sử |
| Dùng một cờ ngoại lệ không giới hạn | Miễn học thuật bị dùng để vượt chỗ, trùng lịch hoặc đăng ký muộn | Ghi loại ngoại lệ, người duyệt, đối tượng, thời hạn và phạm vi; kiểm tra các ràng buộc chưa được miễn |

## Câu hỏi tự kiểm tra

1. Vì sao quan hệ ED220 yêu cầu ED221 không tự buộc người chỉ học ED221 phải học ED220?
2. “Đã đạt ED231” và “đã được miễn yêu cầu đồng thời ED231” khác nhau thế nào khi xét ED230?
3. Tại sao hai giỏ đều đạt kiểm tra sơ bộ vẫn không được cùng xác nhận khi học phần bổ trợ chỉ còn một suất?
4. Một sinh viên rút rồi đăng ký học lại cùng học phần ở kỳ mới có thể dùng định danh lần đăng ký cũ làm nguồn không? Vì sao?
5. Nếu phúc khảo được duyệt sau hạn đăng ký, kết quả đạt có tự khôi phục chỗ học không?
6. Cần lưu gì để giải thích một quyết định dùng đúng dữ liệu lúc chốt nhưng nguồn đáp ứng bị sửa sau đó?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Quan hệ ED220 → ED221 chỉ một chiều: ED220 phụ thuộc ED221, còn ED221 có thể học độc lập. Chỉ quan hệ ngược hoặc quy tắc nhóm được ban hành mới tạo nghĩa vụ chiều còn lại.
2. Đã đạt xác nhận kết quả học tập; miễn đồng thời thay đổi một yêu cầu tham gia theo phạm vi quyết định. ED230 yêu cầu đăng ký đúng cặp cùng đợt nên kết quả cũ không tự thay quyết định miễn.
3. Kiểm tra sơ bộ chưa chốt chỗ và dữ liệu có thể đổi trước xác nhận. Tại mốc chốt, chỉ một giỏ có nguồn ED221 đã được phân bổ suất; giỏ còn lại không được xác nhận ED220 dựa trên nguồn thất bại.
4. Không. Lần cũ đã rút không còn hiệu lực; lần học lại có định danh, trạng thái và kỳ riêng. Cần kiểm tra lần mới có cùng phạm vi thời gian với học phần đích không.
5. Không. Kết quả mới chỉ có thể đáp ứng điều kiện học thuật; đăng ký muộn, phục hồi suất và sức chứa phải được xử lý theo quy định riêng. Không tự lấy chỗ của sinh viên khác.
6. Lưu cơ sở, chương trình của khóa, phiên bản chính sách, thời điểm chốt, nguồn cụ thể và bằng chứng trạng thái có hiệu lực lúc đó; liên kết sự kiện thay đổi và hồ sơ tái xét sau này. Chỉ lưu liên kết tới dữ liệu mới nhất sẽ làm mất căn cứ lịch sử.

</details>

## Checklist nghiệm thu

- [ ] Mỗi quan hệ nêu rõ cơ sở đào tạo, chương trình theo khóa và phiên bản chính sách đang áp dụng.
- [ ] Có phân biệt tiên quyết, song hành cho hoàn thành trước và đồng thời nghiêm ngặt bằng nguồn được chấp nhận.
- [ ] Mã học phần, mã lớp, kỳ học, lần đăng ký và lần thi không bị dùng thay thế cho nhau.
- [ ] Điều kiện cùng kỳ, cùng đợt và cặp lớp được kiểm tra riêng với xung đột lịch.
- [ ] Giỏ nháp, danh sách chờ, lớp bị hủy và lần đăng ký đã rút không được dùng làm nguồn đã xác nhận.
- [ ] Giỏ thêm/đổi/rút được xét trên trạng thái dự kiến; đổi thất bại giữ nguyên lớp cũ.
- [ ] Ca tranh suất cuối không thể xác nhận hai giỏ bằng một suất bổ trợ hoặc giữ nửa nhóm phụ thuộc.
- [ ] Danh sách chờ có cách tái xét toàn bộ điều kiện và chỗ trước khi xác nhận, không chỉ chuyển trạng thái.
- [ ] Phúc khảo và công nhận tín chỉ chỉ có tác dụng khi được phê duyệt, đúng phạm vi và mốc hiệu lực.
- [ ] Rút hoặc hủy nguồn kích hoạt xác định các lần đăng ký phụ thuộc và xử lý đúng thẩm quyền, không tự tạo điểm đạt.
- [ ] Mỗi ngoại lệ có loại, người duyệt, đối tượng và phạm vi; miễn học thuật không tự miễn lịch hoặc sức chứa.
- [ ] Hồ sơ lưu được nguồn lúc chốt, kết quả xử lý yêu cầu lặp và lịch sử tái xét mà không ghi đè căn cứ cũ.

## 16. Kết luận

Phân tích học phần song hành không dừng ở việc nối hai mã học phần. Cần xác định đúng ý nghĩa học thuật, chương trình của từng khóa, phạm vi thời gian, trạng thái được chấp nhận và cặp lớp nếu có.

Một mô hình tốt phải giải thích được cả hai thời điểm: **vì sao được đăng ký lúc đầu** và **điều gì xảy ra khi nguồn đáp ứng thay đổi**. Kết quả đã đạt, lần đăng ký đang hiệu lực, danh sách chờ và lần thi phải được phân biệt; công nhận tín chỉ và phúc khảo chỉ có tác dụng trong phạm vi quyết định được công nhận. Mọi kết luận cuối cùng cần truy về đúng cơ sở đào tạo và phiên bản chính sách, thay vì dựa vào một định nghĩa “song hành” chung chung.

## Tài liệu tham khảo

Các nguồn chính thống dưới đây dùng để đối chiếu cách công bố yêu cầu của từng cơ sở; không nguồn nào ban hành chính sách giả định ĐKHP-2028.1. Khi triển khai thật, phải dùng danh mục đúng năm và văn bản học vụ được cơ sở đào tạo đó áp dụng.

1. [MIT Course Catalog — Subjects](https://catalog.mit.edu/subjects/).
   Tra cách danh mục giải thích và trình bày prerequisites/corequisites của subject, giúp phân biệt yêu cầu học trước với yêu cầu học đồng thời theo cách dùng của MIT.
2. [Georgia Tech, Woodruff School — Pre/Corequisites for ME Courses](https://me.gatech.edu/precorequisites-me-courses).
   Tra ví dụ bảng tách học phần đích, prerequisites và corequisites; đối chiếu cách công bố danh sách nhiều học phần liên quan thay vì chỉ ghi một nhãn “song hành”.
3. [Cornell Class Roster — ENGRD 2720, Fall 2026](https://classes.cornell.edu/browse/roster/FA26/class/ENGRD/2720).
   Tra ví dụ có cả prerequisites và corequisites cùng thông tin kỳ mở, lớp lecture/discussion; dùng để phân biệt điều kiện cấp học phần với cấu trúc các lớp được tổ chức trong một kỳ cụ thể.
