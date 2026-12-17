# Cảnh báo nhiều kỳ liên tiếp theo phiên bản quy chế

> **Trọng tâm bài học:** Xác định chuỗi cảnh báo từ kết quả từng kỳ đã có căn cứ, không đếm các lần đăng ký hay lần thi. **Nguyên tắc cốt lõi:** Mỗi mắt xích và mỗi lần nối chuỗi phải truy về đúng cơ sở, hồ sơ theo học, chương trình áp dụng cho khóa và phiên bản quy chế; thiếu căn cứ thì giữ chờ, không tự suy thành quyết định học vụ.

## Mục tiêu học tập

- Phân biệt kết quả cảnh báo kỳ, trạng thái chuỗi và quyết định học vụ với học phần, lớp học phần, lần đăng ký và lần thi.
- Lựa chọn phiên bản quy chế và điều khoản chuyển tiếp theo cơ sở, khóa, chương trình và kỳ xét thay vì ngày chạy tính toán.
- Tính chuỗi qua bốn tác động `INCREMENT`, `RESET`, `SKIP_PRESERVE`, `HOLD` và giải thích các kỳ đóng góp hoặc bị bỏ qua.
- Thiết kế hồ sơ kết luận có đủ mắt xích, nguồn dữ liệu, phiên bản và hành động được phép để tái hiện kết quả.
- Kiểm chứng ảnh hưởng của phúc khảo hoặc công nhận tín chỉ đến chuỗi phía sau, đồng thời giữ lịch sử và tránh tạo hồ sơ trùng.

## 1. Bài toán nghiệp vụ

Một học viên có thể bị cảnh báo học tập trong một kỳ vì kết quả thấp. Tuy nhiên, “bị cảnh báo ba kỳ liên tiếp” là kết luận khác: hệ thống phải xét một chuỗi kỳ, xác định kỳ nào được tính, áp dụng quy chế nào cho từng kỳ và quyết định chuỗi có bị ngắt hay không.

Trong phân tích quản lý đào tạo từ tuyển sinh đến tốt nghiệp, chuỗi cảnh báo ảnh hưởng đến tư vấn học tập, kế hoạch đăng ký học phần, lộ trình hoàn thành chương trình và có thể dẫn đến hồ sơ xem xét xử lý học vụ. Vì vậy, không thể chỉ đếm số dòng có nhãn “cảnh báo”.

Bài học tập trung vào bốn câu hỏi:

1. Kết quả kỳ nào đủ điều kiện để trở thành một mắt xích của chuỗi?
2. “Liên tiếp” có nghĩa là liên tiếp trên lịch đào tạo hay liên tiếp trong các kỳ học viên phải được xét?
3. Khi quy chế thay đổi, kết quả cảnh báo đã có được giữ, chuyển đổi hay tính lại?
4. Khi điểm hoặc quyết định học vụ thay đổi, làm thế nào cập nhật chuỗi mà vẫn giải thích được quyết định trước đây?

> Các phiên bản, mã cơ sở, điểm và ngưỡng trong bài đều là dữ liệu minh họa. Đây không phải trích dẫn quy định hiện hành của một cơ sở giáo dục. Khi triển khai thực tế phải lấy ngưỡng, thẩm quyền và điều khoản chuyển tiếp từ văn bản đã được cơ sở phê duyệt.

## 2. Phân biệt đúng đối tượng trước khi đếm

### 2.1. Kỳ xét không phải lần đăng ký hay lần thi

| Đối tượng | Ý nghĩa trong bài toán cảnh báo |
|---|---|
| Học phần | Đơn vị kiến thức của chương trình, có mã và số tín chỉ theo phiên bản phù hợp |
| Lớp học phần | Một lần tổ chức giảng dạy học phần, gắn với kỳ, lịch và đơn vị tổ chức |
| Lần đăng ký | Việc một học viên đăng ký vào một lớp học phần; có thể có trạng thái hủy, rút, hoàn thành hoặc không đủ điều kiện |
| Lần thi/đánh giá | Một lần đánh giá của một lần đăng ký; thi lại không mặc nhiên tạo thêm kỳ xét |
| Kỳ đào tạo | Mốc trên lịch của cơ sở, ví dụ kỳ chính hoặc kỳ hè |
| Kỳ xét cảnh báo | Mốc mà quy chế yêu cầu đánh giá học vụ; có thể không bao gồm mọi kỳ đào tạo |
| Kết quả cảnh báo kỳ | Kết luận cho một học viên trong một phạm vi đào tạo tại một kỳ xét |
| Chuỗi cảnh báo | Kết quả tích lũy qua các kỳ xét có thứ tự theo quy tắc liên tiếp |

Ví dụ, học viên đăng ký lại học phần X ở kỳ sau và thi hai lần trong kỳ đó. Đây có thể là hai lần đăng ký ở hai kỳ, mỗi lần có các lần đánh giá riêng; không phải bốn kỳ cảnh báo. Kết quả thi nào được dùng, học phần học lại thay thế điểm ra sao và tín chỉ nào được tính phải do chính sách kết quả học tập quy định trước khi tổng hợp cảnh báo.

### 2.2. Phạm vi của một chuỗi

Một khóa chuỗi có thể gồm:

`cơ sở quản lý học vụ + hồ sơ theo học/chương trình + loại chuỗi cảnh báo`

“Hồ sơ theo học” phân biệt một người đang học hai chương trình. Không cộng cảnh báo của hai chương trình chỉ vì cùng mã cá nhân. Cũng không tự tách hoặc nối chuỗi khi học viên chuyển cơ sở, chuyển chương trình hay chuyển hình thức đào tạo.

Cần xác định rõ:

- Cơ sở nào có thẩm quyền xét và ban hành kết luận?
- Đơn vị tổ chức lớp học phần có đồng thời là đơn vị quản lý học vụ không?
- Chương trình liên kết hoặc học phần học tại cơ sở khác được đưa vào kết quả nào?
- Khi chuyển hồ sơ, có tiếp nhận lịch sử cảnh báo của nơi cũ không? Nếu có, tiếp nhận theo văn bản và ánh xạ kỳ nào?

Mã cơ sở và phạm vi hồ sơ phải đi cùng dữ liệu. Một mã phiên bản như “2028” đứng riêng không đủ xác định quy chế.

## 3. Tách kết quả của từng kỳ khỏi trạng thái của cả chuỗi

### 3.1. Kết quả kỳ

Một kết quả kỳ nên biểu đạt ít nhất:

- Kỳ và phạm vi hồ sơ được xét.
- Tình trạng được xét: đủ điều kiện, không thuộc diện xét, tạm giữ do thiếu dữ liệu.
- Kết luận: cảnh báo hoặc không cảnh báo, kèm cấp độ nếu quy chế có phân cấp.
- Các tiêu chí đạt hoặc vi phạm.
- Phiên bản quy chế, điều khoản và ảnh chụp dữ liệu tính toán.
- Trạng thái dự thảo, đã chốt hoặc bị thay thế.

Không nên dùng cùng một giá trị “không cảnh báo” cho cả học viên đạt yêu cầu và học viên chưa có đủ điểm. Hai trường hợp này tạo tác động rất khác lên chuỗi.

### 3.2. Trạng thái chuỗi

Trạng thái chuỗi trả lời:

- Độ dài chuỗi xác định tại kỳ hiện tại là bao nhiêu?
- Chuỗi bắt đầu ở kỳ nào?
- Các kết quả kỳ nào tạo thành chuỗi?
- Kỳ nào được bỏ qua, kỳ nào làm ngắt chuỗi?
- Chuỗi có chắc chắn hay đang chờ giải quyết dữ liệu trước đó?
- Chuỗi chạm ngưỡng hành động nào theo quy chế áp dụng?

Số kỳ cảnh báo trong toàn bộ quá trình học khác số kỳ cảnh báo liên tiếp. Chuỗi `Cảnh báo → Đạt → Cảnh báo` có hai lần cảnh báo trong lịch sử nhưng độ dài chuỗi ở kỳ cuối chỉ là một, nếu kỳ đạt là kỳ ngắt chuỗi theo quy chế.

### 3.3. Hành động học vụ là lớp quyết định tiếp theo

Phải phân biệt:

1. **Dấu hiệu rủi ro:** hệ thống tính toán thấy có thể vi phạm.
2. **Kết quả cảnh báo kỳ:** kết luận của đợt xét, có trạng thái và căn cứ.
3. **Ngưỡng chuỗi:** ví dụ đạt số kỳ cần chuyển sang xem xét.
4. **Quyết định học vụ:** văn bản hoặc quyết định do người có thẩm quyền ban hành.

Chạm ngưỡng chuỗi không được tự suy thành buộc thôi học. Nếu quy chế yêu cầu hội đồng, kiểm tra ngoại lệ, thông báo hoặc quyền giải trình thì hệ thống phải đưa hồ sơ đến đúng bước đó.

## 4. Một phiên bản quy chế phải trả lời những gì?

### 4.1. Nhận diện và lựa chọn phiên bản

Một bộ chính sách có thể được nhận diện bằng:

| Thành phần | Nội dung cần lưu |
|---|---|
| Cơ sở ban hành | Mã cơ sở và đơn vị có thẩm quyền |
| Văn bản và phiên bản | Mã quyết định, phiên bản, trạng thái phê duyệt |
| Phạm vi áp dụng | Bậc học, chương trình, khóa tuyển sinh, hình thức đào tạo và các điều kiện khác |
| Hiệu lực nghiệp vụ | Từ kỳ/ngày nào, đến kỳ/ngày nào, theo điều khoản của văn bản |
| Thời điểm công bố | Khi cơ sở ban hành hoặc công bố văn bản |
| Thời điểm hệ thống biết | Khi phiên bản được ghi nhận vào hệ thống |
| Điều khoản chuyển tiếp | Cách xử lý học viên và lịch sử kết quả đã tồn tại |
| Quy tắc xét | Dữ liệu đầu vào, ngưỡng, làm tròn, loại kỳ, chuỗi và hành động |

Ngày tính toán không mặc nhiên quyết định phiên bản. Một đợt xét thực hiện muộn vẫn có thể phải dùng quy chế của kỳ và khóa tương ứng. Ngược lại, văn bản mới có thể quy định phạm vi hồi tố cụ thể. Không lấy “phiên bản mới nhất trong cơ sở dữ liệu” để áp cho tất cả học viên.

Nếu có hai phiên bản cùng khớp mà không có quy tắc ưu tiên, đó là xung đột chính sách cần giải quyết. Không tự chọn bản có ngày tạo mới hơn.

### 4.2. Định nghĩa kết quả cảnh báo

Quy chế cần chỉ rõ từng tiêu chí và cách kết hợp. Ví dụ minh họa:

- Điểm trung bình kỳ dưới một ngưỡng.
- Tín chỉ không đạt vượt một tỷ lệ.
- Điểm trung bình tích lũy không đạt mức yêu cầu của giai đoạn học.
- Các tiêu chí kết hợp bằng “hoặc”, “và”, hay có thứ tự ưu tiên.

Cần định nghĩa mẫu số của tỷ lệ, cách xử lý học phần rút/hủy, điểm chưa hoàn tất, học phần miễn hoặc công nhận và kết quả học lại. Không dùng “tổng tín chỉ” mà không nói đó là tín chỉ đăng ký hợp lệ, tín chỉ được đánh giá hay tín chỉ đã tích lũy.

Nếu không có học phần được tính điểm, điểm trung bình kỳ có thể không xác định. Không tự gán bằng 0 và cũng không tự kết luận đạt. Phải áp dụng nhánh xử lý không có dữ liệu tính điểm của đúng quy chế.

### 4.3. Định nghĩa tính liên tiếp

| Nội dung | Câu hỏi cần được quy chế trả lời |
|---|---|
| Tập kỳ xét | Chỉ kỳ chính hay cả kỳ hè/kỳ phụ? |
| Thứ tự | Dùng lịch đào tạo nào khi hai chương trình có lịch khác nhau? |
| Tạm nghỉ/bảo lưu | Bỏ qua, ngắt chuỗi hay giữ chờ? |
| Không đăng ký học | Có thuộc diện xét không? Lý do nào được miễn? |
| Dữ liệu chưa hoàn tất | Tạm dừng chốt chuỗi hay được chốt có điều kiện? |
| Kỳ không cảnh báo | Luôn ngắt chuỗi hay còn điều kiện phục hồi? |
| Cấp độ cảnh báo | Đếm bất kỳ cấp độ nào hay chỉ cùng một cấp độ? |
| Chuyển quy chế | Giữ, tính lại hay chuyển đổi lịch sử? |
| Hành động | Đạt ngưỡng thì thông báo, tư vấn, hạn chế đăng ký hay chuyển xem xét? |

“Liên tiếp” phải được hiểu từ quy tắc này, không phải từ khoảng cách giữa hai ngày ghi nhận cảnh báo.

## 5. Mô hình xử lý một kỳ trong chuỗi

Một cách phân tích thuận tiện là chuẩn hóa mỗi kỳ thành một trong các tác động:

| Tác động | Điều kiện minh họa | Tác động lên chuỗi |
|---|---|---|
| `INCREMENT` | Kỳ đủ điều kiện, kết quả đã chốt là cảnh báo và được tính vào loại chuỗi | Tăng độ dài thêm 1 |
| `RESET` | Kỳ đã chốt không cảnh báo và quy chế quy định phục hồi chuỗi | Đưa độ dài về 0 |
| `SKIP_PRESERVE` | Kỳ không thuộc diện xét nhưng quy chế cho giữ chuỗi | Không tăng, không ngắt |
| `HOLD` | Thiếu điểm, chưa xác định phiên bản hoặc đang chờ kết luận có ảnh hưởng | Không được coi như đạt hay bỏ qua |
| `TRANSITION` | Có chuyển cơ sở, phạm vi hồ sơ hoặc phiên bản cần điều khoản chuyển tiếp | Áp dụng quy tắc nối trước khi tiếp tục |

Đây là các nhãn mô hình hóa, không phải thuật ngữ bắt buộc của mọi cơ sở.

Một kỳ `SKIP_PRESERVE` vẫn phải xuất hiện trong lịch sử giải thích, cùng lý do và căn cứ. “Không tìm thấy bản ghi cảnh báo” không chứng minh rằng kỳ đó được phép bỏ qua.

Với `HOLD`, có thể tiếp tục tính kết quả riêng của các kỳ sau, nhưng không chốt một độ dài chuỗi phụ thuộc vào kỳ còn thiếu. Nếu có một kỳ `RESET` đã xác nhận ở phía sau thì chuỗi sau kỳ đó có thể xác định độc lập; phần lịch sử trước đó vẫn phải giữ trạng thái chưa giải quyết.

Sơ đồ dưới đây mô tả một vòng xét kỳ; không biến trạng thái chờ thành một số đếm chắc chắn:

```mermaid
flowchart TD
    A["Chọn cơ sở, hồ sơ, chương trình theo khóa và kỳ xét"] --> B["Chọn phiên bản và căn cứ chuyển tiếp"]
    B --> C{"Đủ căn cứ chính sách và dữ liệu?"}
    C -->|Không| D["HOLD: ghi phụ thuộc chưa xác định"]
    C -->|Có| E{"Tác động kỳ theo quy chế?"}
    E -->|Cảnh báo được tính| F["INCREMENT: tăng nếu chuỗi đầu vào đã xác định"]
    E -->|Không cảnh báo, được ngắt| G["RESET: đưa chuỗi về 0"]
    E -->|Được miễn và giữ chuỗi| H["SKIP_PRESERVE: giữ trạng thái và căn cứ"]
    D --> I["Lưu kết quả kỳ, trạng thái chuỗi và phiên bản"]
    F --> I
    G --> I
    H --> I
    I --> J{"Chuỗi đã xác định và chạm ngưỡng?"}
    J -->|Có| K["Chuyển hồ sơ xem xét đúng thẩm quyền"]
    J -->|Không| L["Ghi nhận kết quả hoặc yêu cầu bổ sung"]
    K --> M["Xét kỳ kế tiếp theo lịch áp dụng"]
    L --> M
```

Ở nhánh tăng chuỗi, nếu đầu vào vẫn chưa xác định thì lưu phụ thuộc thay vì tăng một giá trị tạm. Nhánh `RESET` chỉ độc lập hóa phần chuỗi phía sau khi căn cứ của chính kỳ ngắt đã đầy đủ.

### 5.1. Khi có nhiều cấp cảnh báo

Giả sử các kỳ lần lượt có cấp A, cấp B, cấp A. Có ít nhất hai cách đếm hợp lệ nếu được quy định:

- Chuỗi “có cảnh báo ở bất kỳ cấp nào”: độ dài có thể là ba.
- Chuỗi “cảnh báo liên tiếp cùng cấp”: chuỗi cấp A ở kỳ cuối có thể chỉ là một.

Không mặc định cấp B làm ngắt chuỗi của A hay được coi là tiếp tục chuỗi A. Bảng ánh xạ cấp độ và loại chuỗi phải thuộc phiên bản chính sách.

## 6. Nối chuỗi qua phiên bản quy chế

### 6.1. Ba phương án không thể trộn tùy ý

**Giữ kết quả lịch sử:** kết quả các kỳ cũ vẫn được xác định bằng quy chế cũ; phiên bản mới chỉ quyết định kết quả từ thời điểm có hiệu lực. Điều khoản chuyển tiếp cho biết các cảnh báo cũ có được tính tiếp vào chuỗi mới không.

**Tính lại lịch sử theo phạm vi được phép:** văn bản cho phép hoặc yêu cầu xét lại một số kỳ bằng quy tắc mới. Hệ thống tạo kết quả thay thế, giữ được bản cũ và căn cứ thay đổi. Không hồi tố toàn bộ chỉ vì thay đổi ngưỡng.

**Chuyển đổi trạng thái chuỗi:** phiên bản mới quy định một ánh xạ, chẳng hạn một nhóm cảnh báo cũ được tiếp nhận thành trạng thái đầu vào của hệ thống cấp độ mới. Ánh xạ cần có phạm vi, phiên bản và lý do; không phải sửa tên cấp độ trên bản ghi cũ.

Cũng có thể có điều khoản yêu cầu bắt đầu chuỗi mới. Chỉ được ngắt như vậy khi có căn cứ, không phải vì phần mềm vừa nâng cấp.

### 6.2. Tách hai loại quy tắc

Có thể cần hai tham chiếu khác nhau:

- **Quy tắc kết quả kỳ:** quyết định kỳ đó có cảnh báo hay không.
- **Quy tắc chuỗi và chuyển tiếp:** quyết định cách kết quả kỳ tham gia chuỗi, ngưỡng hành động ở kỳ hiện tại và cách nối với lịch sử.

Ví dụ, kết quả kỳ 1 được tính theo V1, kết quả kỳ 2 theo V2. Điều khoản chuyển tiếp của V2 có thể cho phép nối hai cảnh báo này. Không được gắn toàn bộ chuỗi là “tính bằng V2” rồi làm mất nguồn gốc của kỳ 1.

### 6.3. Ma trận chuyển tiếp tối thiểu

| Từ → đến | Dữ liệu được tiếp nhận | Cách nối | Khi thiếu căn cứ |
|---|---|---|---|
| V1 → V2 cùng cơ sở | Kết quả cảnh báo đã chốt theo V1 | Theo điều khoản của V2 hoặc văn bản chuyển tiếp | Giữ hồ sơ chờ xử lý |
| Cơ sở A → cơ sở B | Kết quả được B công nhận | Theo quy định tiếp nhận và ánh xạ kỳ | Không tự cộng chuỗi |
| Chương trình X → Y | Lịch sử thuộc hồ sơ cũ | Theo quyết định chuyển chương trình | Không gộp theo mã cá nhân |
| Cấp độ cũ → cấp độ mới | Cấp độ và căn cứ cũ | Theo bảng chuyển đổi được phê duyệt | Không suy từ tên giống nhau |

## 7. Sản phẩm mẫu: thay quy chế giữa chuỗi

### 7.1. Dữ kiện

Cơ sở giả định `CS-A`, hồ sơ theo học `HS-2407`, chương trình `CT-X`. Lịch xét có thứ tự K1, K2, K3, K4, K5.

Hồ sơ thuộc khóa 2024, áp dụng chương trình `CT-X/2024`; A1 và A2 trong ví dụ đều bao phủ đúng nhóm này. Danh mục học phần, số tín chỉ và kết quả được tiếp nhận phải đối chiếu chương trình áp dụng cho khóa trước khi hình thành ĐTBK. Phiên bản chương trình không thay thế phiên bản quy chế cảnh báo.

Để tập trung vào chuỗi, ví dụ chỉ dùng **điểm trung bình kỳ đã chốt**, ký hiệu ĐTBK, làm tiêu chí cảnh báo. Mọi học phần được tính trong ví dụ đã có kết quả hợp lệ; không có tiêu chí cảnh báo khác.

| Nội dung | Phiên bản A1 | Phiên bản A2 |
|---|---|---|
| Phạm vi | CS-A, CT-X, hồ sơ thuộc nhóm minh họa | Cùng phạm vi minh họa |
| Kỳ áp dụng | K1 đến K3 | Từ K4 |
| Cảnh báo kỳ | ĐTBK < 2,00 | ĐTBK < 2,20 |
| Kỳ tạm nghỉ đã được duyệt | Bỏ qua và giữ chuỗi | Bỏ qua và giữ chuỗi |
| Kỳ đủ điều kiện, không cảnh báo | Ngắt chuỗi | Ngắt chuỗi |
| Ngưỡng chuyển xem xét | Chuỗi đạt 3 kỳ cảnh báo | Chuỗi đạt 3 kỳ cảnh báo |

Điều khoản chuyển tiếp A1 → A2 trong ví dụ quy định:

- Giữ kết quả đã chốt của các kỳ A1, không xét lại bằng ngưỡng 2,20.
- Cảnh báo đã chốt theo A1 được nối với cảnh báo theo A2 trong cùng phạm vi hồ sơ.
- Kỳ tạm nghỉ hợp lệ không tăng và không ngắt chuỗi.
- Đạt ngưỡng 3 chỉ tạo hồ sơ xem xét; quyết định tiếp theo phải qua bước có thẩm quyền.

Các điểm trung bình được cung cấp là giá trị chính thức để so sánh; ví dụ không thực hiện thêm bước làm tròn.

### 7.2. Kết quả theo dòng thời gian

| Kỳ | Phiên bản/kết quả đầu vào | Kết quả kỳ | Tác động | Độ dài sau kỳ |
|---|---|---|---|---:|
| K1 | A1; ĐTBK 2,10 | Không cảnh báo | RESET | 0 |
| K2 | A1; ĐTBK 1,80 | Cảnh báo | INCREMENT | 1 |
| K3 | A1; tạm nghỉ đã duyệt | Không thuộc diện xét | SKIP_PRESERVE | 1 |
| K4 | A2; ĐTBK 2,10 | Cảnh báo | INCREMENT | 2 |
| K5 | A2; ĐTBK 2,15 | Cảnh báo | INCREMENT | 3 |

Chuỗi ở K5 gồm **K2, K4, K5**. K3 nằm giữa nhưng được phép bỏ qua theo quy chế. Không gọi K3 là một kỳ cảnh báo, dù độ dài được bảo lưu qua kỳ này.

K1 không bị chuyển thành cảnh báo khi triển khai A2. Nếu lấy ngưỡng mới xét lại K1 mà không có căn cứ hồi tố, hệ thống sẽ thay đổi lịch sử trái điều khoản chuyển tiếp.

Hồ sơ giải thích ở K5 phải chỉ ra:

- K2 được kết luận theo A1.
- K4 và K5 được kết luận theo A2.
- Quy tắc nối A1 → A2 cho phép cộng tiếp.
- K3 được bỏ qua theo quyết định tạm nghỉ hợp lệ.
- Hành động sinh ra là hồ sơ xem xét, chưa phải quyết định xử lý cuối cùng.

### 7.3. Khi sửa kết quả K4

Sau đợt phúc khảo hợp lệ, ĐTBK chính thức của K4 được thay từ 2,10 thành 2,25. Việc xét lại K4 vẫn dùng A2, không dùng phiên bản đang hiện hành vào ngày người vận hành bấm tính lại nếu phiên bản đó không áp dụng cho K4.

| Kỳ | Kết quả thay thế | Tác động mới | Độ dài mới |
|---|---|---|---:|
| K2 | Giữ nguyên cảnh báo | INCREMENT | 1 |
| K3 | Giữ nguyên tạm nghỉ hợp lệ | SKIP_PRESERVE | 1 |
| K4 | Không cảnh báo vì 2,25 không dưới 2,20 | RESET | 0 |
| K5 | Giữ nguyên cảnh báo | INCREMENT | 1 |

Chỉ thay kết quả kỳ K4 là chưa đủ; phải tính lại trạng thái chuỗi K4 và K5. K5 vẫn cảnh báo, nhưng không còn đạt ngưỡng chuỗi ba kỳ.

Nếu hồ sơ xem xét chưa được quyết định, cần đánh dấu căn cứ cũ đã thay đổi và cập nhật hoặc rút đề xuất theo quy trình của cơ sở. Nếu đã có quyết định chính thức, hệ thống phải chuyển việc điều chỉnh đến đúng thẩm quyền, không tự xóa quyết định đã ban hành.

### 7.4. Hồ sơ đầu ra và tiêu chí nghiệm thu

Bảng sau là mẫu hồ sơ kết luận hoàn chỉnh của ca minh họa. Các mã đợt, ảnh chụp và bản kết quả là định danh giả định trong ca, không phải đường dẫn tài liệu thật.

| Thuộc tính | Bản ban đầu `CH-K5-r1` | Bản xét lại `CH-K5-r2` |
|---|---|---|
| Phạm vi | CS-A; HS-2407; CT-X/2024; khóa 2024; chuỗi cảnh báo học tập | Giữ nguyên phạm vi |
| Kỳ và đợt xét | K5; đợt `DX-01` | K5; đợt xét lại `DX-02`, lý do phúc khảo K4 được duyệt |
| Nguồn | Ảnh chụp `SN-01`, chứa kết quả chính thức K1–K5 ở mục 7.2 | `SN-02`, thay K4 bằng ĐTBK 2,25 và giữ các kết quả kỳ khác |
| Căn cứ | K1–K3 dùng A1; K4–K5 dùng A2; điều khoản nối A1 → A2 đúng nhóm khóa 2024 | Giữ các phiên bản và điều khoản áp dụng; không lấy quy chế mới theo ngày xét lại |
| Kết quả riêng K5 | Cảnh báo vì 2,15 < 2,20 | Vẫn cảnh báo vì nguồn K5 không đổi |
| Chuỗi hiện tại | Đã xác định; độ dài 3; bắt đầu K2; mắt xích K2, K4, K5 | Đã xác định; độ dài 1; bắt đầu K5; mắt xích K5 |
| Kỳ không đóng góp | K1 ngắt; K3 tạm nghỉ hợp lệ, bỏ qua và giữ chuỗi | K1 ngắt; K3 vẫn được bỏ qua; K4 trở thành kỳ ngắt |
| Hành động | Tạo một hồ sơ `XX-K5` để xem xét; chưa có quyết định chính thức | Không còn đạt ngưỡng 3; đánh dấu căn cứ `XX-K5` đã thay đổi, chuyển người có thẩm quyền cập nhật/rút đề xuất |
| Lịch sử | Có hiệu lực trước khi chốt đợt DX-02 | Liên kết thay thế CH-K5-r1; bản r1 được giữ để giải thích hồ sơ ban đầu |

Trong mẫu này, bộ phận học vụ đã kiểm tra và chốt cả hai đợt; `XX-K5` ở trạng thái chờ xem xét, chưa có quyết định cuối cùng. Chỉ sau khi chốt DX-02, r2 mới thay r1 làm căn cứ hiện hành; nếu DX-02 còn dự thảo thì không thay bản chính thức.

Ba tiêu chí đầu-cuối để nghiệm thu sản phẩm:

1. **Given** SN-01, A1/A2 và điều khoản nối hợp lệ; **When** chốt DX-01 đến K5; **Then** ghi chuỗi 3 với đúng mắt xích K2, K4, K5 và một hồ sơ XX-K5, không tính K3 thành cảnh báo.
2. **Given** CH-K5-r1 và phúc khảo K4 đã được duyệt; **When** chốt DX-02 từ kỳ bị ảnh hưởng; **Then** K4 là `RESET`, K5 còn chuỗi 1, r2 thay thế r1 và XX-K5 được chuyển rà soát căn cứ.
3. **Given** DX-02 đã chốt; **When** chạy lại với cùng SN-02 và cùng chính sách; **Then** kết quả tương đương, không thêm mắt xích, không tạo hồ sơ xem xét hay thông báo trùng.

**Ba lựa chọn thiết kế và lý do:**

- Tách kết quả riêng K5 khỏi chuỗi K5 vì phúc khảo K4 làm thay đổi chuỗi nhưng không làm thay đổi kết quả cảnh báo K5.
- Giữ tham chiếu A1 cho K2 và A2 cho K4/K5, kèm căn cứ nối, để không diễn giải nhầm rằng tất cả các kỳ đều được xét bằng A2.
- Thay thế bản kết quả có kiểm soát và rà soát hành động phát sinh, thay vì sửa đè hoặc xóa hồ sơ, để tái hiện được căn cứ mà người có thẩm quyền từng sử dụng.

**Nhánh ngoại lệ:** Nếu điều khoản nối chưa bao phủ khóa 2024 hoặc phúc khảo chưa được duyệt, không chốt bản chuỗi mới dựa trên giả định đó. Ghi rõ phần đang chờ và người/bộ phận cần bổ sung căn cứ; không tự coi phúc khảo đang xử lý là điểm đã thay đổi. Nếu XX-K5 đã có quyết định chính thức thì phải mở quy trình điều chỉnh theo thẩm quyền, không tự rút quyết định bằng thao tác tính lại.

## 8. Quy trình một đợt xét nhiều kỳ

### Bước 1: Chốt tập hồ sơ và thứ tự kỳ

Xác định cơ sở quản lý, hồ sơ theo học, kỳ xét và lịch kỳ áp dụng. Phân loại từng kỳ: phải xét, được bỏ qua có căn cứ hoặc chưa xác định. Không dùng thứ tự thời gian nhập điểm làm thứ tự học kỳ.

### Bước 2: Chọn phiên bản và điều khoản chuyển tiếp

Đối chiếu phạm vi, hiệu lực, khóa tuyển sinh và các ngoại lệ được duyệt. Phát hiện không có phiên bản hoặc nhiều phiên bản cùng khớp trước khi tạo kết luận chính thức.

### Bước 3: Tổng hợp kết quả học tập đúng nguồn

Từ các lần đăng ký và lần đánh giá hợp lệ, tạo ảnh chụp kết quả học tập dùng để xét. Ghi rõ phiên bản quy tắc tổng hợp, danh sách kết quả được tính và lý do loại trừ. Chỉ số phục vụ cảnh báo phải khớp với ngữ nghĩa của quy chế, không nhất thiết giống một con số đang hiển thị tạm thời trên màn hình điểm.

### Bước 4: Xác định kết quả từng kỳ

Lưu tiêu chí, giá trị so sánh, kết luận và tình trạng đầy đủ dữ liệu. Một kết quả dự thảo không được âm thầm trở thành căn cứ cho quyết định chính thức chỉ vì đã có số điểm.

### Bước 5: Tính chuỗi theo thứ tự và nối phiên bản

Lấy lịch sử kết quả có hiệu lực, áp dụng quy tắc liên tiếp và chuyển tiếp. Cùng một học viên, cùng kỳ và cùng loại chuỗi chỉ có một kết quả đang có hiệu lực cho đợt xét được chọn; các bản tính lại là lịch sử thay thế, không phải thêm kỳ.

### Bước 6: Xem xét, chốt và truyền kết quả

Bộ phận phụ trách kiểm tra các ngoại lệ và hồ sơ chạm ngưỡng. Chỉ khi kết quả ở trạng thái được phép mới truyền sang tư vấn, cổng học viên hoặc quy trình đăng ký học phần. Thông báo cần nói rõ kỳ, căn cứ, tác động, bước tiếp theo và nơi yêu cầu xem xét lại.

Không suy ra quyền hạn chế đăng ký chỉ từ màu cảnh báo trên giao diện; phải có quy tắc và trạng thái quyết định tương ứng.

### Bước 7: Tiếp nhận thay đổi sau chốt

Điểm được sửa, quyết định tạm nghỉ bị điều chỉnh hoặc phiên bản được đính chính có thể mở một đợt xét lại. Đợt xét lại phải chỉ rõ đối tượng bị ảnh hưởng, bản kết quả bị thay thế và cách xử lý các hành động đã phát sinh.

## 9. Dữ liệu cần giữ để giải thích và tái hiện

Không chỉ lưu một cột `consecutive_warning_count`. Tối thiểu nên có các nhóm dữ liệu sau:

| Nhóm | Ví dụ thuộc tính nghiệp vụ |
|---|---|
| Phạm vi | cơ sở, hồ sơ theo học, chương trình, khóa, hình thức đào tạo |
| Kỳ | mã kỳ, thứ tự kỳ trong lịch áp dụng, loại kỳ |
| Nguồn học tập | ảnh chụp kết quả, các lần đăng ký được tính, các kết quả đánh giá được chọn |
| Chính sách | phiên bản kết quả kỳ, phiên bản quy tắc chuỗi, điều khoản chuyển tiếp |
| Kết quả kỳ | cảnh báo/không cảnh báo/chờ/không thuộc diện xét, tiêu chí vi phạm |
| Chuỗi | số kỳ, kỳ bắt đầu, các mắt xích, các kỳ bỏ qua hoặc ngắt |
| Vòng đời | mã đợt xét, trạng thái, người chốt, thời điểm chốt, bản bị thay thế |
| Hành động | mã hồ sơ xem xét, quyết định liên quan, trạng thái cần rà soát lại |

Cần phân biệt hai câu hỏi thời gian:

- **Hiện nay, kết quả đúng cho K4 là gì?**
- **Tại thời điểm ban hành hồ sơ K5, hệ thống đã biết và sử dụng kết quả K4 nào?**

Một bản ghi sửa điểm về sau có thể thay đổi câu trả lời thứ nhất mà không được làm mất bằng chứng của câu trả lời thứ hai. Có thể dùng lịch sử hiệu lực và lịch sử ghi nhận, hoặc cơ chế ảnh chụp tương đương.

### 9.1. Tính lại không phải tạo thêm cảnh báo

Nếu chạy lại cùng đợt xét với cùng đầu vào và phiên bản, kết quả phải tương đương và không phát sinh cảnh báo kỳ thứ hai hay thông báo trùng.

Nếu đầu vào thay đổi:

1. Tạo bản kết quả mới có liên kết tới bản bị thay thế.
2. Xác định kỳ sớm nhất bị ảnh hưởng.
3. Tính lại các trạng thái chuỗi phía sau còn phụ thuộc vào kỳ đó.
4. Dừng lan truyền khi đã chứng minh trạng thái sau đó không còn phụ thuộc, chẳng hạn một kỳ RESET đã chốt; vẫn lưu vết phạm vi kiểm tra.
5. Rà soát hành động đã phát sinh từ kết quả cũ.

Trong ví dụ phúc khảo, một kỳ RESET mới ở K4 làm thay đổi chuỗi của K5. Việc dừng ngay tại K4 sẽ bỏ sót ảnh hưởng quan trọng nhất.

## 10. Diễn giải logic mà không khóa vào công nghệ

Đoạn giả mã sau minh họa việc tách kết quả kỳ và chuỗi; không thay thế đầy đủ quy chế:

```text
state = trạng thái mở đầu có căn cứ của phạm vi hồ sơ

for kỳ in lịch_kỳ_đã_sắp_xếp:
    policy = chọn_quy_chế(cơ_sở, hồ_sơ, kỳ)
    if policy thiếu hoặc xung đột:
        ghi HOLD("Chưa xác định quy chế")
        đánh dấu trạng thái chuỗi phụ thuộc là chưa xác định
        continue

    state = nối_trạng_thái_theo_điều_khoản_chuyển_tiếp(state, policy)
    result = kết_quả_kỳ_có_hiệu_lực(hồ_sơ, kỳ)
    effect = phân_loại_tác_động(result, policy)

    if effect == HOLD:
        state = chưa_xác_định_vì(kỳ)
    if effect == SKIP_PRESERVE:
        giữ state và ghi căn cứ bỏ qua
    if effect == RESET:
        state = chuỗi_đã_xác_định_độ_dài_0
    if effect == INCREMENT:
        if state đã xác định:
            tăng độ dài; thêm kết quả kỳ vào danh sách mắt xích
        else:
            giữ chuỗi chưa xác định; ghi phụ thuộc cần giải quyết

    lưu bản chuỗi với toàn bộ căn cứ
    chỉ đánh giá ngưỡng hành động trên trạng thái đủ điều kiện chốt
```

Nếu bắt đầu xử lý giữa quá trình học, phải có lịch sử trước đó hoặc trạng thái mở đầu được xác nhận. Không mặc định chuỗi bằng 0 tại kỳ đầu tiên hệ thống mới tiếp nhận.

Quy tắc chuyển tiếp cũng có thể tạo trạng thái chờ. Không được “nối” bằng cách luôn giữ nguyên số đếm khi hai phiên bản có ngữ nghĩa khác nhau.

## 11. Các tình huống biên cần có kết luận rõ

| Tình huống | Cách phân tích đúng |
|---|---|
| Kỳ hè nằm giữa hai kỳ chính | Kiểm tra kỳ hè có thuộc tập kỳ xét và có khả năng ngắt chuỗi hay không |
| Không có điểm vì không đăng ký | Xác minh lý do và quy chế; không tự coi là đạt hoặc cảnh báo |
| Một học phần đang chờ hoàn tất | Xác định có được chốt kỳ không, chỉ số nào bị ảnh hưởng và hạn xử lý |
| Kỳ cũ nhập điểm muộn | Xét theo kỳ của kết quả, không theo ngày nhập |
| Thi lại trong cùng kỳ | Chọn kết quả đánh giá đúng quy tắc; không tăng số kỳ chuỗi |
| Học lại ở kỳ sau | Tác động đến chỉ số kỳ và tích lũy theo quy chế; không tự sửa kết quả cảnh báo cũ |
| Rút học phần sau chốt | Xác minh quyết định có hiệu lực và phạm vi xét lại |
| Chuyển chương trình | Xác định phạm vi chuỗi mới và lịch sử được công nhận |
| Kết quả sát ngưỡng | So sánh theo quy tắc độ chính xác, làm tròn và toán tử của phiên bản |
| Văn bản mới có hiệu lực hồi tố | Chỉ xét lại đúng phạm vi được quy định và lưu căn cứ hồi tố |
| Có khiếu nại về cảnh báo | Phân biệt đang tiếp nhận với kết luận đã thay đổi; tác động tạm dừng cần căn cứ riêng |

Ví dụ ngưỡng “dưới 2,20” không bao gồm đúng 2,20. Nhưng kết quả 2,195 có được làm tròn trước so sánh hay không phải do quy chế quyết định. Không lấy định dạng hai chữ số trên giao diện thay cho quy tắc nghiệp vụ.

## 12. Kiểm tra tính đúng bằng các bất biến nghiệp vụ

Các bất biến giúp nhận ra lỗi đếm mà không phụ thuộc cách cài đặt:

1. Một kỳ xét chỉ tăng tối đa một đơn vị trong cùng loại chuỗi.
2. Thêm một lần thi không tự tạo thêm kỳ xét.
3. Cảnh báo của hai phạm vi hồ sơ không được cộng chung khi chưa có căn cứ tiếp nhận.
4. Kỳ bỏ qua không tăng chuỗi; kỳ ngắt phải làm mất liên kết liên tiếp trước đó.
5. Dữ liệu chưa biết không được tự biến thành kết quả không cảnh báo.
6. Đổi ngày chạy đợt xét không tự đổi phiên bản áp dụng cho kỳ.
7. Mỗi mắt xích phải truy ra được kết quả kỳ và phiên bản có hiệu lực.
8. Cùng đầu vào và chính sách không tạo kết quả cảnh báo trùng khi chạy lại.
9. Kết quả bị thay thế không tiếp tục làm căn cứ hiện hành, nhưng không bị xóa khỏi lịch sử.
10. Hành động chính thức phải có căn cứ và trạng thái phê duyệt phù hợp, không chỉ có số đếm.

### Bộ tình huống đối chiếu tối thiểu

- Ba kỳ cảnh báo liền nhau trong cùng phiên bản.
- Cảnh báo, đạt, cảnh báo.
- Cảnh báo, tạm nghỉ được giữ chuỗi, cảnh báo.
- Cảnh báo, kỳ chưa đủ điểm, cảnh báo.
- Chuỗi đi qua hai phiên bản có điều khoản nối.
- Chuỗi đi qua hai phiên bản chưa có điều khoản chuyển tiếp.
- Điểm thay đổi khiến một kỳ cảnh báo thành không cảnh báo.
- Nhập lại cùng dữ liệu và chạy lại cùng đợt.
- Học viên có hai chương trình song song.
- Chuyển cơ sở với lịch kỳ không ánh xạ một-một.

Với mỗi ca, phải dự kiến cả kết quả kỳ, độ dài/trạng thái chuỗi và hành động được phép. Chỉ kiểm tra số đếm cuối cùng là chưa đủ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Mỗi lần thi lại tạo thêm một kỳ cảnh báo | Nhầm lần đánh giá với kỳ xét; chuỗi tăng giả và có thể tạo hồ sơ sai | Sai: K5 thi hai lần nên cộng hai. Đúng: chọn kết quả hợp lệ của từng lần đăng ký, tổng hợp một kết quả K5, tăng tối đa một đơn vị |
| Dùng A2 tính lại tất cả kỳ cũ khi chạy đợt mới | Chọn phiên bản theo ngày chạy thay vì phạm vi/hiệu lực; lịch sử bị hồi tố không có căn cứ | Giữ K2 theo A1; lưu riêng phiên bản kết quả kỳ và quy tắc nối, chỉ tính lại kỳ cũ khi có điều khoản cho phép |
| Không có dòng cảnh báo thì coi kỳ đó được bỏ qua | Nhầm thiếu bản ghi với tạm nghỉ hợp lệ; tạo chuỗi chắc chắn từ dữ liệu chưa biết | Lập đủ lịch kỳ; chỉ dùng `SKIP_PRESERVE` khi có trạng thái và căn cứ cho phép, còn thiếu dữ liệu thì `HOLD` |
| Gán ĐTBK chưa xác định bằng 0 hoặc coi như đạt | Dùng giá trị mặc định thay kết luận nghiệp vụ; có thể vừa cảnh báo sai vừa ngắt chuỗi sai | Giữ trạng thái không xác định, ghi kết quả còn thiếu và điều kiện được phép chốt; không phát hành hành động dựa vào số tạm |
| Qua phiên bản mới luôn giữ nguyên số đếm cũ | Bỏ qua thay đổi ngữ nghĩa cấp độ/phạm vi; nối những kết quả không tương thích | Kiểm điều khoản chuyển tiếp đúng cơ sở, khóa, hồ sơ; thiếu ánh xạ thì giữ chờ phần chuỗi phụ thuộc |
| Phúc khảo chỉ cập nhật kết quả K4, không tính lại K5 | Không truy quan hệ phụ thuộc; hồ sơ ba kỳ vẫn tồn tại dù chuỗi đã ngắt | Xác định kỳ sớm nhất thay đổi, tính lại chuỗi phía sau và rà soát hồ sơ đã sinh; ở ca mẫu K5 phải về 1 |
| Chạm ngưỡng 3 là tự động buộc thôi học hoặc chặn đăng ký | Trộn kết quả tính toán với quyết định có thẩm quyền; gây hạn chế học vụ chưa được phép | Chỉ tạo hồ sơ xem xét theo A1/A2 minh họa; các giới hạn đăng ký cần căn cứ riêng, trạng thái quyết định và quy trình thông báo tương ứng |

## Bài thực hành

Sử dụng đúng quy tắc A1, A2 và điều khoản chuyển tiếp ở mục 7. Các ca dưới đây độc lập, không cộng dồn với nhau.

Mỗi ca thuộc CS-A, khóa 2024, CT-X/2024 trong phạm vi A1/A2, trừ ngoại lệ được nêu riêng. Điểm cho sẵn là giá trị chính thức để so sánh, không làm tròn thêm. Trình bày kết quả từng kỳ, trạng thái chuỗi và hành động được phép theo yêu cầu của từng bài.

1. **Ca A — tính chuỗi cơ bản:** Bắt đầu từ chuỗi 0. K2 có ĐTBK 1,90 theo A1; K3 tạm nghỉ hợp lệ; K4 có ĐTBK 2,20 theo A2; K5 có ĐTBK 2,10 theo A2. Lập bảng tác động từng kỳ, độ dài sau kỳ và xác định có tạo hồ sơ xem xét ở K5 không.

2. **Ca B — dữ liệu chưa hoàn tất:** Bắt đầu từ chuỗi 0. K2 cảnh báo đã chốt; K3 thuộc diện xét nhưng đang thiếu kết quả bắt buộc và chưa được phép chốt; K4 cảnh báo đã chốt. Có thể khẳng định chuỗi ở K4 bằng 2 không? Viết trạng thái phải lưu cho K3/K4 và nêu hai kết quả có thể xảy ra sau khi K3 được chốt là cảnh báo hoặc không cảnh báo.

3. **Ca C — thiếu căn cứ chuyển tiếp:** Bắt đầu từ chuỗi 0. K2 và K3 đều cảnh báo đã chốt theo A1; K4 cảnh báo theo A2. Sau đó phát hiện chưa có điều khoản chuyển tiếp được phê duyệt cho nhóm hồ sơ của học viên này. Có được tạo kết luận chính thức “ba kỳ liên tiếp” theo A2 không? Tách phần kết quả đã xác định và phần bị giữ chờ; nêu căn cứ cần bổ sung trước khi chốt.

4. **Ca D — thi lại và chạy lại đợt xét:** Ở ví dụ mục 7 trước phúc khảo K4, hồ sơ xem xét K5 đã được tạo. Một lần thi lại được ghi nhận cho một lần đăng ký thuộc K5, nhưng kết quả kỳ hợp lệ sau tổng hợp vẫn không đổi. Hệ thống có tăng chuỗi từ 3 lên 4 không? Lập danh sách kiểm tra nguồn, kết quả và hành động để bảo đảm ghi nhận lần thi mà không tạo cảnh báo hay hồ sơ trùng.

5. **Ca E — thiết kế xét lại sau công nhận tín chỉ:** Hồ sơ độc lập HS-2408 bắt đầu chuỗi 0 trước K2; K2 = 1,70 và K3 = 1,80 theo A1, K4 = 2,10 và K5 = 2,30 theo A2, tất cả đã chốt. Hồ sơ xem xét được tạo khi chốt K4, chưa có quyết định cuối cùng. Sau đó quyết định công nhận tín chỉ đúng CT-X/2024 cho phép xét lại K3 và đã được duyệt; bộ phận có trách nhiệm cung cấp ĐTBK K3 mới chính thức là 2,05, các kỳ khác không đổi. Không tự suy công thức đổi điểm từ số tín chỉ. Lập bảng chuỗi cũ/mới K2–K5, chỉ ra phạm vi tính lại, dữ liệu cần giữ và cách xử lý hồ sơ xem xét K4.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Ca A:** K2 cảnh báo, `INCREMENT`, chuỗi 1; K3 không thuộc diện xét, `SKIP_PRESERVE`, giữ 1; K4 đúng 2,20 nên không cảnh báo theo toán tử “<”, `RESET`, về 0; K5 cảnh báo, `INCREMENT`, chuỗi 1. Không tạo hồ sơ xem xét vì ngưỡng ba kỳ chưa đạt. K3 có căn cứ bỏ qua nhưng K4 thực sự ngắt liên kết.

2. **Ca B:** Không khẳng định bằng 2. K3 là `HOLD` do thiếu kết quả; K4 có kết quả riêng là cảnh báo nhưng độ dài chuỗi chính thức còn phụ thuộc K3. Nếu K3 được chốt cảnh báo thì K2–K4 tạo chuỗi 3, đủ ngưỡng chuyển xem xét. Nếu K3 được chốt không cảnh báo thì K3 `RESET`, K4 còn chuỗi 1. Không tự bỏ qua K3 vì không có căn cứ miễn xét.

3. **Ca C:** Không chốt kết luận ba kỳ. K2 và K3 có chuỗi 2 trong A1; kết quả riêng K4 có thể xác nhận theo A2 nếu đủ căn cứ nhưng cách tiếp nhận lịch sử A1 vào chuỗi A2 đang chờ. Cần văn bản chuyển tiếp hoặc quyết định có thẩm quyền bao phủ đúng cơ sở, khóa, chương trình và loại chuỗi. Không tự giữ 2 rồi cộng 1, cũng không tự xóa lịch sử về 0.

4. **Ca D:** Không tăng lên 4 vì vẫn chỉ có một kỳ K5. Cần xác minh lần thi thuộc lần đăng ký và lớp học phần nào, có phải kết quả được chọn để tổng hợp không, quy tắc kết quả học tập có thay đổi không và ảnh chụp đầu vào nào có hiệu lực. So sánh kết quả kỳ, mắt xích và ngưỡng với bản đang có; dùng cùng định danh hồ sơ xét K5 để tránh tạo trùng. Nếu kết quả kỳ và trạng thái chuỗi không đổi, giữ chuỗi 3 và một hồ sơ xem xét; vẫn lưu vết cập nhật nguồn phù hợp.

5. **Ca E:** Bảng đối chiếu phải giữ nguyên các kết quả kỳ không bị sửa:

   | Kỳ | Chuỗi cũ | Kết quả sau công nhận | Chuỗi mới |
   |---|---:|---|---:|
   | K2 | 1 | Cảnh báo theo A1, không đổi | 1 |
   | K3 | 2 | 2,05 không dưới 2,00; `RESET` | 0 |
   | K4 | 3 | 2,10 dưới 2,20; vẫn cảnh báo theo A2 | 1 |
   | K5 | 0 | 2,30 không dưới 2,20; vẫn `RESET` | 0 |

   K3 là kỳ sớm nhất thay đổi. Tính lại K3 và phần phụ thuộc K4; kiểm tra K5 là điểm ngắt đã chốt, không đổi đầu vào và trạng thái, để chứng minh không phải lan truyền xa hơn. Dù K5 cuối cùng vẫn bằng 0, hồ sơ K4 đã dựa trên chuỗi 3 nên phải được đánh dấu căn cứ thay đổi và chuyển cập nhật/rút đề xuất theo thẩm quyền. Giữ quyết định công nhận, căn cứ cho phép xét lại, CT-X/2024, A1/A2, ảnh chụp điểm cũ/mới, bản chuỗi thay thế và phạm vi rà soát. Công nhận tín chỉ chỉ gây xét lại trong ca này vì đề đã cho phép rõ, không phải mọi lần công nhận đều sửa ĐTBK.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tổng số kỳ từng bị cảnh báo không luôn bằng độ dài chuỗi cảnh báo hiện tại?
2. `SKIP_PRESERVE` và `HOLD` khác nhau ở điều kiện nào và mức chắc chắn của chuỗi ra sao?
3. Vì sao cần lưu cả phiên bản chương trình theo khóa lẫn phiên bản quy chế cảnh báo?
4. Nếu có hai quy chế cùng khớp phạm vi và hiệu lực, có được chọn bản nhập vào hệ thống sau cùng không?
5. Tại sao đạt ngưỡng chuỗi không đủ để kết luận học viên đã bị buộc thôi học?
6. Khi sửa điểm về sau, câu trả lời “kết quả đúng hiện nay” khác “căn cứ đã biết khi ra quyết định” như thế nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Tổng số kỳ là thống kê toàn lịch sử, còn chuỗi tuân theo quy tắc nối/ngắt. Một kỳ không cảnh báo có căn cứ `RESET` làm chuỗi cuối chỉ còn các mắt xích phía sau, dù số lần cảnh báo trong lịch sử không giảm.
2. `SKIP_PRESERVE` đã có căn cứ cho phép bỏ qua và giữ trạng thái trước kỳ; `HOLD` chưa đủ căn cứ kết luận. Giữ trạng thái ở nhánh bỏ qua không có nghĩa biến một chuỗi trước đó đang chờ thành chắc chắn; `HOLD` cũng không phải ngắt chuỗi về 0.
3. Chương trình theo khóa xác định cấu trúc học phần/tín chỉ được áp dụng và dữ liệu kết quả được tiếp nhận; quy chế cảnh báo xác định tiêu chí, tập kỳ xét và cách nối chuỗi. Dùng đúng một loại phiên bản không bù được việc chọn sai loại còn lại.
4. Không. Ngày nhập không xác lập thứ tự ưu tiên nghiệp vụ. Phải ghi xung đột, tìm quy tắc ưu tiên hoặc căn cứ phê duyệt đúng thẩm quyền trước khi chốt phần bị ảnh hưởng.
5. Ngưỡng là điều kiện mở bước hành động, còn quyết định có thể cần kiểm tra ngoại lệ, giải trình và phê duyệt. Trong ca A1/A2, ngưỡng 3 chỉ tạo hồ sơ xem xét, không tự phát sinh quyết định buộc thôi học hay quyền chặn đăng ký.
6. Kết quả hiện nay dùng bản sửa hợp lệ làm căn cứ hiện hành; căn cứ tại thời điểm trước phản ánh thông tin thực sự được dùng lúc đó. Giữ ảnh chụp và liên kết thay thế giúp giải thích cả hai, không xóa lịch sử chỉ vì kết quả mới đã đúng hơn.

</details>

## Checklist nghiệm thu

- [ ] Khóa chuỗi xác định được cơ sở, hồ sơ theo học/chương trình và loại chuỗi; không cộng hai chương trình theo mã cá nhân.
- [ ] Chương trình áp dụng cho khóa và nguồn kết quả học phần được xác định trước khi tổng hợp chỉ số cảnh báo.
- [ ] Từng kỳ có đúng phiên bản quy chế, phạm vi và hiệu lực; không chọn theo ngày chạy đợt xét.
- [ ] Mỗi lần nối qua phiên bản có điều khoản chuyển tiếp bao phủ đúng nhóm hồ sơ; thiếu hoặc xung đột thì giữ chờ.
- [ ] Lịch kỳ đầy đủ, có thứ tự và phân loại kỳ chính/kỳ phụ/tạm nghỉ; không suy việc bỏ qua từ bản ghi vắng mặt.
- [ ] Phân biệt `INCREMENT`, `RESET`, `SKIP_PRESERVE`, `HOLD`; mọi trường hợp bỏ qua/ngắt đều có căn cứ truy xuất.
- [ ] Đã thử điểm đúng ngưỡng, dữ liệu chưa hoàn tất và quy tắc làm tròn; không dùng định dạng hiển thị thay giá trị so sánh.
- [ ] Một kỳ chỉ đóng góp tối đa một mắt xích; thêm lần đăng ký hoặc lần thi không tự tăng số kỳ cảnh báo.
- [ ] Phúc khảo/công nhận tín chỉ chỉ xét lại trong phạm vi được phép, tính lại phần phụ thuộc và rà soát hành động đã sinh.
- [ ] Bản bị thay thế và ảnh chụp đầu vào vẫn tái hiện được căn cứ cũ; chạy lại cùng dữ liệu không tạo cảnh báo hoặc thông báo trùng.
- [ ] Hồ sơ chạm ngưỡng được chuyển đúng bước và đúng thẩm quyền; không tự phát hành quyết định cuối cùng từ số đếm.
- [ ] Hồ sơ đầu ra giải thích được từng mắt xích, kỳ bỏ qua, phiên bản, trạng thái chốt và nơi tiếp nhận yêu cầu xem xét lại.

## 14. Kết luận

Cảnh báo nhiều kỳ liên tiếp là một kết luận có lịch sử, không phải phép cộng các nhãn cảnh báo. Để kết luận đáng tin cậy, cần giữ riêng kết quả từng kỳ, quy tắc liên tiếp và hành động học vụ; xác định chính xác cơ sở, phạm vi hồ sơ và phiên bản áp dụng; đồng thời xử lý rõ kỳ bỏ qua, dữ liệu chưa hoàn tất và điều khoản chuyển tiếp.

Một kết quả tốt phải giải thích được: **kỳ nào được tính, vì sao được nối, theo phiên bản nào và điều gì xảy ra khi căn cứ thay đổi**.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu và đối chiếu mô hình. Khi triển khai phải kiểm tra đối tượng áp dụng, hiệu lực, văn bản sửa đổi và quy chế cụ thể của cơ sở; không chuyển ngưỡng giữa các bậc học hoặc quốc gia. A1/A2 là chính sách giả định, không phải bản diễn giải ngưỡng của các văn bản này.

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra cứu nội dung đánh giá, xử lý kết quả học tập và trách nhiệm cụ thể hóa quy chế của cơ sở để xác định căn cứ xét cảnh báo theo phạm vi áp dụng. Cổng chính thức: [Bộ GDĐT](https://moet.gov.vn).
2. **Thông tư 04/2022/TT-BLĐTBXH — Quy định việc tổ chức đào tạo trình độ trung cấp, trình độ cao đẳng theo niên chế hoặc theo phương thức tích lũy mô-đun hoặc tín chỉ.** Tra cứu cơ chế đánh giá kết quả và xử lý học vụ của đúng phương thức/bậc đào tạo, làm đối chứng vì sao không dùng chung một ngưỡng cảnh báo cho mọi cơ sở. Tra văn bản và tình trạng hiệu lực tại [Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn).
3. **e-CFR — Title 34, § 668.34, Satisfactory academic progress.** Đối chiếu cách một chính sách tiến độ quy định chu kỳ đánh giá, trạng thái cảnh báo và thủ tục xem xét lại; đây là bối cảnh hỗ trợ tài chính sinh viên Hoa Kỳ, không phải quy chế cảnh báo học tập áp dụng tại Việt Nam. Nguồn chính thức: [Electronic Code of Federal Regulations](https://www.ecfr.gov).
