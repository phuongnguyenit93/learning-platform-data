# Quyền đăng ký theo trạng thái hồ sơ đào tạo

> **Trọng tâm bài học:** Xác định quyền đăng ký cho đúng hồ sơ đào tạo, cơ sở, chương trình theo khóa, kỳ học và phiên bản chính sách tại thời điểm xét. **Nguyên tắc cốt lõi:** Qua cổng trạng thái chỉ cho phép xét tiếp, không giữ chỗ và không miễn tiên quyết, trùng lịch hay các hạn chế độc lập.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định hồ sơ nào mang quyền đăng ký và phân biệt nó với tài khoản đăng nhập, hồ sơ tuyển sinh và hồ sơ học phí.
2. Lập ma trận quyền theo trạng thái có hiệu lực, hành động, kỳ học và phiên bản chính sách.
3. Xử lý việc nhập học, bảo lưu, tiếp tục học, thôi học và hoàn tất chương trình mà không làm mất lịch sử đăng ký.
4. Mô tả các điểm phải kiểm tra lại khi đăng ký, vào danh sách chờ, chuyển từ chờ sang có chỗ hoặc xử lý ngoại lệ.
5. Đặt các ca kiểm chứng bao gồm thay đổi trạng thái đồng thời, học lại, phúc khảo và công nhận tín chỉ.

## 1. Vấn đề nghiệp vụ cần giải quyết

Một người đăng nhập được vào cổng đào tạo chưa chắc có quyền đăng ký lớp học phần. Người đó có thể mới trúng tuyển nhưng chưa nhập học, đang bảo lưu, bị đình chỉ học tập, đã thôi học hoặc đang học một chương trình khác với chương trình của lớp muốn đăng ký.

Ngược lại, một hồ sơ đang học cũng chưa đủ để kết luận đăng ký thành công. Hồ sơ đó còn phải đáp ứng chương trình áp dụng cho khóa, điều kiện của học phần, giới hạn tín chỉ, lịch học, công nợ và tình trạng chỗ học.

Bài học này tập trung vào câu hỏi đầu tiên của chuỗi kiểm tra:

> Với đúng hồ sơ đào tạo, cơ sở đào tạo, chương trình, kỳ học và thời điểm đang xét, người học được thực hiện những hành động đăng ký nào?

Kết quả phân tích phải giúp phân biệt được ba tình huống:

- **Được tiếp tục xét đăng ký:** trạng thái hồ sơ cho phép, nhưng còn các điều kiện khác.
- **Chưa được đăng ký:** đang thiếu một điều kiện có thể hoàn tất hoặc phải chờ một quyết định có hiệu lực.
- **Không được đăng ký trong phạm vi đang xét:** hồ sơ đã chấm dứt, hành động không thuộc quyền của hồ sơ hoặc chính sách cấm rõ ràng.

Không dùng một cờ `canRegister` chung cho toàn bộ người học để thay thế các quyết định này.

## 2. Đơn vị mang quyền: hồ sơ đào tạo, không chỉ người học

### 2.1. Những khái niệm phải tách riêng

| Khái niệm | Ý nghĩa trong bài toán đăng ký |
|---|---|
| Người học | Cá nhân có thể có nhiều hồ sơ tuyển sinh, hồ sơ đào tạo hoặc chương trình theo học. |
| Tài khoản | Phương tiện xác thực và truy cập hệ thống. Tài khoản hoạt động không tự tạo quyền học vụ. |
| Hồ sơ tuyển sinh | Ghi nhận việc dự tuyển, trúng tuyển và các bước xác nhận nhập học. Trúng tuyển chưa nhất thiết đã trở thành hồ sơ đang học. |
| Hồ sơ đào tạo | Quan hệ đào tạo của người học với một cơ sở, chương trình, khóa và hình thức đào tạo; là phạm vi chính để xét quyền đăng ký. |
| Chương trình áp dụng | Phiên bản chương trình được gán cho hồ sơ hoặc khóa, kể cả quyết định chuyển đổi và các ngoại lệ đã được phê duyệt. |
| Học phần | Đơn vị trong chương trình, có tín chỉ, yêu cầu học trước, tiên quyết, song hành hoặc các điều kiện khác. |
| Lớp học phần | Lần tổ chức dạy một học phần trong một kỳ cụ thể, có lịch, chỉ tiêu và phạm vi người học được phép tham gia. |
| Kỳ học | Khoảng và cấu trúc thời gian học vụ dùng để mở lớp, xét tải học tập và tổ chức đăng ký; không đồng nhất với đợt đăng ký. |
| Lần đăng ký | Bản ghi một hồ sơ được ghi nhận học một lớp học phần. Nó có trạng thái và lịch sử riêng, kể cả lần học lại hoặc lần đã rút. |
| Lần thi | Một lần đánh giá, gắn với đối tượng dự thi và quy định thi. Một lần đăng ký có thể liên quan nhiều lần thi theo chính sách. |

Ví dụ: Lan có hồ sơ chính quy ngành Công nghệ thông tin khóa K24 và hồ sơ đào tạo ngắn hạn về ngoại ngữ. Hồ sơ chính quy đang bảo lưu không tự động làm hồ sơ ngoại ngữ bị bảo lưu. Muốn cấm cả hai, phải có quyết định có phạm vi tương ứng; không suy từ một trạng thái trên cá nhân.

Tương tự, việc được dự một lần thi lại không đương nhiên cho phép đăng ký lại lớp học phần. Nếu chỉ cần đăng ký thi, hệ thống phải đi theo nghiệp vụ thi, thay vì tạo một lần đăng ký học mới để lách trạng thái hồ sơ.

### 2.2. Khóa phạm vi của một quyết định

Một yêu cầu đăng ký tối thiểu cần xác định:

- Mã cơ sở đào tạo, hồ sơ đào tạo và người học.
- Chương trình, phiên bản chương trình và khóa áp dụng.
- Kỳ học đích và lớp học phần đích.
- Hành động: đăng ký mới, đổi lớp, rút lớp, vào danh sách chờ, nhận chỗ từ danh sách chờ hoặc đăng ký học lại.
- Thời điểm yêu cầu và thời điểm nghiệp vụ dùng để xác định hiệu lực.
- Bộ chính sách và phiên bản áp dụng.
- Quyết định học vụ hoặc ngoại lệ liên quan, nếu có.

Một yêu cầu chỉ gửi mã sinh viên và mã học phần sẽ thiếu phạm vi để xác định đúng quyền. Cùng một học phần có thể được mở nhiều lớp ở nhiều kỳ, và cùng một người có thể đang học nhiều chương trình.

## 3. Trạng thái học vụ phải có ý nghĩa và hiệu lực

Tên trạng thái có thể khác giữa các cơ sở. Khi phân tích, cần định nghĩa rõ điều kiện vào, điều kiện ra, thời điểm hiệu lực và hành động được phép. Bảng dưới đây là một cách phân loại để trao đổi nghiệp vụ, không phải danh mục bắt buộc của mọi trường.

| Nhóm trạng thái | Ý nghĩa cần làm rõ | Câu hỏi về quyền đăng ký |
|---|---|---|
| Chờ hoàn tất nhập học | Đã có kết quả tuyển sinh nhưng còn bước xác nhận, đối soát hoặc lập hồ sơ đào tạo | Có được chọn nguyện vọng lớp hay đã được ghi danh chính thức? |
| Đang học | Quan hệ đào tạo đang có hiệu lực | Được đăng ký trong kỳ nào, theo chương trình nào và trong đợt nào? |
| Bảo lưu/nghỉ học được phép | Tạm ngừng học trong phạm vi được quyết định | Có được đăng ký trước cho kỳ quay lại hay phải đợi tiếp tục học có hiệu lực? |
| Đình chỉ học tập có thời hạn | Bị hạn chế học tập theo quyết định cụ thể | Hạn chế áp dụng cho đăng ký, dự thi hay mọi hoạt động; từ ngày nào đến ngày nào? |
| Thôi học/chấm dứt quan hệ đào tạo | Hồ sơ không còn quyền theo học theo quyết định | Có cần tạo hồ sơ mới khi được tiếp nhận lại hay được khôi phục hồ sơ cũ? |
| Đang xét hoàn tất chương trình | Đã vào quy trình xét nhưng chưa có kết luận cuối | Có cho học bổ sung, cải thiện điểm hoặc hoàn thành nghĩa vụ còn thiếu không? |
| Đã được công nhận tốt nghiệp | Có quyết định kết thúc chương trình theo phạm vi xác định | Hoạt động sau đó thuộc hồ sơ mới hay loại hình đào tạo khác? |

Không gộp “đang xét tốt nghiệp” và “đã được công nhận tốt nghiệp”. Một hồ sơ đang xét có thể còn phải hoàn thành một học phần, còn hồ sơ đã kết thúc chương trình có thể không còn quyền đăng ký lớp của chương trình đó.

### 3.1. Các chiều trạng thái không nên trộn thành một

Ngoài trạng thái đào tạo, thường còn có:

- Tình trạng hoàn tất hồ sơ hành chính.
- Khóa giao dịch học vụ do tài chính.
- Cảnh báo học tập và mức tải tín chỉ cho phép.
- Điều kiện về giấy tờ, thời hạn đào tạo hoặc quyết định kỷ luật.
- Trạng thái tài khoản và quyền thao tác trên cổng.

Ví dụ, “đang học nhưng bị khóa đăng ký do công nợ” nên biểu diễn thành trạng thái đang học cộng với một hạn chế có phạm vi. Khi khoản nợ được đối soát và hạn chế được gỡ, không cần chuyển hồ sơ từ một trạng thái giả như “nợ học phí” về “đang học”.

Điều này giúp trả lời đúng: hồ sơ còn là người học của trường hay không, và hiện đang bị chặn hành động nào.

### 3.2. Hiệu lực khác thời điểm nhập dữ liệu

Một quyết định cần có ít nhất mã quyết định, phạm vi, người phê duyệt có thẩm quyền, ngày ban hành, thời điểm có hiệu lực và trạng thái xác thực. Cần phân biệt:

- **Thời điểm nghiệp vụ có hiệu lực:** quyết định bắt đầu tác động đến quyền.
- **Thời điểm hệ thống ghi nhận:** khi thông tin được nhập hoặc đồng bộ.
- **Thời điểm yêu cầu đăng ký:** khi người học thực hiện giao dịch.
- **Khoảng học của kỳ đích:** khoảng cần xét xem hồ sơ có được phép theo học hay không.

Quyết định bảo lưu được nhập hôm nay nhưng có hiệu lực từ tuần trước không được xử lý bằng cách chỉ nhìn thời điểm nhập. Đồng thời, hệ thống không được âm thầm viết lại kết quả quá khứ như thể lúc đó đã biết quyết định. Cần giữ lịch sử kết quả, đánh dấu các đăng ký bị ảnh hưởng và xử lý theo quy trình điều chỉnh được phê duyệt.

Các khoảng hiệu lực cần có quy ước thống nhất, chẳng hạn `[từ thời điểm, đến trước thời điểm)`, kèm múi giờ của cơ sở. Nếu hai quyết định tạo ra trạng thái chồng lấn không thể phân giải, kết quả phải là cần xác minh; không tự chọn trạng thái thuận lợi hơn để cho đăng ký.

## 4. Bộ quy tắc minh họa có phiên bản

Toàn bộ dữ kiện từ mục này là **giả định học tập**, không mô tả quy định thực tế của một cơ sở hay quy định pháp luật.

### 4.1. Bối cảnh của Học viện Minh Hải giả định

- Cơ sở: `MH-DEMO`.
- Chương trình: Cử nhân Công nghệ thông tin, khóa K24.
- Chương trình áp dụng: `CNTT-K24-v1`.
- Kỳ đích: `2026-HK2`, học từ ngày 11/01/2027 đến hết ngày 22/05/2027.
- Đợt đăng ký thường: từ 08:00 ngày 04/01/2027 đến trước 17:00 ngày 08/01/2027.
- Múi giờ: `Asia/Ho_Chi_Minh`.
- Chính sách đăng ký: `MH-DK-2026.2`, áp dụng cho đợt đăng ký của kỳ này đối với hồ sơ chính quy K24.
- Chính sách tài chính liên quan: `MH-TC-2026.1`.
- Chính sách công nhận kết quả và xử lý điểm liên quan: `MH-KQ-2026.1`.

Giả định `MH-DK-2026.2` quy định:

1. Hồ sơ đang học được tiếp tục xét đăng ký nếu được phép học trong kỳ đích.
2. Hồ sơ chưa hoàn tất nhập học chỉ được lưu dự kiến, chưa được tạo lần đăng ký có chỗ.
3. Hồ sơ đang bảo lưu chỉ được đăng ký trước kỳ quay lại nếu đã có quyết định tiếp tục học được phê duyệt, có hiệu lực không muộn hơn ngày bắt đầu kỳ; quyền này không cho học trong thời gian bảo lưu.
4. Hồ sơ đang bị đình chỉ có phạm vi bao phủ kỳ học đích không được đăng ký mới hoặc nhận chỗ chờ trong kỳ đó.
5. Hồ sơ thôi học và hồ sơ đã được công nhận tốt nghiệp không được đăng ký mới trong chương trình đã kết thúc.
6. Đang xét tốt nghiệp vẫn được xét đăng ký học phần còn thiếu trong chương trình; học cải thiện cần quyết định riêng nếu chính sách yêu cầu.
7. Hạn chế tài chính đang có hiệu lực chặn đăng ký mới, đổi sang lớp khác và nhận chỗ chờ. Người học vẫn được xem lịch sử và gửi yêu cầu xử lý rút học phần theo chính sách rút.
8. Vào danh sách chờ đòi hỏi vượt qua các điều kiện học vụ tương ứng, nhưng chưa chiếm chỗ và chưa tạo nghĩa vụ học phí như một lần đăng ký có chỗ.
9. Mỗi lần nhận chỗ từ danh sách chờ phải kiểm tra lại điều kiện tại thời điểm nhận chỗ.
10. Mọi ngoại lệ phải ghi rõ quy tắc được miễn, hành động, lớp/kỳ, thời hạn và thẩm quyền; miễn một điều kiện không miễn các điều kiện còn lại.

Các quy tắc này chỉ hợp lệ trong ví dụ. Khi triển khai tại cơ sở khác, phải lấy quy định đã được xác nhận của cơ sở đó, không sao chép các quyền ở trên làm mặc định.

### 4.2. Ma trận quyền theo hành động

Bảng sau diễn giải riêng điều kiện trạng thái của `MH-DK-2026.2`. “Xét tiếp” không có nghĩa chắc chắn đăng ký thành công.

| Trạng thái trong phạm vi xét | Đăng ký mới/học lại | Vào hoặc nhận chỗ chờ | Xem lịch sử | Rút hoặc đổi lớp đang có |
|---|---|---|---|---|
| Chờ hoàn tất nhập học | Chưa cho đăng ký có chỗ | Không | Theo quyền truy cập hồ sơ | Chỉ sửa dự kiến; chưa có lần đăng ký chính thức để rút |
| Đang học, được phép học kỳ đích | Xét tiếp | Xét tiếp; nhận chỗ phải xét lại | Có | Theo hạn rút/đổi và điều kiện của giao dịch |
| Bảo lưu, chưa có quyết định tiếp tục học phù hợp | Không | Không | Có | Chuyển quy trình xử lý các lớp đã đăng ký; không tự xóa |
| Bảo lưu, đã có quyết định tiếp tục học phù hợp kỳ đích | Xét tiếp cho kỳ quay lại | Xét tiếp cho kỳ quay lại | Có | Chỉ trong phạm vi quyết định và quy định rút/đổi |
| Đình chỉ bao phủ kỳ đích | Không | Không | Có | Xử lý hành chính theo quyết định; không mở quyền đăng ký mới |
| Thôi học | Không | Không | Có theo quyền lưu trữ | Không sửa lịch sử; yêu cầu điều chỉnh thuộc quy trình riêng |
| Đang xét tốt nghiệp | Xét tiếp cho học phần còn thiếu | Xét tiếp trong cùng phạm vi | Có | Theo chính sách và hồ sơ xét tốt nghiệp |
| Đã được công nhận tốt nghiệp | Không trong chương trình đã kết thúc | Không trong chương trình đã kết thúc | Có | Chỉ xử lý sai sót hoặc nghĩa vụ tồn tại theo thẩm quyền |

Một lệnh “đổi lớp” bao gồm cả việc rời lớp cũ và nhận lớp mới. Không được rút lớp cũ trước rồi mới phát hiện người học không có quyền nhận lớp mới. Phải định nghĩa giao dịch đổi theo nguyên tắc giữ nguyên đăng ký cũ nếu đổi không thành công, trừ khi người học chủ động yêu cầu rút riêng.

## 5. Từ trạng thái hồ sơ đến một quyết định đăng ký

### 5.1. Chuỗi câu hỏi nghiệp vụ

Một trình tự kiểm tra có thể được mô tả như sau:

1. **Đúng chủ thể và phạm vi không?** Người thao tác có quyền với hồ sơ; hồ sơ thuộc cơ sở/chương trình được lớp chấp nhận.
2. **Xác định được chính sách không?** Chọn đúng phiên bản theo cơ sở, khóa, hình thức đào tạo, kỳ và điều khoản chuyển tiếp.
3. **Trạng thái có cho phép hành động không?** Xét cả thời điểm giao dịch và khả năng theo học trong kỳ đích.
4. **Có hạn chế đang hiệu lực không?** Tách khóa tài chính, hồ sơ hành chính, kỷ luật và giới hạn học vụ theo đúng phạm vi.
5. **Học phần có phù hợp chương trình không?** Dùng `CNTT-K24-v1`, không mặc nhiên dùng phiên bản mới nhất của danh mục học phần.
6. **Đã đáp ứng điều kiện học tập chưa?** Kiểm tra tiên quyết, song hành, kết quả đã được công nhận, học lại/cải thiện và tải tín chỉ.
7. **Lớp học phần có thể nhận đăng ký không?** Kiểm tra đợt, trạng thái lớp, trùng lịch, chỉ tiêu và phạm vi tuyển lớp.
8. **Ngay lúc chốt còn hợp lệ không?** Kiểm tra lại các dữ kiện có thể đổi và ghi nhận kết quả một cách nhất quán.

Thứ tự trình bày trên phục vụ trao đổi. Một hệ thống có thể thu thập nhiều lý do cùng lúc, nhưng phải chỉ rõ lý do chặn chính, lý do bổ sung và các kiểm tra chưa thực hiện. Không nói “đủ mọi điều kiện, chỉ cần chờ chỗ” nếu thực tế mới kiểm tra trạng thái.

Sơ đồ dưới đây thể hiện các cổng quyết định cho một yêu cầu đăng ký có chỗ. Nhánh chưa đủ điều kiện không tạo lần đăng ký; nhánh danh sách chờ chỉ được đi tiếp nếu chính sách cho phép và người học chọn tham gia.

```mermaid
flowchart TD
    A["Yêu cầu đăng ký cho một hồ sơ và lớp cụ thể"] --> B["Xác định cơ sở, khóa, kỳ và phiên bản chính sách"]
    B --> C{"Dữ kiện và quyết định có xác định được không?"}
    C -->|Không| D["Cần xác minh hoặc chưa xác định do kỹ thuật; chưa nhận chỗ"]
    C -->|Có| E{"Trạng thái kỳ đích và hạn chế cho phép?"}
    E -->|Không| F["Trả lý do và bước xử lý; không tạo đăng ký"]
    E -->|Có| G{"Chương trình, tiên quyết, tải và lịch hợp lệ?"}
    G -->|Không| F
    G -->|Có| H["Xét lại dữ kiện ngay lúc chốt và kiểm soát suất cuối"]
    H --> I{"Dữ kiện còn hợp lệ?"}
    I -->|Không| F
    I -->|Có| J{"Nhận được chỗ theo thứ tự chốt?"}
    J -->|Có| K["Xác nhận một lần đăng ký và lưu căn cứ"]
    J -->|Không| L["Báo hết chỗ; đề nghị danh sách chờ nếu đủ điều kiện"]
    L --> M["Khi có chỗ: tạo lượt xét nhận chỗ mới"]
    M --> B
```

Vòng quay lại không phải tự nhận chỗ: chỉ phát sinh nếu đã có mục chờ hợp lệ và đến lượt theo chính sách. Lỗi lấy dữ liệu và mâu thuẫn quyết định đều chưa được nhận chỗ, nhưng cần giữ hai mã kết quả khác nhau như mục 5.2 để không báo nhầm là bị cấm học vụ.

### 5.2. Kết quả cần giàu hơn đúng/sai

| Kết quả | Ý nghĩa | Hướng tiếp theo |
|---|---|---|
| `ELIGIBLE_FOR_NEXT_CHECKS` | Vượt qua điều kiện trạng thái và hạn chế trong phạm vi đã xét | Tiếp tục xét chương trình, lớp và tài nguyên |
| `NOT_YET_ELIGIBLE` | Chưa hoàn tất điều kiện có thể bổ sung hoặc còn chờ hiệu lực | Nêu đúng bước cần hoàn tất, không hứa chắc có chỗ |
| `INELIGIBLE` | Chính sách không cho phép hành động trong phạm vi này | Nêu căn cứ và kênh đề nghị xử lý nếu có |
| `REVIEW_REQUIRED` | Dữ liệu mâu thuẫn, thiếu chính sách hoặc quyết định chưa xác thực | Chuyển đơn vị có thẩm quyền; chưa nhận chỗ |
| `TECHNICALLY_UNDETERMINED` | Chưa lấy được dữ liệu cần thiết do lỗi hệ thống | Giữ kết quả chưa xác định và cho thử lại an toàn |

Ví dụ thông báo hữu ích:

> Hồ sơ DT-24017 đang bảo lưu và chưa có quyết định tiếp tục học có hiệu lực cho kỳ 2026-HK2. Chưa thể đăng ký lớp CSDL-02. Bạn vẫn có thể xem kế hoạch học tập và gửi yêu cầu tiếp tục học.

Thông báo kém hữu ích:

> Không đủ điều kiện.

Lý do phải đủ để người học biết bước tiếp theo nhưng không công khai chi tiết nhạy cảm của hồ sơ cho người không có quyền. Nhân viên tài chính, giảng viên và cố vấn học tập không nhất thiết được xem cùng một lượng thông tin.

### 5.3. Dấu vết của một quyết định

Một kết quả phục vụ đối soát nên giữ:

- Mã yêu cầu, hồ sơ, lớp, hành động, kỳ và thời điểm đánh giá.
- Phiên bản trạng thái hồ sơ cùng quyết định học vụ đã dùng.
- Chương trình áp dụng và phiên bản chính sách.
- Kết quả từng nhóm điều kiện, mã lý do và những kiểm tra chưa hoàn thành.
- Ngoại lệ được sử dụng, người phê duyệt và phạm vi miễn.
- Thời điểm kết quả hết tính tham khảo hoặc điều kiện làm nó phải được tính lại.

Ví dụ minh họa cấu trúc dữ kiện, không phải lược đồ bắt buộc:

```yaml
requestId: DK-00851
trainingRecordId: DT-24017
institutionId: MH-DEMO
cohort: K24
curriculumVersion: CNTT-K24-v1
termId: 2026-HK2
sectionId: CSDL-02
action: REGISTER
evaluatedAt: "2027-01-05T09:10:00+07:00"
policyVersion: MH-DK-2026.2
trainingStatusVersion: 18
statusGate:
  result: NOT_YET_ELIGIBLE
  reasonCode: RETURN_DECISION_REQUIRED
remainingChecks:
  - PREREQUISITE
  - SCHEDULE
  - CAPACITY
registrationCreated: false
```

Kết quả này chưa khẳng định người học thiếu tiên quyết, trùng lịch hay hết chỗ. Nó chỉ ghi rõ các nhóm chưa xét và rằng chưa tạo lần đăng ký.

## 6. Chuyển trạng thái và tác động đến đăng ký

### 6.1. Từ tuyển sinh sang đang học

Cần xác định sự kiện nào chính thức tạo quyền: hoàn thành thủ tục, được xác nhận nhập học hay quyết định công nhận người học. Trong ví dụ, chỉ hồ sơ đã hoàn tất nhập học và được kích hoạt mới có quyền đăng ký có chỗ.

Nếu hệ thống tuyển sinh báo đã trúng tuyển nhưng hệ thống đào tạo chưa nhận đủ hồ sơ, phải thể hiện “đang chờ đồng bộ/xác minh”. Không tự kích hoạt từ một bản sao danh sách hoặc ảnh biên nhận do người học cung cấp.

Quy trình cần ngăn việc nhận một thông báo nhập học hai lần tạo ra hai hồ sơ đào tạo và hai lượt tranh chỗ cho cùng quan hệ đào tạo.

### 6.2. Đang học sang bảo lưu hoặc đình chỉ

Khi một quyết định có hiệu lực, cần xử lý riêng:

1. Các yêu cầu đăng ký chưa chốt.
2. Các mục danh sách chờ.
3. Các lần đăng ký đã xác nhận.
4. Học phí, hoàn phí và nghĩa vụ phát sinh.
5. Quyền dự thi và kết quả học tập liên quan.

Trong ví dụ, các yêu cầu mới bị chặn nếu quyết định bao phủ kỳ đích. Những lớp đã xác nhận được đưa vào danh sách cần xử lý theo quyết định và chính sách rút/hủy, không xóa hàng loạt.

Nếu một lần đăng ký được hủy do bảo lưu, cần giữ nguyên nhân hành chính, thời điểm, người xử lý và quan hệ với điều chỉnh học phí. Không ghi thành “người học tự rút” nếu người học không thực hiện hành động đó.

### 6.3. Bảo lưu sang tiếp tục học

Cần kiểm tra:

- Quyết định đã được phê duyệt hay mới là đơn đề nghị.
- Ngày hiệu lực có phù hợp kỳ đích không.
- Chương trình áp dụng khi quay lại là chương trình cũ, chương trình chuyển tiếp hay chương trình thay thế có quyết định.
- Các học phần cũ được giữ, quy đổi hoặc phải bổ sung ra sao.
- Hạn chế tài chính/hành chính còn tồn tại độc lập hay đã được gỡ.

Một quyết định tiếp tục học chỉ khôi phục quyền trong phạm vi đã quy định. Nó không tự công nhận mọi tín chỉ cũ, không tự bỏ tiên quyết và không đảm bảo còn chỗ.

### 6.4. Thôi học, tiếp nhận lại và tốt nghiệp

Không tự chuyển hồ sơ thôi học thành đang học chỉ vì người đó thanh toán được khoản nợ. Thanh toán và khôi phục quan hệ đào tạo là hai căn cứ khác nhau.

Khi được tiếp nhận lại, cơ sở phải xác định dùng hồ sơ cũ hay hồ sơ mới, chương trình áp dụng, kết quả được công nhận và mốc thời hạn đào tạo. Quyết định đó phải có trước khi hệ thống xét quyền đăng ký tương ứng.

Khi đã có quyết định công nhận tốt nghiệp, quyền xem bảng điểm và giải quyết sai sót vẫn có thể tồn tại. Những quyền này không đồng nghĩa với quyền đăng ký thêm lớp của chương trình đã kết thúc.

## 7. Các tình huống giao cắt bắt buộc phải kiểm chứng

### 7.1. Tiên quyết, phúc khảo và công nhận tín chỉ

Giả định `CNTT-K24-v1` yêu cầu đạt học phần “Cơ sở lập trình” trước khi đăng ký “Cấu trúc dữ liệu”. Theo `MH-KQ-2026.1` trong ví dụ:

- Chỉ dùng kết quả đã được công bố hợp lệ và có hiệu lực.
- Đơn phúc khảo đang xử lý không thay thế kết quả đang có hiệu lực.
- Công nhận tín chỉ chỉ có giá trị sau quyết định được phê duyệt, có hiệu lực và ánh xạ rõ học phần được thay thế.
- Kết quả được công nhận có thể thỏa tiên quyết mà không tạo ra một lần đăng ký hoặc một lần thi giả tại cơ sở.

Do đó:

- Hồ sơ đang học nhưng chưa đạt tiên quyết vẫn bị chặn ở bước điều kiện học phần.
- Hồ sơ đang bảo lưu nhưng đã đạt tiên quyết vẫn chưa có quyền đăng ký nếu chưa thỏa điều kiện quay lại.
- Nếu phúc khảo chuyển kết quả sang đạt sau khi một yêu cầu bị từ chối, yêu cầu cũ không tự biến thành đăng ký thành công. Cần xét lại bằng dữ kiện mới và kiểm tra chỗ hiện tại.
- Nếu quyết định công nhận tín chỉ có hiệu lực sau khi đã vào danh sách chờ, lúc nhận chỗ phải dùng dữ kiện hiện hành và giữ dấu vết phiên bản.

Quy tắc tiên quyết phải lấy từ chương trình của khóa hoặc quyết định chuyển tiếp được gán cho hồ sơ. Không áp điều kiện của K25 cho K24 chỉ vì danh mục học phần hiện đang hiển thị phiên bản K25.

### 7.2. Học lại, cải thiện và thi lại

Trong ví dụ, một người được quay lại học có thể muốn xử lý học phần chưa đạt:

- **Học lại:** đăng ký một lớp học phần để học lại; phát sinh lần đăng ký mới, liên kết với lịch sử học phần.
- **Học cải thiện:** học lại nhằm cải thiện kết quả đã đạt; quyền và cách tính kết quả tùy chính sách riêng.
- **Thi lại:** tham gia một lần thi bổ sung theo điều kiện thi; không mặc nhiên cần một lần đăng ký lớp mới.

Trạng thái đang học là một điều kiện chung, không thay thế việc xác định người học thuộc trường hợp nào. Không ghi đè lần đăng ký cũ hoặc sửa lần thi cũ thành lần mới để làm hồ sơ “có vẻ đang hợp lệ”.

### 7.3. Trùng lịch và thay đổi chương trình khi quay lại

Giả định hồ sơ DT-24017 đã được phép đăng ký trước kỳ quay lại. Người học chọn hai lớp có lịch trùng nhau. Quyết định tiếp tục học không miễn quy tắc lịch; yêu cầu thứ hai vẫn phải bị chặn nếu không có ngoại lệ hợp lệ.

Nếu hồ sơ được chuyển sang chương trình `CNTT-K24-TRANS-v2`, cần biết thời điểm phiên bản mới có hiệu lực và cách xử lý các đăng ký đã chọn. Không đổi chương trình giữa giao dịch mà vẫn dùng kết quả kiểm tra tiên quyết từ phiên bản cũ.

Lịch của lớp cũng có thể đổi sau đăng ký. Khi đó cần lập danh sách đăng ký bị ảnh hưởng và xử lý theo chính sách xung đột lịch, thay vì suy rằng lần đăng ký trước đây đã sai tại thời điểm nó được xác nhận.

### 7.4. Tranh suất cuối cùng

Hai hồ sơ cùng đang học, cùng đạt tiên quyết có thể cùng nhìn thấy một chỗ còn lại. Cả hai đều có quyền được xét, nhưng chỉ một yêu cầu được chiếm chỗ.

Yêu cầu nghiệp vụ cần nói rõ:

1. Kiểm tra quyền không giữ chỗ.
2. Xác nhận đăng ký phải bảo đảm chỉ tiêu không bị vượt do các yêu cầu đồng thời.
3. Ngay trước khi xác nhận, trạng thái và các hạn chế còn phải hợp lệ.
4. Yêu cầu thua suất cuối được báo hết chỗ hoặc được đề nghị vào danh sách chờ theo chính sách.
5. Gửi lại cùng một yêu cầu không tạo hai lần đăng ký hoặc hai nghĩa vụ học phí.

Nếu hồ sơ bị đình chỉ sau lúc xem màn hình nhưng trước lúc chốt, kết quả “đang học” trên màn hình không còn đủ căn cứ. Hệ thống cần xác định thứ tự chốt giao dịch với thay đổi trạng thái và xử lý theo thứ tự đã cam kết. Nếu quyết định được ghi nhận trễ hoặc có hiệu lực hồi tố, phải đi theo quy trình rà soát đăng ký bị ảnh hưởng.

### 7.5. Danh sách chờ không phải quyền giữ chỗ vô điều kiện

Một người có thể hợp lệ lúc vào hàng chờ nhưng không còn hợp lệ lúc có chỗ vì:

- Hồ sơ chuyển sang bảo lưu hoặc đình chỉ.
- Phát sinh hạn chế tài chính.
- Đã đăng ký lớp khác gây trùng lịch hoặc vượt tải.
- Đã học đủ học phần qua một quyết định công nhận tín chỉ.
- Hết thời hạn nhận chỗ hoặc ngoài phạm vi kỳ được phép quay lại.

Vì vậy, chuyển từ chờ sang đăng ký phải là một quyết định mới. Thứ tự hàng chờ quyết định ai được xét trước theo chính sách, không miễn điều kiện hồ sơ. Trong ví dụ, mục không hợp lệ được ghi rõ lý do và xử lý theo quy tắc hàng chờ; không tự giữ chỗ mãi hoặc nhảy qua mà không lưu dấu vết.

## 8. Ngoại lệ phải có phạm vi, không phải nút bỏ qua tất cả

Giả định cố vấn đề nghị cho một hồ sơ đang học bổ sung một học phần trong thời gian xét tốt nghiệp. Phê duyệt hợp lệ cần chỉ rõ:

- Hồ sơ và kỳ áp dụng.
- Học phần hoặc lớp được phép đăng ký.
- Quy tắc nào được miễn hoặc được thay thế.
- Thời hạn sử dụng.
- Người có thẩm quyền và căn cứ.
- Số lần sử dụng hoặc điều kiện thu hồi, nếu có.

Ví dụ, ngoại lệ cho học cải thiện không tự miễn trùng lịch, không tự tăng sĩ số lớp và không mở khóa tài chính. Một nhân viên có quyền sửa hồ sơ cũng không đồng nghĩa có quyền phê duyệt ngoại lệ học vụ.

Nếu muốn cho phép một hồ sơ bảo lưu quay lại, cần dùng quyết định tiếp tục học hoặc loại ngoại lệ được chính sách cho phép. Không âm thầm sửa trạng thái thành đang học để qua cổng kiểm tra rồi đổi lại sau.

Khi ngoại lệ hết hiệu lực hoặc bị thu hồi, cần xác định tác động với giao dịch chưa chốt và đăng ký đã tồn tại. Không suy rằng thu hồi ngoại lệ luôn hủy mọi kết quả quá khứ; phạm vi xử lý phải theo quyết định được phê duyệt.

## 9. Các ca kiểm chứng chấp nhận

Các ca sau đều sử dụng bối cảnh `MH-DEMO`, `CNTT-K24-v1` và `MH-DK-2026.2`. Nếu không nói khác, các điều kiện còn lại được giả định hợp lệ.

| Ca | Dữ kiện | Kết quả mong đợi |
|---|---|---|
| 1 | Đã trúng tuyển, tài khoản dùng được, hồ sơ chưa hoàn tất nhập học | Không tạo lần đăng ký có chỗ; nêu điều kiện nhập học còn thiếu. |
| 2 | Đang học, không có hạn chế, được học kỳ đích | Qua cổng trạng thái; tiếp tục kiểm tra chương trình, lịch và chỗ. |
| 3 | Đang học nhưng bị khóa giao dịch do tài chính | Chặn hành động thuộc phạm vi khóa; không đổi trạng thái thành thôi học. |
| 4 | Đang bảo lưu, mới gửi đơn tiếp tục học | Chưa đủ điều kiện đăng ký kỳ quay lại. |
| 5 | Đang bảo lưu, có quyết định tiếp tục học hiệu lực ngày 11/01/2027 | Được xét đăng ký trước cho kỳ đích theo quy tắc minh họa. |
| 6 | Như ca 5 nhưng quyết định có hiệu lực ngày 01/02/2027 | Không thỏa điều kiện quay lại trước khi kỳ bắt đầu; chuyển xử lý theo chính sách, không tự cho học một phần kỳ. |
| 7 | Đăng ký trên hồ sơ đang học ngành A; hồ sơ ngành B bị bảo lưu | Không lấy trạng thái B chặn A nếu quyết định chỉ có phạm vi B. |
| 8 | Có tên trong hàng chờ; trước lúc nhận chỗ xuất hiện quyết định đình chỉ bao phủ kỳ | Không tự động nhận chỗ; lưu lý do và xử lý mục chờ theo quy tắc. |
| 9 | Hai hồ sơ đủ điều kiện cùng yêu cầu suất cuối | Tối đa một lần đăng ký được xác nhận; không vượt chỉ tiêu và không thu phí hai lần cho cùng yêu cầu. |
| 10 | Đã có lần đăng ký hợp lệ, sau đó có quyết định bảo lưu ảnh hưởng kỳ | Giữ lịch sử; chuyển xử lý đăng ký và học phí bị ảnh hưởng, không xóa bản ghi. |
| 11 | Đang học, chưa đạt tiên quyết, phúc khảo chưa có kết quả | Không dùng đơn phúc khảo như bằng chứng đã đạt. |
| 12 | Đang học, có tín chỉ được công nhận hợp lệ đáp ứng tiên quyết | Dùng quyết định công nhận để xét điều kiện; không tạo lần thi giả. |
| 13 | Đang xét tốt nghiệp, còn thiếu một học phần | Được xét tiếp cho học phần còn thiếu trong phạm vi chính sách minh họa. |
| 14 | Đã có quyết định công nhận tốt nghiệp; vẫn đăng nhập và xem điểm được | Không cho đăng ký mới trong chương trình đã kết thúc. |
| 15 | Trạng thái và quyết định học vụ mâu thuẫn, không chọn được dữ kiện có hiệu lực | Trả cần xác minh; chưa nhận chỗ, không suy ra mặc định được phép. |
| 16 | Dịch vụ hồ sơ không phản hồi | Trả chưa xác định do kỹ thuật; thử lại an toàn, không giả thành bị cấm học vụ. |

Bổ sung ca biên cho đúng khoảnh khắc bắt đầu/kết thúc hiệu lực, đầu/cuối đợt đăng ký, quyết định thay thế quyết định cũ và yêu cầu đăng ký được gửi lại sau khi mất kết nối.

## Sản phẩm mẫu: sổ quyết định đăng ký đầu-cuối

### Bối cảnh và dữ kiện

Vẫn dùng bộ quy tắc minh họa của Học viện Minh Hải. Lớp “Cấu trúc dữ liệu” `CTDL-01` trong kỳ `2026-HK2` còn một chỗ. Chương trình `CNTT-K24-v1` yêu cầu đã đạt “Cơ sở lập trình”. Không có xung đột lịch hay vượt tải ở ba hồ sơ sau.

Tại 09:00 ngày 05/01/2027:

- **DT-A:** đang bảo lưu đến trước ngày 11/01/2027; đã có quyết định tiếp tục học được phê duyệt, hiệu lực ngày 11/01/2027; đã đạt tiên quyết; không có hạn chế tài chính.
- **DT-B:** đang học; chưa đạt tiên quyết; đã nộp đơn phúc khảo nhưng chưa có kết quả mới; không có hạn chế tài chính.
- **DT-C:** đang học; đã có quyết định công nhận tín chỉ hợp lệ đáp ứng tiên quyết; đang có khóa đăng ký do tài chính.

Diễn biến tiếp theo:

1. DT-A đăng ký và nhận được chỗ cuối lúc 09:01.
2. Lúc 09:03, bộ phận tài chính ghi nhận đối soát xong và gỡ khóa của DT-C.
3. DT-C yêu cầu đăng ký lúc 09:04, sau đó chọn vào danh sách chờ nếu hết chỗ.
4. Ngày 06/01/2027, có quyết định đình chỉ DT-C bao phủ toàn bộ kỳ đích.
5. Ngày 07/01/2027, DT-A rút lớp đúng hạn, làm xuất hiện một chỗ.
6. Giả định hệ thống chuyển người đầu hàng chờ sang bước xét nhận chỗ ngay khi xuất hiện chỗ.

### Sản phẩm đầu ra: sổ quyết định và trạng thái cuối

Sổ dưới là đầu ra hoàn chỉnh cho diễn biến đã cho, dùng chung phạm vi `MH-DEMO / DT-A hoặc DT-B hoặc DT-C / CNTT-K24-v1 / 2026-HK2 / CTDL-01 / MH-DK-2026.2`. Các mã `DK-A-01`, `DK-C-01`, `CHO-C-01` và `LK-A-01` là mã minh họa bổ sung để liên kết sự kiện, không phải quy tắc mã hóa của cơ sở.

| Mốc và hành động | Kết luận nghiệp vụ | Biến động bản ghi và chỗ |
|---|---|---|
| 05/01, 09:00, đối chiếu DT-A | Qua trạng thái nhờ quyết định tiếp tục học phù hợp; còn phải chốt chỗ | Chỉ là kết quả xét, chưa có lần đăng ký và chưa giữ chỗ |
| 05/01, 09:00, đối chiếu DT-B | Qua trạng thái, nhưng chặn ở tiên quyết theo kết quả đang hiệu lực | Không có đăng ký; lưu lý do thiếu tiên quyết, không dùng đơn phúc khảo thay kết quả |
| 05/01, 09:00, đối chiếu DT-C | Tín chỉ công nhận đáp ứng tiên quyết, nhưng khóa tài chính chặn giao dịch | Không có đăng ký; lưu khóa và quyết định công nhận thành hai căn cứ riêng |
| 05/01, 09:01, yêu cầu `DK-A-01` | Các kiểm tra còn lại đạt và DT-A nhận chỗ cuối | Tạo `LK-A-01` đã xác nhận; số chỗ còn lại từ 1 về 0; một nghĩa vụ phí theo chính sách |
| 05/01, 09:03, gỡ khóa DT-C | Hạn chế tài chính hết hiệu lực, không thu hồi chỗ của DT-A | Cập nhật căn cứ tài chính; không đổi chủ chỗ và không tạo đăng ký cho DT-C |
| 05/01, 09:04, yêu cầu `DK-C-01` và chọn chờ | Hồ sơ hợp lệ để được xét nhưng lớp hết chỗ | Không tạo đăng ký có chỗ; tạo `CHO-C-01` đang chờ; không tính phí đăng ký có chỗ |
| 06/01, quyết định đình chỉ DT-C | Đánh dấu mục chờ chịu ảnh hưởng; tại đây không còn đủ điều kiện kỳ đích | Giữ lịch sử `CHO-C-01`; không nhận chỗ và không xóa căn cứ vào chờ trước đó |
| 07/01, DT-A rút và xét nhận chỗ cho DT-C | Rút hợp lệ làm trống một chỗ; DT-C bị chặn vì đình chỉ | Chuyển `LK-A-01` sang đã rút, liên kết xử lý phí; ghi lượt xét `CHO-C-01` không nhận chỗ do đình chỉ |

Trạng thái cuối: DT-A có một lần đăng ký đã rút; DT-B chưa có lần đăng ký; DT-C có lịch sử mục chờ nhưng không có lần đăng ký có chỗ. Một chỗ vừa được giải phóng chưa được cấp cho DT-C; xử lý người tiếp theo theo quy tắc hàng chờ, không giữ vô hạn cho mục bị chặn. Không có lần thi nào phát sinh. Bài toán không cho biểu phí nên chỉ ghi yêu cầu điều chỉnh/đối soát phí, không tự kết luận số tiền hoàn.

### Giải thích kết quả và căn cứ phải lưu

- **DT-A:** được xét đăng ký trước kỳ quay lại vì đã có quyết định phù hợp. Đã đạt tiên quyết và không có hạn chế, nên có thể được xác nhận nếu thắng kiểm tra chỗ. Lần đăng ký lúc 09:01 là một bản ghi riêng, không phải việc đổi trạng thái bảo lưu thành đang học sớm.
- **DT-B:** qua điều kiện trạng thái nhưng chưa đạt tiên quyết theo kết quả hiện hành. Đơn phúc khảo không tạo quyền đăng ký và không tạo lần thi mới.
- **DT-C lúc 09:00:** đã đáp ứng tiên quyết bằng công nhận tín chỉ, nhưng bị chặn bởi hạn chế tài chính. Không cần tạo lịch sử học hay thi giả để chứng minh tiên quyết.
- **DT-C lúc 09:04:** có thể được xét lại sau khi khóa được gỡ. Chỗ đã thuộc DT-A nên không được lấy lại; nếu các điều kiện vẫn hợp lệ thì vào hàng chờ, chưa có lần đăng ký có chỗ.
- **Ngày 07/01:** phải xét lại DT-C. Quyết định đình chỉ đã ảnh hưởng kỳ đích nên DT-C không được nhận chỗ. Mục chờ được cập nhật theo quy tắc và giữ lý do; không tạo đăng ký rồi mới hủy để “hoàn tất lượt”.
- **Dấu vết cần có:** các phiên bản trạng thái, quyết định tiếp tục học/đình chỉ, phiên bản chương trình và chính sách, quyết định công nhận tín chỉ, thời điểm gỡ khóa tài chính, thời điểm nhận/rút chỗ, mã yêu cầu và kết quả xét lại. Toàn bộ diễn biến chưa phát sinh lần thi nào.

### Điểm phân tích thiết kế và nhánh ngoại lệ

1. **Quyền và chỗ có hai kết quả riêng:** DT-A hợp lệ lúc 09:00 nhưng đến 09:01 mới có `LK-A-01`. Nhờ vậy người thua suất cuối không bị báo nhầm là mất tư cách học vụ.
2. **Tách hiệu lực của từng căn cứ:** Gỡ khóa DT-C chỉ thay hạn chế tài chính; không thay đổi lần đăng ký của DT-A và không làm mất căn cứ đình chỉ đến sau. Chương trình K24 và các phiên bản chính sách vẫn gắn với từng lượt xét.
3. **Lưu đối tượng đúng bản chất:** `CHO-C-01`, `LK-A-01`, quyết định công nhận và kết quả phúc khảo là các đối tượng khác nhau. Không tạo lần thi giả, không biến mục chờ thành đăng ký để rồi hủy, không xóa đăng ký đã rút.
4. **Nhánh biên gửi lại sau mất kết nối:** Nếu DT-A không nhận được phản hồi 09:01 rồi gửi lại cùng `DK-A-01`, trả lại kết quả đã chốt và tham chiếu `LK-A-01`, không tạo lần đăng ký hay nghĩa vụ phí thứ hai. Nếu là yêu cầu mới thật sự thì phải xét lại trạng thái hiện hành và quy tắc chống đăng ký trùng, không mặc định đó là lần gửi lại.

Tiêu chí chấp nhận mẫu: **Cho trước** `CHO-C-01` đã vào hàng chờ hợp lệ ngày 05/01 và quyết định đình chỉ đã xác thực bao phủ kỳ, **khi** chỗ xuất hiện ngày 07/01 và đến lượt xét DT-C, **thì** không cấp chỗ, ghi lý do đình chỉ và căn cứ quyết định, giữ lịch sử mục chờ và tiếp tục xử lý hàng chờ theo chính sách. Đây là ngoại lệ thay đổi điều kiện sau khi vào chờ, không phải sai sót của quyết định ngày 05/01.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Có mã sinh viên hoặc đăng nhập được là cho đăng ký | Nhầm xác thực tài khoản với quan hệ đào tạo; người chưa nhập học vẫn chiếm chỗ | Sai: mở quyền từ tài khoản. Đúng: yêu cầu hồ sơ đào tạo đã xác nhận và xét quyền cho kỳ đích |
| Đặt một trạng thái chung trên cá nhân | Bỏ phạm vi chương trình; bảo lưu ngành B chặn nhầm ngành A | Gắn trạng thái với mã hồ sơ, cơ sở và quyết định có phạm vi; chỉ chặn A nếu căn cứ thực sự bao phủ A |
| Chỉ đọc trạng thái hôm nay | Bỏ kỳ học và khoảng hiệu lực; chặn nhầm người được phép đăng ký trước kỳ quay lại | Xét ngày hiệu lực, kỳ đích, thời điểm ghi nhận riêng; áp quy tắc bảo lưu của `MH-DK-2026.2` thay vì đổi trạng thái sớm |
| Dùng chương trình hoặc quy chế mới nhất cho mọi khóa | Mất điều khoản chuyển tiếp; từ chối sai tiên quyết của K24 theo yêu cầu K25 | Chốt phiên bản gán cho hồ sơ và quyết định chuyển đổi; lưu phiên bản đã dùng cùng kết quả |
| Mở khóa từ ảnh thanh toán hoặc đơn tiếp tục học | Căn cứ chưa xác thực, chưa phê duyệt hoặc chưa đúng hiệu lực; cấp quyền khi điều kiện còn thiếu | Chỉ dùng đối soát từ nguồn có thẩm quyền và quyết định đã phê duyệt; đang chờ xác minh thì chưa nhận chỗ |
| Rút lớp cũ rồi mới thử nhận lớp mới | Xem đổi lớp là hai thao tác rời rạc; người học mất cả hai lớp nếu lớp mới bị chặn | Định nghĩa đổi thất bại phải giữ lớp cũ; muốn rút riêng phải có yêu cầu rút độc lập và đúng hạn |
| Dùng kết quả xét ban đầu như vé giữ chỗ, tự cấp chỗ khi ra khỏi hàng chờ | Dữ kiện đã đổi hoặc hai yêu cầu cùng thấy một chỗ; vượt chỉ tiêu hay cấp chỗ cho hồ sơ bị đình chỉ | Xét lại tại lúc chốt và nhận chỗ; một suất cuối chỉ xác nhận cho một yêu cầu, lưu lý do mục chờ không còn hợp lệ |
| Coi đơn phúc khảo là đã đạt, công nhận tín chỉ là lần thi tại trường | Nhầm quy trình xử lý với kết quả có hiệu lực; lách tiên quyết và làm sai lịch sử học tập | Dùng kết quả hiện hành cho đến khi có kết quả thay thế; lưu quyết định công nhận và ánh xạ học phần, không tạo thi giả |
| Xóa lần đăng ký khi bảo lưu hoặc thôi học | Nhầm hết quyền tương lai với chưa từng đăng ký; mất đối soát học phí và tiến trình học | Chuyển trạng thái theo quyết định, giữ thời điểm, lý do hành chính và liên kết xử lý phí; không gán thành tự rút |
| Một ngoại lệ bỏ mọi hạn chế hoặc người sửa dữ liệu tự phê duyệt | Không tách phạm vi miễn và thẩm quyền; ngoại lệ học cải thiện vượt cả khóa tài chính, lịch, sĩ số | Ghi rõ quy tắc được miễn, kỳ/lớp, hạn dùng, người có thẩm quyền; kiểm tra các quy tắc không được miễn như bình thường |

## Bài thực hành

Các bài độc lập dưới đây dùng `MH-DEMO`, kỳ `2026-HK2`, chương trình `CNTT-K24-v1` và các chính sách minh họa tại mục 4, trừ dữ kiện nêu riêng. Không cộng kết quả hoặc chỗ học giữa các bài.

### Bài 1. Quyền thuộc hồ sơ nào?

**Đầu vào:** Tại 09:00 ngày 05/01/2027, một người có tài khoản hoạt động và hai hồ sơ chính quy K24: DT-101 đang học CNTT, DT-102 bảo lưu ngành Kinh tế và chưa có quyết định tiếp tục học. Hai lớp `CTDL-11` và `KT-11` lần lượt chỉ nhận hồ sơ ngành tương ứng; mỗi lớp còn 5 chỗ. Trên hồ sơ đúng ngành, mọi điều kiện ngoài trạng thái đều đạt. Quyết định bảo lưu chỉ áp dụng DT-102.

**Đầu ra:** Lập ba dòng quyết định cho DT-101 đăng ký `CTDL-11`, DT-102 đăng ký `KT-11`, DT-102 đăng ký `CTDL-11`. Mỗi dòng ghi phạm vi, cổng chặn hoặc cổng đạt, có thể xác nhận đăng ký hay chưa và vì sao không dùng tài khoản làm căn cứ thay thế.

### Bài 2. Hiệu lực và ranh giới đợt đăng ký

**Đầu vào:** DT-201 đang bảo lưu, đã có quyết định tiếp tục học được phê duyệt cho kỳ đích, hiệu lực 11/01/2027. Quyết định được hệ thống ghi nhận ngày 05/01; không có hạn chế khác, lớp còn chỗ và mọi kiểm tra còn lại đạt. Xét độc lập hai thời điểm yêu cầu: 16:59 ngày 08/01 và đúng 17:00 ngày 08/01 theo múi giờ cơ sở. Thêm một hồ sơ DT-202 có cùng dữ kiện nhưng quyết định chỉ hiệu lực từ 01/02/2027, yêu cầu lúc 16:59 ngày 08/01. Không có ngoại lệ gia hạn hoặc cho học một phần kỳ.

**Đầu ra:** Ba kết luận riêng gồm quyền theo hồ sơ, kết quả cổng thời gian, có tạo đăng ký không và căn cứ. Nêu vì sao không lấy ngày nhập quyết định thay cho ngày hiệu lực.

### Bài 3. Học lại tranh suất cuối và gửi lại yêu cầu

**Đầu vào:** DT-301 và DT-302 đang học, đều có lần đăng ký CTDL cũ đã kết thúc với kết quả chưa đạt; quy tắc ví dụ cho phép học lại. Tại 09:00 ngày 05/01, lớp `CTDL-31` còn một chỗ, tiên quyết và tải đều đạt. Kết quả xem trước của cả hai là hợp lệ. Trước lúc chốt, DT-302 nhận đăng ký một lớp khác có lịch trùng `CTDL-31`, không có ngoại lệ. DT-301 vẫn hợp lệ và yêu cầu `R-301` chốt trước; người học gửi lại đúng `R-301` vì mất phản hồi. Không có yêu cầu đăng ký thi lại.

**Đầu ra:** Lập kết quả cho hai hồ sơ và lần gửi lại, số lần đăng ký mới tối đa, số chỗ còn lại, tác động lên lần đăng ký cũ và số lần thi mới phát sinh. Chỉ rõ dữ kiện nào khiến kết quả xem trước của DT-302 không còn dùng được.

### Bài 4. Phúc khảo, công nhận và thay đổi trạng thái trong hàng chờ

**Đầu vào:** DT-401 đang học, lớp `CTDL-41` hết chỗ. Ngày 05/01 lúc 09:00, người học chưa đạt “Cơ sở lập trình”, chỉ có đơn phúc khảo; lúc 10:00 có quyết định công nhận tín chỉ đã phê duyệt, có hiệu lực ngay và ánh xạ đáp ứng tiên quyết này. Khi xét lại lúc 10:05, mọi điều kiện khác hợp lệ, người học chọn vào hàng chờ. Lúc 11:00, ghi nhận quyết định đình chỉ bao phủ toàn kỳ đích; lớp có một chỗ lúc 11:30 và DT-401 đến lượt xét. Chính sách giả định riêng của bài: mục chờ không còn đủ điều kiện sẽ kết thúc với lý do, không giữ chỗ và chuyển xét người kế tiếp; mọi lượt xét đều lưu lịch sử.

**Đầu ra:** Viết bốn dòng quyết định tại 09:00, 10:05, 11:00, 11:30; ghi đối tượng nào được tạo/cập nhật, lý do và căn cứ. Viết thêm một tiêu chí chấp nhận cho việc không tạo lần thi giả từ quyết định công nhận. Không tự cho kết quả phúc khảo vì đề chưa cung cấp.

## Đáp án gợi ý

<details>
<summary>Đáp án bốn bài thực hành</summary>

**Bài 1.**

| Yêu cầu | Kết quả và giải thích |
|---|---|
| DT-101 → CTDL-11 | Đúng phạm vi CNTT, đang học và mọi điều kiện khác đạt nên có thể xác nhận một lần đăng ký khi chốt; bảo lưu DT-102 không bao phủ hồ sơ này |
| DT-102 → KT-11 | Đúng ngành nhưng bảo lưu chưa có quyết định quay lại phù hợp nên chưa được đăng ký; còn chỗ không thay điều kiện hồ sơ |
| DT-102 → CTDL-11 | Sai phạm vi ngành của lớp và cũng chưa thỏa điều kiện bảo lưu; không tạo đăng ký, có thể trả lý do phạm vi trước và ghi kiểm tra trạng thái nếu đã thực hiện |

Tài khoản chỉ cho phép thao tác của đúng người; không xác nhận rằng từng quan hệ đào tạo đủ quyền theo học. Không mượn trạng thái DT-101 để đăng ký cho DT-102.

**Bài 2.** DT-201 lúc 16:59 được xét trước kỳ quay lại theo quyết định hiệu lực đúng ngày bắt đầu kỳ, còn trong đợt và mọi điều kiện đạt nên có thể tạo đăng ký khi chốt. Đúng 17:00 vẫn có căn cứ quay lại phù hợp nhưng đã ngoài khoảng đăng ký kết thúc trước 17:00 nên không tạo đăng ký. DT-202 lúc 16:59 còn trong đợt nhưng ngày quay lại 01/02 muộn hơn ngày bắt đầu kỳ 11/01, không đạt quy tắc minh họa nên không được đăng ký kỳ này. Ngày 05/01 chỉ là ngày ghi nhận dữ liệu, không đổi phạm vi hiệu lực của quyết định hay mở ngoại lệ học một phần kỳ.

**Bài 3.** DT-301 được xác nhận đúng một lần đăng ký mới cho lần học lại khi `R-301` chốt; số chỗ còn lại về 0. Gửi lại cùng mã trả cùng kết quả và bản ghi, không thêm đăng ký hay nghĩa vụ phí. DT-302 bị chặn do lịch hiện hành xung đột, không chỉ do hết chỗ; không được vào chờ nếu điều kiện lịch của chính sách vẫn chưa đạt. Hai lần đăng ký cũ và kết quả chưa đạt được giữ; lần mới của DT-301 liên kết lịch sử nhưng không ghi đè. Không có lần thi mới vì đề chỉ nói đăng ký học lại, không phải tổ chức hay đăng ký một lần thi. Thay đổi lịch sau khi xem trước là lý do bắt buộc xét lại ngay lúc chốt.

**Bài 4.**

| Mốc | Đáp án và lý do |
|---|---|
| 09:00 | Không tạo đăng ký hay mục chờ: chưa đạt tiên quyết theo kết quả hiện hành; đơn phúc khảo chưa phải kết quả thay thế |
| 10:05 | Xét lại với quyết định công nhận hiệu lực từ 10:00; đủ điều kiện nhưng hết chỗ nên tạo mục chờ, không tạo đăng ký có chỗ |
| 11:00 | Ghi nhận quyết định đình chỉ và đánh dấu mục chờ chịu ảnh hưởng; theo quy tắc riêng có thể kết thúc mục chờ ngay khi đã xác định không hợp lệ, nhưng phải giữ lý do và lịch sử |
| 11:30 | Không cấp chỗ cho DT-401 dù mục vẫn đang chờ xử lý hay đã kết thúc; lưu kết quả kiểm tra hiện hành, kết thúc mục với lý do đình chỉ nếu chưa làm và chuyển xét người kế tiếp |

Tiêu chí chấp nhận: **Cho trước** quyết định công nhận có hiệu lực ánh xạ đúng học phần tiên quyết, **khi** xét quyền lúc 10:05, **thì** ghi căn cứ tiên quyết là quyết định đó và không tạo lần thi hoặc lần đăng ký giả cho học phần được công nhận. Phúc khảo vẫn chưa có kết luận trong dữ kiện, vì vậy không sửa kết quả theo suy đoán.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một kết quả `ELIGIBLE_FOR_NEXT_CHECKS` không phải giấy xác nhận đã đăng ký thành công?
2. Kỳ học và đợt đăng ký khác nhau thế nào khi xét hồ sơ bảo lưu có quyết định quay lại?
3. Học lại một học phần, đổi lớp học phần và thi lại khác nhau ở đối tượng bản ghi nào?
4. Điều gì xảy ra nếu quyết định đình chỉ được nhập trễ nhưng có hiệu lực trước thời điểm một đăng ký đã chốt?
5. Ngoại lệ cho phép học cải thiện có tự gỡ khóa tài chính hoặc cho vượt sĩ số không? Vì sao?
6. Vì sao phải tách `REVIEW_REQUIRED` khỏi `TECHNICALLY_UNDETERMINED`, dù cả hai đều chưa được nhận chỗ?

<details>
<summary>Đáp án sáu câu hỏi tự kiểm tra</summary>

1. Kết quả đó chỉ xác nhận các cổng đã nêu trong phạm vi xét. Còn phải qua chương trình, điều kiện học phần, lịch, chỗ và kiểm tra tại lúc chốt; nó không chiếm chỉ tiêu hay tạo lần đăng ký.
2. Kỳ học là khoảng theo học, đợt đăng ký là khoảng được gửi/chốt giao dịch. Người bảo lưu có thể đăng ký trước kỳ quay lại nếu chính sách cho phép, quyết định đáp ứng ngày bắt đầu kỳ và giao dịch còn trong đợt; không cần đổi trạng thái thành đang học trước hiệu lực.
3. Học lại tạo lần đăng ký mới vào lớp tổ chức trong một kỳ; đổi lớp chuyển việc học giữa hai lớp theo quy tắc giữ lớp cũ nếu đổi thất bại; thi lại là lần đánh giá theo điều kiện thi, không tự tạo lần đăng ký học mới. Học phần trong chương trình không bị nhân bản chỉ vì có nhiều lần học hay thi.
4. Phải giữ cả thời điểm hiệu lực và ghi nhận, giữ kết quả chốt trước đó rồi đưa đăng ký bị ảnh hưởng vào quy trình rà soát có thẩm quyền. Không xóa lịch sử, cũng không giả rằng hệ thống đã biết quyết định tại thời điểm chốt.
5. Không, trừ khi quyết định có thẩm quyền nêu rõ chính những quy tắc đó được miễn trong phạm vi hợp lệ. Miễn điều kiện học cải thiện không tự miễn các điều kiện tài chính, lịch, chỗ và thẩm quyền độc lập.
6. `REVIEW_REQUIRED` cần người có thẩm quyền phân giải dữ liệu/quyết định; `TECHNICALLY_UNDETERMINED` cần khôi phục truy xuất và thử lại an toàn. Gộp chúng thành bị cấm học vụ khiến người học xử lý sai nơi và làm mất dấu nguyên nhân thực.

</details>

## Checklist nghiệm thu

- [ ] Mỗi quyết định chỉ rõ hồ sơ, cơ sở, khóa, phiên bản chương trình, kỳ đích, lớp và hành động, không dùng cờ chung trên cá nhân.
- [ ] Ma trận trạng thái phân biệt được chờ nhập học, bảo lưu, đình chỉ, thôi học, đang xét tốt nghiệp và đã công nhận tốt nghiệp.
- [ ] Phiên bản chính sách và quyết định chuyển tiếp của khóa được ghi lại; không thay bằng bản mới nhất ngoài phạm vi.
- [ ] Hiệu lực, thời điểm ghi nhận, múi giờ và ranh giới đóng/mở đợt được kiểm tra bằng ca đạt và không đạt.
- [ ] Khóa tài chính và hạn chế khác có phạm vi độc lập; chỉ mở bằng căn cứ đã xác thực, không từ ảnh hoặc đơn đang chờ duyệt.
- [ ] Kết quả cổng trạng thái nêu kiểm tra đã làm/chưa làm; chưa có chỗ thì không trình bày như đăng ký thành công.
- [ ] Tiên quyết dùng kết quả hoặc tín chỉ công nhận có hiệu lực; phúc khảo chưa kết luận không được coi là đã đạt.
- [ ] Học phần, lớp học phần, kỳ, lần đăng ký học lại và lần thi có dấu vết riêng, không ghi đè hay tạo lịch sử giả.
- [ ] Trùng lịch, suất cuối và nhận chỗ từ hàng chờ được xét lại lúc chốt; gửi lại cùng yêu cầu không tăng đăng ký/phí.
- [ ] Đổi lớp thất bại giữ lớp cũ; bảo lưu hoặc đình chỉ sau đăng ký giữ lịch sử và liên kết xử lý phí đúng nguyên nhân.
- [ ] Ngoại lệ nêu quy tắc được miễn, phạm vi, thời hạn, thẩm quyền; các điều kiện ngoài phạm vi vẫn được kiểm tra.
- [ ] Người học thấy lý do và bước tiếp theo cần thiết; nhân sự chỉ thấy dữ liệu hồ sơ theo quyền, có dấu vết rà soát khi quyết định nhập trễ.

## Điểm chốt

Quyền đăng ký là quyết định có phạm vi và thời điểm. Nó gắn với một hồ sơ đào tạo, cơ sở, chương trình của khóa, kỳ học, hành động và phiên bản chính sách cụ thể.

Trạng thái hợp lệ chỉ mở đường cho các bước xét tiếp. Đăng ký thành công còn cần điều kiện học phần, lịch, chỗ và các hạn chế độc lập. Mọi thay đổi về bảo lưu, tiếp tục học, thôi học, tốt nghiệp, phúc khảo hoặc công nhận tín chỉ đều phải giữ được căn cứ và lịch sử, thay vì sửa dữ liệu để vượt cổng kiểm tra.

## Tài liệu tham khảo

Các nguồn sau dùng để đối chiếu thuật ngữ, khung đào tạo và mô hình dữ liệu, không thay thế quy chế đang có hiệu lực của từng cơ sở. Khi áp dụng phải xác nhận văn bản, phiên bản, phạm vi và điều khoản chuyển tiếp thực tế; bộ quy tắc Minh Hải trong bài vẫn chỉ là giả định.

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học**. Tra cứu các nội dung đăng ký học tập, nghỉ học tạm thời/thôi học, công nhận kết quả học tập và xét tốt nghiệp để xác định những căn cứ cần hỏi cơ sở; không suy ra mọi quyền cụ thể trong ví dụ từ tên thông tư. Cổng chính thức: [Bộ Giáo dục và Đào tạo](https://moet.gov.vn/), tìm theo số văn bản.
2. **European Commission, ECTS Users’ Guide 2015**. Tra cứu quan hệ giữa chương trình, học phần, tín chỉ, tích lũy và công nhận kết quả; dùng để phân biệt đạt/công nhận tín chỉ với quyền đăng ký hoặc nhận chỗ của một lớp cụ thể. Cổng chính thức: [European Education Area](https://education.ec.europa.eu/), tìm theo tên hướng dẫn ECTS.
3. **1EdTech, Edu-API Specification**. Tra cứu mô hình thông tin giáo dục như người học, kỳ học, học phần được tổ chức và tham gia lớp; dùng đối chiếu cách giữ các phạm vi riêng khi trao đổi dữ liệu phục vụ kiểm tra đăng ký, không xem chuẩn trao đổi dữ liệu là bộ quy tắc cấp quyền học vụ. Cổng tiêu chuẩn chính thức: [1EdTech](https://www.1edtech.org/), tìm theo tên Edu-API.
