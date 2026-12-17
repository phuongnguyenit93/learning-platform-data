# Sĩ số tối thiểu, sức chứa và phần chỉ tiêu dự phòng

> **Trọng tâm bài học:** Tách ngưỡng xét tổ chức lớp, trần cấp suất và các nguồn suất để giải thích đúng vì sao một lớp còn chỗ nhưng một sinh viên chưa được đăng ký. **Nguyên tắc cốt lõi:** Mỗi suất chỉ được chiếm dụng một lần, trong giới hạn khả thi và theo đúng chương trình của khóa, phiên bản chính sách, thời điểm cùng thẩm quyền áp dụng.

## Mục tiêu học tập

- Phân biệt sĩ số tối thiểu, sức chứa khả thi, chỉ tiêu cấp suất, suất ưu tiên và vùng đệm quản lý.
- Tính số suất khả dụng của từng nguồn từ đăng ký xác nhận và giữ chỗ còn hiệu lực, không chồng đếm sinh viên thuộc nhiều nhóm.
- Kiểm chứng việc cấp suất cuối và chuyển nguồn dự phòng bằng các điều kiện nghiệm thu cụ thể.
- Xử lý danh sách chờ, giảm sức chứa và lớp dưới ngưỡng bằng quyết định có căn cứ thay vì tự động bỏ qua điều kiện học vụ.
- Thiết kế hồ sơ đối soát truy được chương trình từng khóa, chính sách áp dụng và lịch sử điều chỉnh suất.

## 1. Ba giới hạn khác nhau của một lớp học phần

Một lớp học phần có thể còn ghế trong phòng nhưng không còn suất đăng ký cho mọi sinh viên. Ngược lại, lớp đã đủ sinh viên để tổ chức vẫn có thể phải giảm chỉ tiêu vì đổi sang phòng nhỏ hơn. Để phân tích đúng, cần tách ba quyết định:

- **Sĩ số tối thiểu:** lớp cần bao nhiêu lượt đăng ký hợp lệ tại mốc xét để được tổ chức theo chính sách của cơ sở đào tạo?
- **Sức chứa và chỉ tiêu mở đăng ký:** lớp có thể tiếp nhận tối đa bao nhiêu sinh viên sau khi xét phòng học, thiết bị, giảng viên và các thành phần học bắt buộc?
- **Phần chỉ tiêu dự phòng:** trong giới hạn được phép tiếp nhận, phần nào chưa mở đại trà, đang dành cho nhóm ưu tiên hoặc được giữ để xử lý phát sinh có phê duyệt?

Không thể dùng một trường `maxStudents` để trả lời cả ba câu hỏi. Cũng không thể coi mọi chỗ trống là chỗ được cấp ngay cho bất kỳ người đăng ký nào.

Các con số và quy tắc trong bài là **tình huống giả lập của Cơ sở đào tạo Sao Mai**, không phải quy định học vụ chung. Khi dùng cho một trường thật, phải thay bằng văn bản, thẩm quyền, phiên bản chính sách, phạm vi áp dụng và mốc hiệu lực của chính cơ sở đó.

## 2. Xác định đúng đối tượng đang được đếm

| Đối tượng | Ý nghĩa trong bài toán sĩ số | Ví dụ giả lập |
|---|---|---|
| Học phần | Đơn vị kiến thức thuộc chương trình; không tự mang một số ghế dùng chung cho mọi kỳ | `CS210` Cấu trúc dữ liệu |
| Lớp học phần | Một lần tổ chức cụ thể của học phần, có kỳ học, lịch và chỉ tiêu riêng | `CS210-01`, kỳ `HK1-2027` |
| Kỳ học | Khoảng thời gian tổ chức đào tạo và áp dụng các cửa sổ nghiệp vụ | Đăng ký, điều chỉnh, chốt lớp trong `HK1-2027` |
| Lần đăng ký | Bản ghi một sinh viên đăng ký một lớp học phần; có trạng thái và lịch sử riêng | Sinh viên An đăng ký `CS210-01` |
| Lần thi | Một lần dự thi, không mặc nhiên tạo thêm người học trong lớp | Lần thi lại của An theo quy định thi |

Phải xác định **đơn vị chiếm suất**. Trong tình huống này, một lần đăng ký được xác nhận ở trạng thái còn hiệu lực chiếm một suất của lớp. Sinh viên gửi lại cùng yêu cầu do mạng chậm không được tạo ra hai lần đăng ký đang hiệu lực hoặc chiếm hai suất.

Các trường hợp đặc biệt cần tách rõ:

- **Học lại:** nếu phải đăng ký tham gia lớp mới thì chiếm suất lớp mới như một lần đăng ký học khác. Quyền được ưu tiên không có nghĩa là học lại không chiếm suất.
- **Thi lại không học lại:** không cộng vào sĩ số lớp nếu chính sách chỉ cho dự thi. Sức chứa phòng thi là một bài toán khác.
- **Phúc khảo:** không tự giải phóng hoặc chiếm suất lớp đang học. Nếu kết quả phúc khảo làm thay đổi điều kiện học lại, việc rút đăng ký và xử lý phí phải qua quy trình điều chỉnh riêng.
- **Công nhận tín chỉ:** quyết định công nhận có thể làm sinh viên không cần học một học phần nữa, nhưng không tự xóa bản ghi đăng ký đang hiệu lực. Chỉ giải phóng suất khi việc hủy hoặc điều chỉnh đăng ký đã được xác nhận.
- **Lớp ghép hoặc lớp có nhiều mã hiển thị:** nếu nhiều mã cùng dùng một nhóm học thực tế thì cần một nguồn sức chứa chung. Không cấp độc lập 40 suất cho mỗi mã trong cùng phòng 40 chỗ.

Đếm số lượt gửi yêu cầu, số tên trên giao diện hoặc số lần thi sẽ cho ra một sĩ số sai.

## 3. Gắn giới hạn với chương trình và phiên bản chính sách

Một cấu hình chỉ có số tối thiểu và số tối đa vẫn thiếu căn cứ để ra quyết định. Tại Sao Mai, mỗi lớp phải truy ra được:

| Nhóm thông tin | Nội dung phải xác định |
|---|---|
| Phạm vi | Cơ sở đào tạo, đơn vị quản lý, trình độ, hình thức đào tạo, học phần và kỳ học |
| Chương trình áp dụng | Phiên bản chương trình của từng khóa sinh viên; quy tắc học phần tương đương hoặc thay thế nếu có |
| Chính sách | Mã phiên bản học vụ; chính sách tổ chức lớp, phân bổ suất, danh sách chờ và xử lý học phí có liên quan |
| Hiệu lực | Thời điểm bắt đầu, kết thúc, mốc chuyển giai đoạn và múi giờ nghiệp vụ |
| Thẩm quyền | Ai được đặt sĩ số tối thiểu, giảm chỉ tiêu, giải phóng dự phòng, duyệt ngoại lệ hoặc hủy lớp |
| Bằng chứng | Quyết định mở lớp, nguồn giới hạn phòng/thiết bị, lý do thay đổi và lịch sử phê duyệt |

Sinh viên thuộc khóa khác nhau có thể cùng học `CS210-01` nhưng phải được kiểm tra theo chương trình đang áp dụng cho từng người. Việc có suất dành cho sinh viên sắp tốt nghiệp **không tự bỏ qua điều kiện tiên quyết hoặc trùng lịch**. Các ngoại lệ học vụ, nếu có, phải có căn cứ và được lưu riêng với căn cứ cấp suất.

Khi một chính sách thay đổi giữa đợt đăng ký, cần quyết định rõ bản ghi đã được xác nhận được giữ theo quy tắc cũ hay phải chuyển đổi. Không áp âm thầm cấu hình mới lên lịch sử rồi tuyên bố rằng các đăng ký cũ chưa từng hợp lệ.

Luồng dưới đây tách **quyền đăng ký học** khỏi **quyền dùng nguồn suất**. Số suất tra cứu chỉ là dữ liệu tham khảo; trước khi xác nhận phải xét trạng thái thực tế tại thời điểm cấp.

```mermaid
flowchart TD
    A["Yêu cầu đăng ký lớp trong kỳ"] --> B{"Cửa sổ đang mở?"}
    B -->|Không| C["Từ chối vì đã đóng đăng ký"]
    B -->|Có| D["Kiểm tra chương trình đúng khóa, tiên quyết và lịch"]
    D --> E{"Đủ điều kiện học vụ?"}
    E -->|Không| F["Trả lý do và không chiếm suất"]
    E -->|Có| G["Xét các nguồn theo thứ tự trong chính sách"]
    G --> H{"Nguồn được dùng còn suất?"}
    H -->|Không| I["Đề nghị danh sách chờ theo quy tắc"]
    H -->|Có| J["Kiểm tra lại và cấp suất nhất quán"]
    J --> K{"Cấp thành công?"}
    K -->|Không| I
    K -->|Có| L["Ghi lần đăng ký và đúng một nguồn chiếm dụng"]
```

Nhánh danh sách chờ chỉ tiếp nhận người đáp ứng chính sách tham gia chờ; không phải mọi lần từ chối đều tự động tạo một bản ghi chờ. Luồng xét tối thiểu tại mốc chốt ở mục 4 là quyết định tổ chức lớp riêng, không thay thế luồng cấp suất này.

## 4. Sĩ số tối thiểu: ngưỡng tổ chức, không phải sức chứa

### 4.1. Ngưỡng phải đi cùng cách đếm và thời điểm xét

Giả sử chính sách `SM-TOCHUC-2027.1` của Sao Mai quy định lớp lý thuyết loại này có ngưỡng tối thiểu 28 sinh viên. Quy định đầy đủ phải trả lời:

1. Xét vào thời điểm nào: khi lập kế hoạch, sau đợt đăng ký chính hay khi hết thời hạn điều chỉnh?
2. Những trạng thái đăng ký nào được tính?
3. Có nhóm sinh viên nào được tính riêng hoặc không tính không?
4. Cần đạt liên tục hay chỉ đạt tại mốc chốt?
5. Nếu không đạt thì hủy, ghép, mở bổ sung hay xin tổ chức ngoại lệ?

Trong tình huống của bài, số dùng xét tối thiểu là `R_chot`: số lần đăng ký đã xác nhận và còn hiệu lực tại thời điểm chốt. Yêu cầu đang gửi, danh sách chờ, giữ chỗ tạm thời và đăng ký đã hủy không được tính. Trạng thái công nợ được xử lý theo chính sách học phí riêng; không mặc định cứ chưa thanh toán là loại khỏi sĩ số.

Điều kiện định lượng là:

```text
R_chot >= N_min
```

Đây là điều kiện về sĩ số. Lớp chỉ được tổ chức khi còn đáp ứng các điều kiện khác như giảng viên, phòng, lịch và quyết định mở lớp có hiệu lực.

### 4.2. Không đạt tối thiểu không đồng nghĩa hủy ngay

Trước mốc chốt, lớp 25/28 người có thể vẫn đang nhận đăng ký. Tại mốc chốt, hệ thống cần tạo kết quả đánh giá để người có thẩm quyền quyết định, thay vì hủy toàn bộ ngay khi bộ đếm thấp hơn 28.

Ví dụ, một học phần bắt buộc chỉ còn 12 sinh viên cần hoàn thành để tốt nghiệp có thể được duyệt mở dưới ngưỡng. Đây là **ngoại lệ có phê duyệt** cho một lớp cụ thể, không phải sửa ngưỡng chung thành 12 để mọi lớp đều đạt.

Quyết định sau đánh giá có thể là:

- Tiếp tục tổ chức vì đủ ngưỡng và đủ điều kiện khác.
- Tiếp tục tổ chức theo quyết định ngoại lệ, ghi rõ lý do và người duyệt.
- Ghép hoặc chuyển sang lớp khác, có kiểm tra sức chứa và lịch của lớp nhận.
- Hủy lớp, thực hiện thông báo, giải phóng đăng ký và điều chỉnh học phí theo quy định.
- Gia hạn đăng ký có thời hạn nếu chính sách cho phép, kèm mốc đánh giá mới.

Hủy lớp không thể chỉ là đổi trạng thái lớp: phải xử lý các lần đăng ký, danh sách chờ, khoản thu liên quan và việc sinh viên có còn lộ trình hoàn thành chương trình hay không.

## 5. Sức chứa: tìm giới hạn thật trước khi công bố chỉ tiêu

### 5.1. Không lấy số ghế phòng làm giới hạn duy nhất

Đối với một lớp lý thuyết đơn giản, giới hạn khả thi có thể biểu diễn như sau, sau khi đã quy đổi các giới hạn về cùng đơn vị sinh viên:

```text
C_kha_thi = min(
  gioi_han_phong,
  gioi_han_thiet_bi,
  gioi_han_huong_dan,
  gioi_han_to_chuc_duoc_phe_duyet
)

C_cap_suat <= C_kha_thi
```

`C_cap_suat` là số suất được phê duyệt cho phép phân bổ ở phiên bản cấu hình đang hiệu lực. Có thể thấp hơn sức chứa khả thi vì kế hoạch nhân lực hoặc giới hạn tổ chức, nhưng không được vượt giới hạn bắt buộc chỉ để đáp ứng nhu cầu.

Không tự diễn giải quy định an toàn hoặc sức chứa pháp lý từ công thức trên. Nguồn giới hạn phải là hồ sơ được cơ sở đào tạo xác nhận cho đúng phòng, loại hoạt động và thời gian sử dụng.

### 5.2. Lớp có lý thuyết và thực hành

Một lớp có 60 chỗ lý thuyết và ba nhóm thực hành, mỗi nhóm 18 chỗ, không mặc nhiên có sức chứa 60. Nếu mỗi sinh viên bắt buộc tham gia đúng một nhóm thực hành thì tổng năng lực thực hành chỉ là 54.

Ngay cả giới hạn tổng 54 cũng chưa đủ để kết luận mọi sinh viên đều có thể đăng ký. Nhóm thực hành phù hợp với lịch của một người có thể đã đầy, trong khi nhóm khác còn chỗ nhưng trùng lịch của người đó.

Với tổ hợp bắt buộc lý thuyết và thực hành, một lần cấp suất phải bảo đảm:

- Còn suất ở lớp hoặc nhóm lý thuyết liên quan.
- Còn suất ở nhóm thực hành được chọn.
- Toàn bộ lịch học khả thi theo quy tắc kiểm tra trùng lịch của cơ sở.
- Không cấp nửa tổ hợp, chẳng hạn giữ được lý thuyết nhưng thất bại thực hành rồi vẫn xác nhận hoàn tất đăng ký.

Các giới hạn phòng theo từng buổi, nhóm thực hành và nhóm dùng chung cần được kiểm tra tại đúng tài nguyên bị chiếm dụng, không chỉ tại dòng tổng của lớp học phần.

### 5.3. Trạng thái đầy khác trạng thái đóng

Lớp hết suất có thể tự có suất trở lại khi sinh viên hủy hợp lệ. Lớp bị đóng nhận đăng ký do hết hạn hoặc do quyết định quản lý thì vẫn không nhận, kể cả khi còn suất.

Vì vậy cần phân biệt:

- **Còn suất:** một kết quả tính theo thời điểm và đối tượng đăng ký.
- **Đầy đối với người này:** các nguồn suất người này được dùng đều không còn khả dụng.
- **Đóng đăng ký:** không tiếp nhận yêu cầu mới theo cửa sổ hoặc trạng thái lớp.
- **Dừng/hủy tổ chức:** thay đổi khả năng tổ chức lớp, kéo theo quy trình xử lý người học.

## 6. Phần chỉ tiêu dự phòng: phân bổ trong trần, không cộng thêm vào trần

### 6.1. Phân biệt suất ưu tiên và vùng đệm quản lý

Trong bài, thuật ngữ “dự phòng” được tách thành hai cơ chế:

| Cơ chế | Mục đích | Ai có thể dùng? | Khi nào chuyển thành suất thông thường? |
|---|---|---|---|
| Suất dành cho nhóm | Bảo đảm cơ hội tiếp cận cho một nhóm đã định nghĩa | Người thỏa điều kiện của nhóm, theo quy tắc phân bổ | Tại mốc giải phóng hoặc theo quyết định được phép |
| Vùng đệm quản lý | Chưa phân bổ để xử lý biến động có kiểm soát | Chưa ai được dùng trực tiếp khi chưa có quyết định | Chỉ sau phê duyệt kích hoạt và xác nhận vẫn đủ sức chứa |

Ví dụ nhóm ưu tiên có thể là sinh viên đúng khóa hoặc sinh viên có kế hoạch tốt nghiệp đã được xác nhận. Điều kiện thành viên phải có dữ liệu kiểm chứng, không chỉ một ô tự khai “cần gấp”.

Một trường có thể dùng từ “dự phòng” với nghĩa khác. Khi khảo sát, cần chốt thuật ngữ và công thức của chính trường đó, không mặc định tên gọi giống nhau thì cơ chế giống nhau.

### 6.2. Mô hình phân bổ suất không chồng đếm

Gọi:

- `C`: chỉ tiêu cấp suất được phê duyệt, không vượt sức chứa khả thi.
- `B`: vùng đệm chưa được kích hoạt.
- `Q_i`: chỉ tiêu của nguồn suất `i`, gồm nguồn chung và các nguồn ưu tiên.
- `R_i`: số đăng ký đã xác nhận còn hiệu lực đang chiếm nguồn `i`.
- `H_i`: số giữ chỗ tạm thời còn hiệu lực đang chiếm nguồn `i`.
- `A_i`: số suất có thể cấp mới của nguồn `i` tại thời điểm xét.

Với mô hình chia nguồn không chồng lấn của bài:

```text
Tong(Q_i) + B = C
R_i + H_i <= Q_i
A_i = Q_i - R_i - H_i
Tong(R_i + H_i) <= C - B <= C
```

Một lần đăng ký hoặc giữ chỗ chỉ chiếm **một** nguồn suất ở một thời điểm, dù sinh viên đủ điều kiện của nhiều nhóm. Giữ chỗ chuyển thành đăng ký xác nhận thì chuyển `H_i` sang `R_i`, không cộng thêm một suất nữa.

Số chỗ chưa có đăng ký xác nhận tính theo chỉ tiêu `C - Tong(R_i)` không phải số suất có thể cấp ngay, cũng không nhất thiết bằng số ghế vật lý còn trống. Trong đó có thể chứa giữ chỗ còn hiệu lực, vùng đệm và nguồn ưu tiên mà người đang hỏi không được sử dụng.

### 6.3. Người thuộc nhiều nhóm dùng nguồn nào?

Chính sách phải quy định thứ tự xét nguồn. Nếu cho sinh viên ưu tiên dùng nguồn chung trước, nguồn chung có thể đầy rất sớm trong khi nguồn ưu tiên còn thừa. Nếu luôn dùng nguồn ưu tiên trước, cần nói rõ đây là nguyên tắc phân bổ đã được cơ sở chọn.

Trong ví dụ Sao Mai, phiên bản `SM-SUAT-2027.1` quy định:

1. Nếu đủ điều kiện nhóm hoàn tất chương trình, xét nguồn của nhóm này trước.
2. Nếu chưa cấp được và thuộc khóa đích, xét nguồn khóa đích.
3. Sau đó mới xét nguồn chung.
4. Nếu không cấp được, đưa ra lựa chọn danh sách chờ theo quy định.

Đây là thứ tự của tình huống, không phải thứ tự ưu tiên phổ quát. Mỗi bản ghi phải lưu nguồn thực tế đã dùng. Chuyển nguồn về sau chỉ hợp lệ khi không làm vượt chỉ tiêu nguồn nhận và có lịch sử đối soát.

## 7. Sản phẩm mẫu: lớp 40 suất nhưng không phải ai cũng thấy còn 9 chỗ

### 7.1. Dữ kiện áp dụng

Sao Mai dự kiến tổ chức `CS210-01` trong `HK1-2027`. Sinh viên khóa K25 được đối chiếu chương trình `CNTT-K25-v2`; sinh viên khóa khác được kiểm tra theo phiên bản chương trình của khóa mình và bảng tương đương đã duyệt. Lớp đã có lịch, phòng và giảng viên phù hợp.

Các chính sách giả lập có hiệu lực cho đợt này:

- `SM-TOCHUC-2027.1`: tối thiểu 28 đăng ký đã xác nhận còn hiệu lực tại mốc chốt `T_chot`.
- `SM-SUAT-2027.1`: chỉ tiêu `C = 40`, vùng đệm quản lý `B = 2`; nguồn chung 24, khóa K25 có 8, nhóm hoàn tất chương trình có 6.
- `SM-DANGKY-2027.1`: giữ chỗ được phép trong 5 phút; phải kiểm tra lại điều kiện học vụ khi xác nhận. Giữ chỗ hết hạn không được tính là đăng ký.
- Tại `T_mo_rong`, phần **chưa bị chiếm dụng** của nguồn K25 được chuyển sang nguồn chung. Nguồn hoàn tất chương trình chưa được giải phóng ở mốc này.
- Mọi mốc thời gian được cấu hình thành thời điểm chính xác theo múi giờ `Asia/Ho_Chi_Minh`. Các ký hiệu `T_chot`, `T_mo_rong` ở đây biểu diễn các mốc, không phải giá trị được phép bỏ trống khi vận hành.

Tại một thời điểm trước `T_mo_rong`:

| Nguồn suất | `Q_i` | Đã xác nhận `R_i` | Giữ chỗ còn hiệu lực `H_i` | Có thể cấp mới `A_i` |
|---|---:|---:|---:|---:|
| Chung | 24 | 21 | 2 | 1 |
| Khóa K25 | 8 | 5 | 1 | 2 |
| Hoàn tất chương trình | 6 | 5 | 1 | 0 |
| **Tổng nguồn đang mở** | **38** | **31** | **4** | **3** |

Hai suất vùng đệm nằm ngoài ba nguồn đang mở. Các tổng kiểm tra:

```text
24 + 8 + 6 + 2 = 40
31 + 4 = 35 <= 38
38 - 35 = 3 suất có thể cấp mới trong các nguồn đang mở
40 - 31 = 9 chỗ chưa có đăng ký xác nhận, nhưng không phải 9 suất chung
```

Sinh viên không thuộc hai nhóm ưu tiên chỉ tiếp cận được **1 suất chung**. Sinh viên K25 chưa thuộc nhóm hoàn tất chương trình có thể tiếp cận nguồn K25 rồi đến nguồn chung, nhưng một đăng ký thành công vẫn chỉ lấy một suất.

### 7.2. Tranh suất chung cuối cùng

An và Bình đều đủ điều kiện học vụ, không thuộc nhóm ưu tiên, cùng nhìn thấy 1 suất chung. Cả hai gửi xác nhận gần như đồng thời.

Kết quả đúng phải là:

- Chỉ một người được cấp suất chung cuối cùng.
- Người còn lại nhận kết quả hết suất phù hợp với trạng thái đã cập nhật, hoặc được mời tham gia danh sách chờ.
- Hai yêu cầu không được cùng dựa vào ảnh chụp số dư cũ rồi cùng thành công.
- Nếu người thắng gửi lại cùng yêu cầu, hệ thống trả kết quả đã cấp chứ không trừ thêm suất.

Sau khi một người được xác nhận trực tiếp vào suất chung đó, `R_chung = 22`, `H_chung = 2`, tổng đăng ký xác nhận là 32 và tổng chiếm dụng là 36. Nguồn chung bằng 24/24, nguồn K25 còn 2 suất; tổng nguồn đang mở còn 2 suất chưa chiếm dụng.

Yêu cầu nghiệp vụ cốt lõi là **kiểm tra điều kiện, cấp suất và ghi nhận kết quả phải nhất quán**. Cơ chế kỹ thuật cụ thể do nhóm thiết kế lựa chọn, nhưng không được chấp nhận vượt chỉ tiêu rồi trông chờ nhân viên xóa bớt sau.

### 7.3. Giải phóng phần ưu tiên chưa dùng

Giả sử không có thay đổi nào khác cho đến `T_mo_rong`. Nguồn K25 còn 2 suất chưa bị chiếm dụng. Việc chuyển đúng là:

```text
Q_K25:   8 -> 6   (5 đăng ký + 1 giữ chỗ vẫn được bảo đảm)
Q_chung: 24 -> 26
B:       2 -> 2
C:       40 -> 40
```

Nguồn chung được bổ sung 2 suất. Không cộng hai suất vừa chuyển vào tổng 40, không thu hồi suất của sinh viên K25 đang học và không hủy giữ chỗ còn hiệu lực để đạt một con số chuyển nguồn đã ấn định sẵn.

Nếu việc giải phóng chạy lại sau lỗi mạng, nó không được tiếp tục cộng thêm 2 suất lần nữa. Phải nhận diện được lần chuyển nguồn đã thực hiện, phiên bản cấu hình trước/sau và số lượng thực chuyển.

### 7.4. Bộ điều kiện nghiệm thu và kết quả đầu-cuối

Sản phẩm phân tích của ca Sao Mai gồm bảng nguồn ở mục 7.1, các quy tắc ở mục 6 và bộ điều kiện nghiệm thu dưới đây. Kết quả đạt tiên quyết và không trùng lịch của An, Bình phải có bằng chứng theo chương trình áp dụng cho từng người, không được suy ra từ việc lớp còn suất.

| Mã | Điều kiện đã cho và hành động | Kết quả bắt buộc để nghiệm thu |
|---|---|---|
| AC-01 | Với trạng thái 7.1, người ngoài hai nhóm tra cứu suất | Chỉ thông báo 1 suất chung tại thời điểm tra cứu; không hứa giữ suất và không hiển thị 9 suất dùng được |
| AC-02 | Với cùng trạng thái, An và Bình cùng xác nhận trực tiếp suất chung cuối | Đúng một đăng ký thành công; `R_chung = 22`, `H_chung = 2`; người còn lại không bị ghi nhận đăng ký hoặc thu suất thứ hai |
| AC-03 | Người thành công gửi lại cùng yêu cầu đã xử lý | Trả lại cùng kết quả và liên kết lần đăng ký; tổng đăng ký vẫn 32, không tạo thêm bản ghi hiệu lực |
| AC-04 | Sau AC-02, không có biến động khác trước `T_mo_rong`, thực hiện giải phóng K25 | Chuyển đúng 2 suất: `Q_K25 = 6`, `Q_chung = 26`, `Q_hoan_tat = 6`, `B = 2`, `C = 40`; ghi căn cứ, phiên bản trước/sau và mã lần chuyển |
| AC-05 | Gửi lại cùng lệnh giải phóng đã thành công | Nhận diện kết quả cũ; không chuyển thêm suất và không làm thay đổi các giá trị sau AC-04 |
| AC-06 | Không có thêm xác nhận hoặc hủy đến `T_chot`; các giữ chỗ vẫn phải hết hạn đúng quy định | `R_chot = 32 >= 28`: ghi kết quả đạt ngưỡng kèm danh sách chốt, chính sách `SM-TOCHUC-2027.1`; người có thẩm quyền xác nhận các điều kiện tổ chức khác trước khi quyết định mở |

Như vậy nhánh chính đi từ cấu hình 40 suất, tra cứu đúng đối tượng, cấp một suất cuối, giải phóng phần ưu tiên chưa dùng đến đánh giá tổ chức lớp. Kết quả đầu ra không chỉ là một bộ đếm: còn có lần đăng ký của người thành công, kết quả từ chối của người còn lại, hồ sơ chuyển nguồn không lặp và hồ sơ đánh giá tại mốc chốt. Việc giữ chỗ hết hạn về sau thay đổi `H_i`, không tự làm giảm số đăng ký xác nhận dùng trong AC-06.

**Ba điểm lựa chọn thiết kế:**

1. **Phân nguồn trong cùng trần:** tổng nguồn và vùng đệm luôn bằng 40, nên việc chuyển ưu tiên sang chung không bị hiểu nhầm thành tăng năng lực phòng hoặc tăng tổng chỉ tiêu.
2. **Đếm hai mục đích riêng:** `R_i + H_i` chống cấp trùng suất, còn `R_chot` xét tối thiểu. Dùng chung một số đếm sẽ hoặc nhận quá tải, hoặc tuyên bố đủ người khi mới có giữ chỗ.
3. **Lưu quyết định cùng căn cứ:** mã yêu cầu, mã chuyển nguồn, phiên bản chính sách và danh sách tại mốc chốt giúp giải thích được kết quả sau thao tác lặp hoặc thay đổi cấu hình, không phải dựng lại lịch sử từ số hiện tại.

**Nhánh ngoại lệ:** nếu nguồn chung vừa được bổ sung nhưng người đầu danh sách chờ đã đăng ký lớp khác gây trùng lịch, không xác nhận cho người đó chỉ vì họ đứng đầu. Phải kiểm tra lại chương trình của khóa và lịch hiện tại; lưu kết quả theo quy tắc bỏ qua/tạm dừng đã duyệt rồi mới xét người tiếp theo. Nếu gửi đề nghị có bảo đảm suất trong 5 phút, phải ghi giữ chỗ ở nguồn chung và chỉ chuyển `H_chung` sang `R_chung` khi người được mời xác nhận hợp lệ; hết hạn thì giải phóng giữ chỗ, không tạo đăng ký và không tính vào tối thiểu.

## 8. Giữ chỗ, danh sách chờ và dự phòng không phải một khái niệm

| Cơ chế | Đã chiếm suất chưa? | Có được tính vào ngưỡng tối thiểu trong ví dụ? | Khi nào kết thúc? |
|---|---|---|---|
| Đăng ký xác nhận còn hiệu lực | Có | Có | Hủy, chuyển lớp hoặc kết thúc theo quy trình |
| Giữ chỗ tạm thời còn hiệu lực | Có, nhằm tránh cấp trùng | Không | Xác nhận, hết hạn hoặc chủ động bỏ |
| Danh sách chờ thông thường | Không | Không | Được xử lý, rút chờ hoặc đóng danh sách |
| Đề nghị nhận suất từ danh sách chờ có giữ suất | Có, trong thời hạn đề nghị | Không, cho đến khi xác nhận | Nhận suất, hết hạn hoặc từ chối |
| Vùng đệm quản lý | Chưa thuộc về sinh viên nào nhưng chưa mở cấp | Không | Quyết định kích hoạt hoặc điều chỉnh |

Một sinh viên đứng đầu danh sách chờ không nhất thiết được nhận mọi suất vừa trống. Cần xét:

1. Suất vừa trống thuộc nguồn nào và đã được phép giải phóng chưa?
2. Người chờ có quyền dùng nguồn đó không?
3. Người đó còn đáp ứng tiên quyết theo chương trình áp dụng không?
4. Lịch hiện tại có trùng với lớp đang chờ không?
5. Có vượt giới hạn đăng ký của kỳ hoặc đã đăng ký một lớp không được học đồng thời không?
6. Thứ tự chờ và quy tắc ưu tiên nào được áp dụng ở mốc này?

Nếu người đứng đầu không đủ điều kiện, không được âm thầm xóa họ rồi chuyển suất. Chính sách phải xác định trạng thái như bỏ qua có lý do, tạm dừng chờ, bị từ chối hoặc chờ khắc phục; lịch sử phải cho biết vì sao lượt được xử lý tiếp theo thuộc về người khác.

Khi gửi đề nghị nhận suất có thời hạn, cần quy định có giữ suất trong thời gian trả lời hay không. Nếu có, phải tính vào `H_i`. Nếu không giữ, thông báo không được hứa chắc chắn rằng suất sẽ còn đến hết hạn trả lời.

Việc nguồn chung vừa được bổ sung suất cũng phải tuân thủ quy tắc giữa người đang chờ và người đăng ký mới. Không để người mới luôn giành được suất trước chỉ vì quá trình xử lý danh sách chờ chạy chậm.

## 9. Các thay đổi sau khi đã có người đăng ký

### 9.1. Đổi phòng làm giảm sức chứa

Nếu lớp đang có 36 suất bị chiếm dụng mà phòng mới chỉ cho phép 34 sinh viên, không thể chỉ sửa `C = 34` và tiếp tục vận hành như không có vấn đề.

Luồng xử lý cần:

1. Dừng cấp mới và ghi nhận cấu hình không còn khả thi.
2. Xác minh nguồn giới hạn mới và thời gian áp dụng.
3. Đánh giá đổi phòng khác, chia nhóm, mở thêm lớp hoặc phương án chuyển người học.
4. Trình phê duyệt phương án, xác định người bị ảnh hưởng theo tiêu chí công khai.
5. Cập nhật đăng ký, lịch, thông báo và học phí nếu phát sinh theo đúng thẩm quyền.

Không tự ý loại các sinh viên đăng ký cuối chỉ vì đó là cách dễ đưa bộ đếm xuống 34. Tiêu chí lựa chọn người chuyển phải đến từ chính sách hoặc quyết định có thẩm quyền. Một quyết định học vụ ngoại lệ cũng không tự làm biến mất giới hạn an toàn của phòng.

### 9.2. Rút học và chuyển lớp

Một đăng ký bị hủy chỉ giải phóng suất khi trạng thái hủy đã có hiệu lực. Việc gửi yêu cầu rút hoặc đang chờ phê duyệt không nhất thiết đã giải phóng suất.

Với chuyển lớp, phải xác định một trong hai cách được chính sách cho phép:

- Chỉ chuyển khi có thể bảo đảm suất lớp đích và hoàn tất thay đổi nhất quán, tránh mất cả hai lớp.
- Sinh viên chấp nhận rút lớp nguồn trước rồi mới đăng ký lớp đích; phải được thông báo rõ rủi ro không còn suất đích.

Không được ngầm chọn cách thứ hai khi giao diện đang hứa “chuyển lớp”. Sau khi chuyển thành công, lớp nguồn giảm một suất và lớp đích tăng một suất; không đếm sinh viên ở cả hai nơi do một bước xử lý bị dở dang.

### 9.3. Kích hoạt vùng đệm

Kích hoạt 1 trong 2 suất vùng đệm không phải tăng sức chứa 40 thành 41. Đó là giảm `B` và tăng chỉ tiêu của một nguồn tương ứng, trong khi tổng `C` vẫn là 40 và điều kiện khả thi vẫn phải được kiểm tra.

Cần có lý do, người duyệt, nguồn nhận, thời điểm hiệu lực và tác động tới hàng chờ. Nhân viên không được dùng quyền ngoại lệ để bỏ qua người đang chờ nếu chính sách không cho phép.

## 10. Quy tắc bất biến và thông tin cần lưu

### 10.1. Những điều luôn phải đúng

- Mỗi sinh viên không có hai đăng ký đang hiệu lực cho cùng lớp do thao tác lặp.
- Mỗi suất đã cấp truy ra được một đăng ký hoặc giữ chỗ và đúng một nguồn đang chiếm dụng.
- Giữ chỗ hết hạn không được tiếp tục làm giảm số dư khả dụng; việc chuyển hết hạn và cấp mới phải nhất quán.
- Chuyển giữ chỗ sang xác nhận không tăng tổng số suất đang chiếm dụng.
- Tổng chỉ tiêu nguồn và vùng đệm khớp với chỉ tiêu được duyệt.
- Không nguồn nào bị chiếm vượt chỉ tiêu; không tổ hợp học bắt buộc nào được cấp dở dang.
- Chuyển nguồn không tạo thêm suất tổng và không chuyển lặp một quyết định.
- Số dùng xét tối thiểu truy được về danh sách đăng ký đủ điều kiện tại mốc chốt, không phải bộ đếm hiện tại sau nhiều ngày thay đổi.
- Chỉ dùng chính sách và chương trình đúng phạm vi, đúng phiên bản; mọi ngoại lệ đều có căn cứ riêng.

### 10.2. Hồ sơ tối thiểu để giải thích một quyết định

| Hồ sơ | Dữ liệu nghiệp vụ đáng chú ý |
|---|---|
| Cấu hình sức chứa | Lớp, phiên bản, giới hạn khả thi, chỉ tiêu được duyệt, căn cứ phòng/thiết bị, người duyệt |
| Cấu hình nguồn suất | Chỉ tiêu từng nguồn, điều kiện sử dụng, thứ tự xét nguồn, quy tắc giải phóng, vùng đệm |
| Lần đăng ký | Sinh viên, lớp, kỳ, trạng thái, nguồn suất, mốc xác nhận/hủy, chương trình và chính sách dùng kiểm tra |
| Giữ chỗ hoặc đề nghị nhận suất | Chủ thể, nguồn, thời điểm bắt đầu/hết hạn, trạng thái, liên kết đăng ký khi chuyển đổi |
| Danh sách chờ | Thời điểm tham gia, thứ tự hoặc tiêu chí ưu tiên, lần xử lý, kết quả kiểm tra lại, lý do bỏ qua |
| Lần đánh giá sĩ số | Mốc chốt, phiên bản chính sách, ngưỡng, danh sách được tính, kết quả và quyết định tổ chức |
| Lần điều chỉnh | Trước/sau, lý do, phạm vi bị ảnh hưởng, người duyệt, thời điểm hiệu lực, mã quyết định chống áp dụng lặp |

Không cần đưa tên từng sinh viên lên màn hình công khai để chứng minh số lượng. Danh sách chi tiết và lý do ưu tiên phải được phân quyền; người học chỉ cần thấy tình trạng của mình cùng thông tin suất phù hợp.

## 11. Hiển thị và vận hành để không hứa sai với người học

Thông báo “Còn 9 chỗ” trong ví dụ là gây hiểu nhầm. Giao diện cho sinh viên nên phân biệt:

- “Bạn có thể đăng ký: còn 1 suất chung” ở thời điểm tra cứu trước khi suất cuối được cấp.
- “Còn suất dành cho nhóm ưu tiên; bạn hiện chưa thuộc nhóm được dùng” nếu đúng và được phép công khai.
- “Đã đầy đối với điều kiện đăng ký của bạn; có thể tham gia danh sách chờ”.
- “Lớp đã đóng nhận đăng ký” khi cửa sổ đăng ký kết thúc, bất kể còn bao nhiêu suất.
- “Lớp chưa được quyết định tổ chức” khi còn chờ đánh giá tối thiểu.

Số hiển thị là thông tin tại thời điểm tra cứu, không phải lời giữ suất. Chỉ xác nhận thành công sau khi việc cấp suất đã hoàn tất.

Báo cáo cho đơn vị đào tạo nên tách đăng ký xác nhận, giữ chỗ còn hiệu lực, chờ, số dư từng nguồn và vùng đệm. Các tín hiệu cần xem xét gồm:

- Lớp chưa đạt tối thiểu gần mốc chốt, nhưng có nhiều người chờ đang vướng lịch hoặc tiên quyết.
- Nguồn chung đầy, nhóm ưu tiên còn dư sát mốc giải phóng.
- Nhiều giữ chỗ hết hạn khiến người học khác nhìn thấy lớp đầy kéo dài.
- Bộ đếm không khớp danh sách đăng ký hoặc cấu hình có tổng nguồn sai.
- Nhu cầu lớn hơn sức chứa nhưng mở thêm lớp sẽ cần giảng viên, phòng và quyết định tổ chức riêng.

Nhiều người chờ không phải bằng chứng tự động cho phép tăng chỉ tiêu. Đó là đầu vào để đánh giá phương án bổ sung năng lực.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Thông báo `C - tổng R` là số suất cho mọi sinh viên | Bỏ qua giữ chỗ, vùng đệm và điều kiện nguồn; người học thấy còn chỗ nhưng không đăng ký được | Tính `A_i = Q_i - R_i - H_i` trên các nguồn người đó được dùng. Sai: còn 9 suất cho tất cả → Đúng: trạng thái 7.1 chỉ còn 1 suất chung cho người ngoài nhóm |
| Cộng giữ chỗ hoặc người chờ vào ngưỡng tổ chức | Nhầm khả năng chiếm suất với đăng ký xác nhận; lớp được kết luận đủ ngưỡng khi chưa đủ người học | Chốt danh sách trạng thái được chính sách cho tính tại `T_chot`. Theo ca Sao Mai, 27 xác nhận và 2 giữ chỗ vẫn chỉ tính 27 |
| Kích hoạt 2 suất dự phòng bằng cách cộng thêm vào `C` | Xem dự phòng là năng lực mới thay vì phân bổ trong trần; có thể vượt phòng hoặc thiết bị | Giảm `B` và tăng `Q_i` cùng lượng; giữ `tổng Q_i + B = C`, kiểm tra lại giới hạn khả thi trước hiệu lực |
| Một người thuộc hai nhóm làm tăng cả hai bộ đếm nguồn | Đánh đồng đủ điều kiện sử dụng với thực tế chiếm dụng; báo cáo nguồn và số dư không đối soát được | Chọn đúng một nguồn theo thứ tự chính sách và lưu trên lần đăng ký; không trừ nguồn K25 nếu suất đã lấy từ nguồn hoàn tất chương trình |
| Hai người cùng thành công ở suất cuối vì cùng thấy số dư bằng 1 | Kiểm tra và cấp suất tách rời; gây vượt chỉ tiêu, phải xử lý khiếu nại sau đó | Nghiệm thu cấp suất nhất quán và chống yêu cầu lặp: một thành công, một hết suất; gửi lại yêu cầu thành công không tăng bộ đếm |
| Cho người ưu tiên hoặc học lại nhận suất trước rồi mới xét tiên quyết, lịch | Nhầm ưu tiên phân bổ với miễn điều kiện học vụ; phát sinh đăng ký không hợp lệ theo chương trình của khóa | Kiểm tra chương trình, tiên quyết, công nhận tín chỉ và lịch khi xác nhận; ngoại lệ học vụ cần căn cứ riêng, không dùng cờ ưu tiên làm quyền bỏ qua |
| Đổi sang phòng nhỏ rồi tự hạ chỉ tiêu hoặc loại người đăng ký cuối | Ép số liệu khớp cấu hình mới mà không xử lý người đã có suất; ảnh hưởng quyền học và có thể vẫn quá tải | Dừng cấp mới, ghi nhận cấu hình bất khả thi, trình phương án phòng/chia nhóm/chuyển lớp; chỉ cập nhật sau quyết định có thẩm quyền và xử lý các đăng ký bị ảnh hưởng |

## Bài thực hành

Mỗi bài là một ca giả lập độc lập tại Sao Mai, không nối bộ đếm giữa các bài. Các phiên bản chính sách có hậu tố `BT` chỉ dùng cho ca tương ứng; không sửa quy tắc của sản phẩm mẫu.

1. **Tính suất theo đối tượng.** Lớp `SM201-02`, kỳ `HK1-2027`, có `C = 30`, `B = 2`, nguồn chung `Q = 20, R = 17, H = 1`, nguồn K25 `Q = 8, R = 6, H = 1`. Chính sách `SM-SUAT-BT1-2027.1` chỉ cho K25 dùng nguồn K25; các giữ chỗ đều còn hiệu lực. Yêu cầu: lập bảng `A_i`, tổng chiếm dụng và số suất người ngoài K25 dùng được; giải thích vì sao không dùng `C - tổng R` để trả lời người đó.
2. **Biên hết hạn và tranh suất cuối.** Lớp `SM202-01` chỉ có nguồn chung `Q = 25, R = 24, H = 1`. Chính sách `SM-DANGKY-BT2-2027.1` quy định giữ chỗ hết hiệu lực khi thời điểm xử lý `t >= expiresAt`, không có quyền gia hạn ngầm. Giữ chỗ của Lan hết hạn lúc `10:05:00+07:00`; yêu cầu xác nhận của Lan và hai yêu cầu mới của Minh, Nam được xử lý tại mốc này, không có biến động khác. Cả ba đủ điều kiện theo chương trình từng khóa và không trùng lịch. Yêu cầu: viết kết quả cho Lan, các kết quả cho hai người còn lại, bộ đếm cuối và điều kiện chống cấp trùng; không cần chọn trước ai thắng trong hai người mới.
3. **Đánh giá tối thiểu và công nhận tín chỉ.** Chính sách `SM-TOCHUC-BT3-2027.1` đặt `N_min = 20`; chỉ đếm đăng ký xác nhận còn hiệu lực tại mốc chốt, cho phép trình ngoại lệ nhưng không cho hệ thống tự hủy. Lớp `SM203-02` có 19 xác nhận, 3 giữ chỗ và 8 người chờ ở mốc chốt. Một trong 19 người đã được công nhận tín chỉ tương đương theo chương trình đang áp dụng, nhưng yêu cầu hủy đăng ký học vẫn chờ duyệt. Yêu cầu: lập kết quả đánh giá ở mốc chốt và sau khi yêu cầu hủy có hiệu lực; xác định cách lưu kết quả cũ và hai phương án cần trình thay vì hủy ngầm.
4. **Tổng hợp chuyển nguồn, chờ và giảm năng lực.** Lớp `SM204-01` có `C = 36`, `B = 2`, nguồn chung `Q = 24, R = 22, H = 1`, K25 `Q = 10, R = 7, H = 1`. Chính sách `SM-SUAT-BT4-2027.1` giải phóng toàn bộ phần K25 chưa bị chiếm dụng sang chung; sau đó xử lý hàng chờ trước người mới. Người chờ W1 thuộc K25 nhưng vừa bị trùng lịch; W2 thuộc khóa khác, đủ điều kiện theo chương trình của mình và không trùng lịch. Chính sách cho phép bỏ qua W1 có ghi lý do, giữ vị trí chờ của W1 và gửi W2 đề nghị có giữ suất chung 5 phút. Các bước diễn ra trước khi bất kỳ giữ chỗ nào hết hạn. Ngay sau khi giữ suất cho W2, có đề nghị đổi sang phòng chỉ chứa 30 người. Yêu cầu: lập bảng nguồn sau giải phóng và sau đề nghị W2, nêu kết quả W1, rồi viết ba hành động quản lý khi nhận đề nghị đổi phòng; không tự xóa người để ép số liệu.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Nguồn chung còn `20 - 17 - 1 = 2`; K25 còn `8 - 6 - 1 = 1`. Tổng `R = 23`, `H = 2`, chiếm dụng 25 trên 28 suất đang mở; tổng khả dụng là 3, ngoài ra còn vùng đệm 2. Người ngoài K25 chỉ dùng được 2 suất chung. Hiệu `30 - 23 = 7` gồm 2 giữ chỗ, 2 vùng đệm và 3 suất chưa chiếm dụng; trong 3 suất đó có 1 suất K25 không dành cho người này.
2. Lan không được xác nhận từ giữ chỗ đã hết hạn; trả lý do hết hạn, không âm thầm gia hạn hoặc biến thành yêu cầu mới. Chuyển giữ chỗ hết hạn về không chiếm dụng và cấp mới phải nhất quán: `H` từ 1 về 0, đúng một trong Minh/Nam nhận suất, người kia nhận hết suất hoặc lựa chọn chờ theo chính sách. Cuối ca `Q = 25, R = 25, H = 0`. Nếu cả hai yêu cầu đều quan sát một suất trước khi cấp, kiểm tra trạng thái tại thao tác cấp vẫn phải bảo đảm chỉ một thành công; gửi lại cùng yêu cầu thành công trả kết quả cũ. Đây là lý do không thể dựa riêng vào số dư trên màn hình.
3. Tại mốc chốt vẫn tính 19, không phải 22 hoặc 30: công nhận tín chỉ chưa tự hủy lần đăng ký đang hiệu lực. Kết quả là chưa đạt 20. Khi hủy có hiệu lực, số hiện tại còn 18; nếu hủy sau mốc chốt thì không sửa đè danh sách 19 tại mốc cũ mà lưu biến động và đánh giá bổ sung theo chính sách. Có thể trình mở dưới ngưỡng với lý do lộ trình tốt nghiệp hoặc chuyển/ghép sang lớp khác đã kiểm tra lịch và sức chứa. Hủy chỉ là một phương án cần quyết định cùng thông báo, xử lý đăng ký và học phí, không phải kết luận tự động từ thiếu người.
4. Bảng đối soát bắt buộc:

   | Thời điểm | Nguồn chung `Q/R/H/A` | Nguồn K25 `Q/R/H/A` | `B` | Tổng chiếm dụng |
   |---|---|---|---:|---:|
   | Sau giải phóng | `26/22/1/3` | `8/7/1/0` | 2 | 31 |
   | Sau giữ suất cho W2 | `26/22/2/2` | `8/7/1/0` | 2 | 32 |

   Chuyển 2 suất vì K25 còn `10 - 7 - 1 = 2`; tổng chỉ tiêu vẫn `26 + 8 + 2 = 36`. W1 bị bỏ qua ở lượt xử lý có ghi lý do trùng lịch và vẫn giữ vị trí theo đúng chính sách của bài; W2 mới có giữ chỗ, chưa tăng `R`. Ba hành động khi nhận đề nghị phòng 30 chỗ: (a) dừng cấp mới và đánh dấu phương án phòng mới chưa khả thi vì đang chiếm 32 suất; (b) xác minh giới hạn cùng thời điểm áp dụng, đánh giá giữ phòng cũ/đổi phòng khác/chia nhóm hoặc chuyển lớp; (c) trình quyết định và kế hoạch xử lý người bị ảnh hưởng trước khi áp dụng cấu hình mới, không coi việc nhập `C = 30` là đã giải quyết quá tải.

</details>

## Câu hỏi tự kiểm tra

Mỗi tình huống dưới đây độc lập, trừ nơi ghi rõ dùng dữ liệu sản phẩm mẫu.

1. Dùng bảng ở mục 7.1: một sinh viên không thuộc nhóm ưu tiên hỏi vì sao lớp có 31 đăng ký mà chỉ còn 1 suất cho mình. Giải thích bằng đủ ba phần chưa thể cấp cho người này.
2. Một lớp áp dụng ngưỡng 28 tại mốc chốt có 27 đăng ký xác nhận, 2 giữ chỗ còn hiệu lực và 9 người chờ. Lớp đã đạt ngưỡng chưa? Có thể kết luận hủy ngay không?
3. Dùng trạng thái sau cuộc tranh suất ở mục 7.2: tại `T_mo_rong`, hệ thống chuyển 2 suất chưa dùng của K25 sang nguồn chung. Chỉ tiêu từng nguồn, vùng đệm và chỉ tiêu tổng thay đổi thế nào?
4. Một sinh viên vừa thuộc K25 vừa thuộc nhóm hoàn tất chương trình được cấp suất từ nhóm hoàn tất chương trình. Có được tăng bộ đếm chiếm dụng của cả hai nhóm không?
5. Một người đang chờ được mời nhận suất trong 5 phút nhưng hệ thống không ghi giữ chỗ. Người mới đến nhận được chính suất đó. Điều gì trong lời hứa với người chờ và mô hình chiếm dụng phải được chốt lại?
6. Sinh viên học lại được ưu tiên xét suất, nhưng lịch lớp mới trùng với một lớp đang đăng ký. Có thể nhận suất rồi kiểm tra lịch sau không?
7. Một sinh viên chỉ được dự thi lại theo quyết định học vụ, không học lại. Có tăng sĩ số lớp học phần thêm một không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Chín chỗ chưa có đăng ký xác nhận gồm 4 giữ chỗ còn hiệu lực, 2 suất vùng đệm và 3 suất chưa chiếm dụng trong các nguồn đang mở. Trong 3 suất đó, 2 suất thuộc K25; người ngoài nhóm chỉ dùng được 1 suất chung. Không thể lấy `40 - 31` làm số suất cho mọi người.
2. Chưa đạt: số xét ngưỡng là 27, không phải 29 hoặc 38. Cần đánh giá theo chính sách và quyết định có thẩm quyền; không suy từ “chưa đạt” thành hủy ngay khi chưa xử lý ngoại lệ hoặc phương án thay thế.
3. K25 giảm 8 xuống 6; nguồn chung tăng 24 lên 26; nhóm hoàn tất chương trình giữ 6; vùng đệm giữ 2; tổng vẫn 40. Không chuyển các suất K25 đang bị chiếm dụng và không giải phóng vùng đệm.
4. Không. Một đăng ký chiếm đúng một nguồn; quyền đủ điều kiện ở nhiều nhóm không đồng nghĩa chiếm nhiều suất.
5. Phải xác định đề nghị có bảo đảm suất hay chỉ mời đăng ký theo số dư hiện tại. Nếu hứa giữ 5 phút thì phải có giữ chỗ tương ứng, được tính vào chiếm dụng và giải phóng đúng hạn.
6. Không xác nhận đăng ký hợp lệ khi chưa vượt qua kiểm tra lịch theo chính sách áp dụng. Nếu có ngoại lệ trùng lịch, cần quyết định riêng có thẩm quyền; quyền ưu tiên suất không thay thế ngoại lệ đó.
7. Không trong mô hình của bài. Lần thi được quản lý riêng và cần sức chứa thi phù hợp; chỉ khi có đăng ký học lại còn hiệu lực mới chiếm suất lớp học phần mới.

</details>

## Checklist nghiệm thu

- [ ] Tách được `N_min`, sức chứa khả thi, `C`, từng `Q_i` và vùng đệm `B`; mỗi giá trị có căn cứ cùng phiên bản hiệu lực.
- [ ] Lưu danh sách đăng ký được tính tại `T_chot`; không cộng giữ chỗ, người chờ hoặc lần thi vào sĩ số tối thiểu trái chính sách.
- [ ] Đối soát được `tổng Q_i + B = C` và `R_i + H_i <= Q_i` ở từng nguồn, kể cả lớp ghép hoặc tổ hợp lý thuyết–thực hành.
- [ ] Kiểm tra theo chương trình của từng khóa, tiên quyết và lịch hiện tại trước xác nhận, kể cả học lại hoặc được ưu tiên suất.
- [ ] Nghiệm thu hai yêu cầu đồng thời ở suất cuối và thao tác gửi lại; không có hai đăng ký thành công hoặc hai lần trừ suất cho cùng yêu cầu.
- [ ] Giữ chỗ có mốc hết hạn rõ; chuyển giữ chỗ sang xác nhận không tăng tổng chiếm dụng và hết hạn không còn khóa số dư.
- [ ] Giải phóng nguồn chỉ chuyển phần chưa bị chiếm dụng; chạy lại cùng quyết định không đổi thêm chỉ tiêu và kích hoạt vùng đệm không tăng `C`.
- [ ] Hàng chờ kiểm tra lại điều kiện, ghi lý do bỏ qua và xác định rõ đề nghị nhận suất có giữ chỗ hay không; người mới không vượt hàng trái chính sách.
- [ ] Có quy trình được duyệt cho lớp dưới ngưỡng, giảm sức chứa, công nhận tín chỉ dẫn tới hủy đăng ký và chuyển lớp; không tự loại người để ép bộ đếm.
- [ ] Giao diện phân biệt còn suất/đầy với người này/đóng đăng ký; hồ sơ quyết định truy được người duyệt, dữ liệu trước/sau và chỉ công khai thông tin đúng quyền.

## 12. Kết luận

Sĩ số tối thiểu trả lời **lớp có đủ điều kiện về lượng người học để được xét tổ chức hay không**. Sức chứa trả lời **lớp có thể tiếp nhận tối đa bao nhiêu người trong điều kiện tổ chức thực tế**. Phần chỉ tiêu dự phòng trả lời **ai được dùng phần năng lực nào, vào thời điểm nào và theo thẩm quyền nào**.

Phân tích đúng phải giải thích được từng suất: đang thuộc nguồn nào, ai đang chiếm, có còn hiệu lực không và vì sao người tiếp theo được hoặc không được nhận. Mọi kết luận đều cần gắn với lớp học phần, kỳ học, chương trình áp dụng cho sinh viên và phiên bản chính sách của cơ sở đào tạo.

## Tài liệu tham khảo

Các nguồn sau là ví dụ chính thức của từng cơ sở để tra cứu và đối chiếu cách mô tả nghiệp vụ, không phải quy định áp dụng tại Việt Nam hoặc căn cứ cho các con số giả lập Sao Mai. Khi triển khai, phải lấy chính sách đang hiệu lực của cơ sở đào tạo đích.

1. [Southwest Tennessee Community College — Policy No. 2:00:00:00/18, Course Cancellation and Minimum Enrollment](https://southwest.tn.edu/policy/section2/2-00-00-00-18.pdf), bản sửa ngày 09/02/2023. Tra cứu cách xác lập ngưỡng theo kỳ, thẩm quyền chấp thuận mở dưới ngưỡng và việc hỗ trợ sinh viên khi hủy lớp.
2. [UC Berkeley, Student Integrated Systems — Reserved Seats](https://sis.berkeley.edu/help/enrollment-faq/reserved-seats). Tra cứu khái niệm suất dành cho các nhóm sinh viên cụ thể để phân biệt chỗ còn trống với quyền được dùng suất.
3. [UC Davis, Office of the University Registrar — Waitlists](https://registrar.ucdavis.edu/registration/register-for-classes/wait-lists), trang ghi cập nhật ngày 09/09/2025. Tra cứu xử lý người chờ khi có suất, lỗi đăng ký và trùng lịch; đối chiếu vì sao người đứng đầu không mặc nhiên được xác nhận trong mọi tình huống.
