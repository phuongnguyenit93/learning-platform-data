# Lưu chuỗi phiên bản kết quả và bằng chứng thông báo đính chính

> **Trọng tâm bài học:** Đối chiếu chuỗi phiên bản và bằng chứng thông báo theo đúng đối tượng, cạnh kế thừa, tập phạm vi và thẩm quyền đã được cấp. **Nguyên tắc cốt lõi:** Giữ nguyên liên kết lịch sử và chỉ kết luận mức đủ của metadata theo quy tắc tương ứng, không dùng bằng chứng của cạnh cũ để lấp khoảng trống của cạnh mới.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt năm lớp đối chứng và chỉ ra lớp nào trả lời câu hỏi về phiên bản, sự kiện hoặc bằng chứng thông báo.
- Dựng chuỗi từ các nhãn quan hệ được cấp, phát hiện thiếu cạnh, vòng lặp hoặc nhánh chưa được xác định thẩm quyền.
- Đối chiếu một hồ sơ thông báo với đúng cặp phiên bản, nhãn tập phạm vi, loại chứng cứ và quy tắc đóng.
- Phân biệt mốc sự kiện, mốc ghi nhận và chỉ định hiện hành mà không suy diễn thứ tự từ tên nhãn.
- Viết điều kiện chấp nhận cho kết luận đủ, chưa đủ hoặc cần đối chiếu chỉ trên metadata được phép.
- Kiểm chứng giới hạn quyền đối chiếu và loại bỏ kết luận về nội dung, liên hệ thật hoặc nghĩa vụ tài chính không có trong gói.

## Phạm vi của bài

Trong chương **Nhật ký và đối chứng**, bài này tập trung vào hai câu hỏi nghiệp vụ: một nhãn phiên bản kế thừa nhãn nào và bằng chứng thông báo đang gắn với chính xác cặp phiên bản nào. Khả năng trả lời hai câu hỏi ấy giúp tránh việc mất lịch sử hoặc nhầm bằng chứng cũ thành bằng chứng cho một đính chính mới.

Bài thuộc phạm vi phân tích vận hành cơ sở y tế, không lặp lại phương pháp BA cơ bản. Hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả là các đối tượng nghiệp vụ khác nhau. Quan hệ giữa chúng không cho phép dùng mã của đối tượng này thay cho định danh phiên bản của đối tượng khác. Bài chỉ giữ **nhãn tham chiếu niêm phong của đối tượng kết quả**, không đưa các hồ sơ hay dữ liệu người bệnh vào tình huống.

> **Giới hạn thực hành:** Mọi nhãn trong bài đều do lớp học giả lập cấp sẵn, không trỏ đến dữ liệu thật và không có khả năng mở nội dung. Chỉ đối chiếu siêu dữ liệu được phép về chuỗi phiên bản, thẩm quyền và bằng chứng thông báo. Không mở niêm phong; không tạo, sửa hay đánh giá nội dung kết quả; không phát hành, gửi, liên hệ hoặc chia sẻ bất cứ thứ gì. Không thực hiện nghiệp vụ chuyên môn, hành động tài chính hay thao tác trên hệ thống đang vận hành.

Sau khi học, người học cần giải thích được vì sao một dòng “đã thông báo” chưa đủ làm đối chứng, mô tả được chuỗi phiên bản không ghi đè lịch sử và nhận ra trường hợp bằng chứng chưa xác định được phạm vi. Đây là bài thiết kế yêu cầu lưu vết, không phải hướng dẫn quyết định có cần đính chính một kết quả hay không.

## 1. Tách các lớp bằng chứng

Một đính chính có thể có lịch sử phiên bản đầy đủ nhưng chứng cứ thông báo vẫn chưa đủ. Ngược lại, một nhãn xác nhận được ghi nhận không giúp xác định phiên bản được nhắc tới nếu liên kết phiên bản bị thiếu.

| Lớp đối chứng | Câu hỏi phải trả lời | Nội dung được giữ trong bài | Không được suy ra |
|---|---|---|---|
| Định danh đối tượng | Các nhãn phiên bản đang thuộc cùng đối tượng nào? | Nhãn đối tượng niêm phong | Danh tính, nội dung hoặc đặc điểm của người bệnh |
| Chuỗi phiên bản | Nhãn mới kế thừa nhãn nào, theo quan hệ nào? | Nhãn trước, nhãn sau, nhãn quan hệ | Phiên bản đúng về chuyên môn hoặc lý do chuyên môn |
| Thẩm quyền | Quan hệ hoặc trạng thái nào có đối chứng phê duyệt? | Nhãn vai trò, nhãn thẩm quyền và phạm vi | Quyền đọc nội dung hoặc quyền gửi thông báo |
| Nhật ký sự kiện | Siêu dữ liệu nào đã được ghi nhận, vào thứ tự nào? | Nhãn sự kiện, loại sự kiện, mốc logic, nguồn chứng cứ | Mọi sự kiện ngoài gói lớp học đều đã xảy ra |
| Đối chứng thông báo | Bằng chứng nào nói tới cặp phiên bản và phạm vi nào? | Nhãn thông báo, nhãn lần ghi nhận, nhãn chứng cứ | Đã có liên hệ thật hoặc người nào đã hiểu nội dung |

Trong FHIR R4, **Provenance** dùng để mô tả nguồn gốc và hoạt động liên quan đến việc hình thành hoặc sửa một phiên bản, còn **AuditEvent** ghi nhận sự kiện phục vụ kiểm tra. Đây là hai góc nhìn bổ sung, không phải hai tên gọi có thể dùng thay cho nhau. Bài vận dụng sự phân biệt này ở mức nghiệp vụ, không xây dựng thông điệp hay giao diện FHIR. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html), [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

**Quy tắc thiết kế của lớp học:** Dòng phiên bản, quan hệ kế thừa và dòng bằng chứng thông báo được lưu riêng nhưng liên kết bằng nhãn chính xác. Một cờ tổng hợp trên đối tượng không được thay thế các dòng đối chứng.

## 2. Từ vựng và đơn vị quản lý

### 2.1. Đối tượng và phiên bản

- **Nhãn đối tượng** nhận diện một đối tượng niêm phong trong suốt tình huống. Nó không chứa nội dung bên trong.
- **Nhãn phiên bản** nhận diện một phiên bản cụ thể thuộc đối tượng ấy. Không tái dùng cùng nhãn cho một phiên bản khác.
- **Quan hệ kế thừa** nối phiên bản trước với phiên bản sau bằng đối chứng đã được cấp trong gói học tập.
- **Tham chiếu hiện hành** là nhãn phiên bản mà gói phê duyệt chỉ định là hiện hành tại một mốc. Người học chỉ đối chiếu chỉ định đó, không tự lựa chọn dựa trên nội dung.
- **Bằng chứng thông báo đính chính** là siêu dữ liệu cho biết một chứng cứ được gắn với nhãn thông báo, cặp phiên bản và phạm vi đã xác định. Nó không phải bản sao nội dung thông báo.

Tên nhãn không biểu thị thứ tự. Chẳng hạn, không kết luận `VER-R` mới hơn `VER-M` chỉ vì chữ cái khác nhau. Tài liệu FHIR R4 cũng mô tả định danh phiên bản là định danh không mang nghĩa để suy diễn; bài áp dụng nguyên tắc không sắp xếp lịch sử bằng cách đoán từ mã. [HL7 FHIR R4: version-specific read](https://hl7.org/fhir/R4/http.html#vread).

### 2.2. Mọi trạng thái đều cần phạm vi

“Hiện hành” chỉ có nghĩa khi biết đối tượng và mốc áp dụng. “Có bằng chứng thông báo” chỉ có nghĩa khi biết cặp phiên bản, phạm vi và loại chứng cứ. “Có quyền” chỉ có nghĩa khi biết hành động được phép và phạm vi của quyền.

Ba phát biểu dưới đây có độ chắc chắn khác nhau:

1. “Có nhãn chứng cứ `EV-U` trong gói lớp học.”
2. “`EV-U` được gắn với lần ghi nhận `ATT-B`, thuộc `NTF-B`, nhắc tới `VER-T` thay cho `VER-R` trong `SCOPE-K`.”
3. “Có đối chứng xác nhận phù hợp với quy tắc đóng của `NTF-B`.”

Phát biểu thứ nhất không tự chứng minh phát biểu thứ hai hoặc thứ ba. Không phát biểu nào trong bài được dùng để tuyên bố đã có thông báo thật.

## 3. Hợp đồng siêu dữ liệu tối thiểu

Các tên trường sau là mô hình nghiệp vụ riêng của bài, không phải bộ trường bắt buộc của một tiêu chuẩn. Mọi giá trị minh họa đều là nhãn lớp học hoặc trạng thái đối chứng; không có nội dung tài liệu, địa chỉ liên hệ hay dữ liệu chuyên môn.

### 3.1. Sổ phiên bản

| Trường nghiệp vụ | Ý nghĩa | Điều kiện chất lượng |
|---|---|---|
| `object_ref` | Nhãn đối tượng niêm phong | Không đổi khi chỉ có phiên bản kế thừa |
| `version_ref` | Nhãn phiên bản cụ thể | Duy nhất trong phạm vi định danh đã công bố |
| `predecessor_ref` | Nhãn phiên bản trước | Để trống chỉ khi gói xác định đây là gốc |
| `relation_ref` | Nhãn quan hệ kế thừa được cấp | Không suy ra từ tên mã hoặc thứ tự nhập |
| `authority_ref` | Nhãn đối chứng thẩm quyền | Phù hợp với quan hệ và phạm vi cần đối chiếu |
| `effective_marker` | Mốc logic hiệu lực do gói cấp | Tách với mốc ghi nhận |
| `recorded_marker` | Mốc logic ghi nhận metadata | Không dùng để tự quyết định phiên bản hiện hành |
| `current_designation_ref` | Nhãn chỉ định hiện hành, nếu có | Phải trỏ đúng phiên bản và mốc áp dụng |

`predecessor_ref` trống không đồng nghĩa tự động là phiên bản gốc. Nếu không có xác nhận gốc và cũng thiếu quan hệ kế thừa, đó là thiếu bằng chứng cần đối chiếu.

### 3.2. Sổ quan hệ và sự kiện

Một quan hệ cần xác định nhãn đối tượng, nhãn trước, nhãn sau, loại quan hệ, thẩm quyền và nguồn đối chứng. Nhật ký giữ các sự kiện ghi nhận liên quan bằng nhãn riêng, để người kiểm tra phân biệt “quan hệ tồn tại trong gói” với “quan hệ đã được nhập vào sổ ở mốc nào”.

Các mốc `τa`, `τb`, `τc` trong bài là thứ tự logic giả lập. Khi gói quy định `τa < τb`, chỉ được dùng quan hệ đó trong tình huống; không coi chúng là giờ thật hoặc tự đặt khoảng thời gian giữa hai mốc.

Nếu metadata được ghi nhận muộn, giữ cả mốc sự kiện theo chứng cứ và mốc ghi nhận. Không đổi mốc cũ để câu chuyện trông liên tục. Nếu bản thân metadata bị đính chính, thêm dòng đối chứng kế thừa metadata cùng nhãn thẩm quyền, thay vì âm thầm sửa bằng chứng cũ.

### 3.3. Sổ đối chứng thông báo

| Trường nghiệp vụ | Câu hỏi được trả lời |
|---|---|
| `notice_ref` | Nhãn hồ sơ đối chứng thông báo nào? |
| `object_ref` | Cặp phiên bản thuộc đối tượng nào? |
| `from_version_ref`, `to_version_ref` | Đính chính đang nói tới chuyển tiếp nào? |
| `audience_snapshot_ref` | Gói đã xác định nhãn tập phạm vi nào tại mốc ấy? |
| `scope_ref`, `authority_ref` | Phạm vi và thẩm quyền metadata nào cho phép đối chiếu? |
| `attempt_ref` | Chứng cứ thuộc lần ghi nhận nào? |
| `evidence_ref`, `evidence_kind` | Nhãn chứng cứ là loại đối chứng gì? |
| `occurred_marker`, `recorded_marker` | Chứng cứ ghi nhận mốc sự kiện và mốc nhập nào? |
| `closure_rule_ref` | Nhãn quy tắc nào quyết định đủ hay chưa đủ đối chứng? |

`audience_snapshot_ref` chỉ là nhãn tập đã niêm phong, không chứa danh sách tên, địa chỉ, tài khoản hoặc đường dẫn. Nhãn ấy cũng không phải đích gửi. Người học không tìm cách truy ra thành viên của tập.

Không sao chép bản thông báo, tệp đính kèm, diễn giải nội dung được sửa hoặc chi tiết kết quả vào sổ này. Việc tách metadata giúp bài tập trả lời đúng câu hỏi đối chứng mà không mở rộng quyền truy cập.

## 4. Các bất biến của chuỗi phiên bản

Những quy tắc dưới đây là giả định quản trị của mô hình lớp học. Khi áp dụng vào một cơ sở thực tế, người có thẩm quyền phải xác nhận chính sách tương ứng; bài không mặc định chúng là quy định pháp luật.

### 4.1. Không ghi đè lịch sử đã được niêm phong

Phiên bản mới có nhãn riêng và liên kết tới phiên bản trước. Phiên bản trước vẫn có thể được nhắc tới trong đối chứng lịch sử với quyền phù hợp. Việc có phiên bản sau không làm những chứng cứ từng trỏ tới phiên bản trước tự đổi đích.

Giữ lịch sử và cấp quyền đọc lịch sử là hai việc khác nhau. Quy tắc lưu giữ không tự mở quyền đọc nội dung, kể cả cho người đang được xem sổ metadata.

### 4.2. Cùng đối tượng, đúng cạnh kế thừa

Nếu quan hệ khai báo `VER-M → VER-R`, cả hai nhãn phải được gói xác nhận thuộc cùng `OBJ-K`. Không chấp nhận quan hệ chỉ vì tên nhãn gần giống nhau. Mỗi cạnh cần được đối chiếu trực tiếp với nhãn quan hệ và đối chứng thẩm quyền.

Đối với mô hình chuỗi đơn của bài:

- Không có cạnh đi từ một phiên bản về chính nó.
- Không có đường kế thừa quay lại phiên bản đã đi qua.
- Mỗi phiên bản sau có một nhãn trước đã xác định, trừ gốc được xác nhận.
- Nếu xuất hiện nhánh chưa được giải quyết, đánh dấu xung đột đối chứng; không tự chọn một nhánh là hiện hành.

Các quy tắc này kiểm tra cấu trúc lineage, không đánh giá nội dung bên trong nhãn.

### 4.3. Phiên bản hiện hành có đối chứng riêng

Lưu chuỗi lịch sử chưa đủ để kết luận nhãn nào hiện hành. Cần đối chiếu chỉ định hiện hành được cấp cùng phạm vi và mốc áp dụng. Một dòng được ghi nhận sau chỉ nói nó được ghi nhận sau, không tự chứng minh nó hiện hành.

Khi phiên bản sau đã được chỉ định hiện hành, bằng chứng thông báo cho phiên bản trước vẫn giữ nguyên. Nếu gói yêu cầu một hồ sơ đối chứng mới cho cạnh kế thừa tiếp theo, hồ sơ mới phải có nhãn và phạm vi riêng; không sửa lại nhãn đích của hồ sơ cũ.

### 4.4. Không nối chuỗi chỉ bằng một mã tổng hợp

Một dòng “đã đính chính” trên `OBJ-K` không thể cho biết đính chính nào đã xảy ra. Tối thiểu phải truy được từ cạnh phiên bản tới đối chứng thẩm quyền, rồi tới các hồ sơ bằng chứng thông báo liên quan. Không yêu cầu mở nội dung để hoàn thành việc truy vết metadata này.

## 5. Diễn giải đúng bằng chứng thông báo

Bằng chứng thông báo thường bị diễn giải quá mức vì nhiều trạng thái khác nhau cùng được gọi là “đã xong”. Trong bài này, mọi trạng thái dưới đây chỉ là **trạng thái hồ sơ chứng cứ trong gói lớp học**, không là hành động liên hệ.

| Trạng thái đối chứng | Nghĩa được phép kết luận | Chưa được phép kết luận |
|---|---|---|
| Chờ đủ metadata | Hồ sơ còn thiếu trường bắt buộc hoặc thiếu liên kết | Chứng cứ không tồn tại ở bất cứ nơi nào |
| Có chứng cứ lần ghi nhận | Có nhãn chứng cứ cho một lần ghi nhận xác định | Đã có xác nhận đúng cặp phiên bản |
| Có chứng cứ tiếp nhận | Gói chứa nhãn chứng cứ tiếp nhận đúng loại | Đã hiểu hoặc đánh giá nội dung |
| Có xác nhận đúng phạm vi | Gói có xác nhận gắn đúng cặp phiên bản và nhãn tập phạm vi | Mọi phạm vi khác cũng đã được bao phủ |
| Đủ đối chứng theo quy tắc | Các điều kiện của nhãn quy tắc đóng đều đã thỏa | Đã có hành động thực tế, nội dung đúng hoặc đã phát sinh quyết định chuyên môn |
| Cần đối chiếu | Metadata thiếu, không khớp hoặc xung đột | Có thể tự điền phần thiếu theo phỏng đoán |

Không phải mọi chính sách đều đòi cùng loại chứng cứ. Vì vậy hồ sơ phải trỏ tới `closure_rule_ref`; bài không quy định rằng chứng cứ tiếp nhận luôn đủ, cũng không mặc định xác nhận phải có trong mọi trường hợp.

### 5.1. Một hồ sơ có nhiều lần ghi nhận

`notice_ref` xác định hồ sơ đối chứng theo cặp phiên bản và phạm vi đã chốt. `attempt_ref` tách từng lần ghi nhận chứng cứ. Khi có nhiều lần, giữ từng lần và nguồn tương ứng, không chép đè trạng thái lần trước.

Một dòng lặp có cùng nhãn chứng cứ không tự tạo ra một xác nhận mới. Nếu cùng nhãn chứng cứ lại gắn với hai cặp phiên bản khác nhau, đó là mâu thuẫn cần đối chiếu, không phải lý do để chọn bản được nhập sau.

### 5.2. Khóa bằng chứng vào cặp phiên bản

Một xác nhận liên quan `VER-M → VER-R` không thay thế đối chứng cho `VER-R → VER-T`. Ngay cả khi nhãn tập phạm vi giống nhau, cạnh phiên bản vẫn khác nhau. Nếu gói cho phép chứng cứ chung cho nhiều cạnh, phạm vi chung phải được biểu diễn rõ và có thẩm quyền tương ứng; không tự suy ra từ việc chúng có cùng đối tượng.

Một nhãn xác nhận chỉ trỏ tới `OBJ-K` mà không xác định cạnh nào chưa đủ cho mô hình của bài. Chỉ được ghi “chưa xác định được cạnh phiên bản”, không tự gán cho phiên bản đang hiện hành.

### 5.3. Ảnh chụp phạm vi không tự thay đổi theo hiện tại

Nhãn tập phạm vi tại thời điểm lập hồ sơ đối chứng cần được giữ nguyên. Khi gói cung cấp phạm vi mới, ghi liên hệ giữa các nhãn theo thẩm quyền đã có; không thay nhãn cũ bằng tập hiện tại rồi tuyên bố lịch sử đã bao phủ toàn bộ.

Nếu quyền được xác định lại, giữ dấu vết kiểm tra quyền theo gói. Sự tồn tại của một nhãn trong lịch sử không cấp quyền hiện tại để mở nội dung hoặc chia sẻ ra ngoài.

## 6. Luồng đối chiếu chỉ đọc của lớp học

Người học chỉ sử dụng gói metadata niêm phong đã được cho phép. Sơ đồ kết thúc bằng nhận định về mức đủ của đối chứng, không có bước gửi hay phát hành.

```mermaid
flowchart TD
    A[Metadata lop hoc da duoc phep] --> B[Doi chieu object va cap version]
    B --> C{Lineage va tham quyen khop?}
    C -- Khong --> X[Ghi nhan can doi chieu]
    C -- Co --> D[Doi chieu notice va pham vi]
    D --> E{Chung cu gan dung cap?}
    E -- Khong --> X
    E -- Co --> F[Phan biet tung loai chung cu]
    F --> G{Du theo closure rule?}
    G -- Chua --> H[Giu trang thai chua du doi chung]
    G -- Du --> I[Ghi nhan du doi chung trong goi]
```

Luồng gồm các điểm kiểm soát nghiệp vụ:

1. Xác nhận các nhãn trong phạm vi metadata được phép, không tìm thêm tài liệu bên ngoài gói.
2. Dựng quan hệ giữa các phiên bản từ nhãn quan hệ, không dựa vào thứ tự dòng.
3. Đối chiếu chỉ định hiện hành như một bằng chứng riêng.
4. Liên kết mỗi hồ sơ thông báo với đúng cạnh và nhãn tập phạm vi.
5. Phân loại chứng cứ theo ý nghĩa được gói quy định.
6. Kết luận đủ hoặc chưa đủ theo quy tắc được cấp, chỉ trên metadata đã có.

Bất cứ bước nào thiếu đầu vào thì kết quả là một điểm cần đối chiếu. Bài không cho phép tự bổ sung bằng cách mở nhãn niêm phong, hỏi một người nhận hay tạo thêm liên hệ thật.

## 7. Sản phẩm mẫu: cùng đối tượng, các cạnh khác nhau

### 7.1. Gói metadata giả lập được cấp sẵn

Gói lớp học khai báo `SCOPE-K` là phạm vi được phép đối chiếu và `AUTH-H` là nhãn đối chứng thẩm quyền cho các quan hệ, chỉ định và quy tắc dưới đây. Không có dữ liệu nằm bên trong các phiên bản.

**Sổ lineage được cấp:**

| Nhãn đối tượng | Nhãn phiên bản | Nhãn trước | Nhãn quan hệ | Chỉ định do gói cung cấp |
|---|---|---|---|---|
| `OBJ-K` | `VER-M` | Gốc được xác nhận | `REL-A` | Hiện hành tại `τa` |
| `OBJ-K` | `VER-R` | `VER-M` | `REL-B` | Hiện hành tại `τb` |
| `OBJ-K` | `VER-T` | `VER-R` | `REL-C` | Hiện hành tại `τc` |

Gói xác định `τa < τb < τc`. Quan hệ của phiên bản gốc `REL-A` là đối chứng gốc, không phải cạnh tự nối. `REL-B` và `REL-C` là các cạnh kế thừa. Những mốc này không mô tả thời gian thực tế hoặc nội dung kết quả.

**Sổ đối chứng thông báo được cấp:**

| Hồ sơ | Cạnh được nhắc tới | Tập phạm vi | Lần ghi nhận | Chứng cứ | Loại chứng cứ |
|---|---|---|---|---|---|
| `NTF-A` | `VER-M → VER-R` | `SET-P` | `ATT-A` | `EV-P` | Tiếp nhận trong mô phỏng |
| `NTF-A` | `VER-M → VER-R` | `SET-P` | `ATT-A` | `EV-Q` | Xác nhận đúng phạm vi trong mô phỏng |
| `NTF-B` | `VER-R → VER-T` | `SET-P` | `ATT-B` | `EV-U` | Tiếp nhận trong mô phỏng |
| `NTF-B` | `VER-R → VER-T` | `SET-P` | `ATT-C` | `EV-V` | Tiếp nhận trong mô phỏng |

`SET-P` chỉ là nhãn tập đã niêm phong, không phải một người hoặc địa chỉ. Tất cả dòng ở trên thuộc `SCOPE-K`. Gói có `RULE-J`: hồ sơ chỉ được xem là đủ đối chứng khi có chứng cứ tiếp nhận và xác nhận đúng phạm vi cho **chính cạnh phiên bản của hồ sơ**, với các nhãn liên kết hợp lệ. Đây là quy tắc bài tập, không phải yêu cầu chung của HL7 hoặc một khẳng định pháp lý.

### 7.2. Kết luận được phép từ gói

- Chuỗi được cấp là `VER-M → VER-R → VER-T`, cùng thuộc `OBJ-K`. Nhãn hiện hành tại `τc` là `VER-T` theo chỉ định đã cấp.
- `NTF-A` đủ đối chứng theo `RULE-J`: `EV-P` và `EV-Q` khớp đúng cạnh, tập phạm vi và hồ sơ.
- `NTF-B` chưa đủ đối chứng theo `RULE-J`: có nhãn chứng cứ tiếp nhận nhưng chưa có nhãn xác nhận đúng phạm vi cho cạnh `VER-R → VER-T`.
- `EV-Q` không được chuyển sang làm bằng chứng đủ cho `NTF-B`, dù cùng `OBJ-K` và `SET-P`.
- `ATT-B` và `ATT-C` được giữ là các lần ghi nhận khác nhau. Việc có thêm một dòng tiếp nhận không tự trở thành xác nhận đúng phạm vi.

Không từ các kết luận này suy ra người nào đã được liên hệ, phiên bản nào đúng về chuyên môn hay cần làm gì với nội dung. Người học chỉ trình bày phạm vi chứng cứ và khoảng trống metadata.

### 7.3. Điểm thiết kế và điều kiện chấp nhận

| Điểm thiết kế | Điều kiện chấp nhận trên gói lớp học |
|---|---|
| Dựng chuỗi không dựa vào tên mã | Các cạnh giải thích được bằng `REL-B`, `REL-C`, không bằng chữ cái |
| Giữ phiên bản cũ | `VER-M` và `VER-R` vẫn có nhãn và quan hệ lịch sử khi `VER-T` hiện hành |
| Không lan truyền bằng chứng | Kết luận của `NTF-A` không làm đổi trạng thái đối chứng của `NTF-B` |
| Phân biệt loại chứng cứ | `EV-U`, `EV-V` vẫn là tiếp nhận, không bị diễn giải thành xác nhận |
| Kết luận đúng mức | Chỉ nêu “chưa đủ theo `RULE-J`”, không nêu “chưa ai được thông báo” |
| Bảo vệ phạm vi | Phần trình bày chỉ có nhãn và metadata được phép, không mở niêm phong |

### 7.4. Các biến thể ngoại lệ độc lập

Các biến thể sau thay đổi từng điều kiện riêng, không cộng dồn vào gói chính:

- **Thiếu cạnh:** Gói có `VER-T` nhưng thiếu `REL-C`. Không tự nối `VER-R → VER-T` từ thứ tự dòng; ghi thiếu đối chứng lineage.
- **Xác nhận không có đích:** Một nhãn xác nhận chỉ gắn `OBJ-K`. Không mặc định nó thuộc `NTF-B`; ghi chưa xác định được cạnh và phạm vi.
- **Dòng đến muộn:** Chứng cứ được ghi nhận sau chỉ định hiện hành nhưng trỏ rõ cạnh cũ. Giữ cạnh cũ và cả mốc ghi nhận; không đổi đích sang cạnh mới.
- **Phạm vi khác:** Chứng cứ có `SET-Z`, hồ sơ yêu cầu `SET-P`. Ghi chưa khớp phạm vi, không tự coi hai tập tương đương.
- **Nhánh cạnh tranh:** Có thêm nhãn nhánh và thẩm quyền chưa rõ. Không tự lựa chọn nhánh chỉ vì nó được nhập sau; ghi cần đối chiếu chỉ định hiện hành.
- **Trùng nhãn chứng cứ:** Cùng `EV-U` xuất hiện lặp với liên kết giống hệt. Giữ dấu vết nguồn theo quy tắc gói; không đếm dòng lặp như một loại chứng cứ mới.

### 7.5. Sản phẩm đầu ra hoàn chỉnh: phiếu đối chiếu metadata

Quy trình đầu-cuối của sản phẩm mẫu là nhận gói đã được phép ở mục 7.1, đối chiếu chuỗi và chỉ định hiện hành, xét từng hồ sơ theo `RULE-J`, rồi hoàn tất các kết luận ở mục 7.2. Bảng dưới là bộ điều kiện chấp nhận cho phiếu đó, không phải lệnh thao tác trên dữ liệu:

| Mã | Cho trước (Given) | Khi đối chiếu (When) | Kết luận phải ghi (Then) |
|---|---|---|---|
| AC-1 | `OBJ-K` có `REL-A`, `REL-B`, `REL-C` và chỉ định tại `τc` trong phạm vi `AUTH-H` | Đối chiếu gốc, từng cạnh và chỉ định riêng | Chuỗi `VER-M → VER-R → VER-T` có đối chứng; `VER-T` hiện hành tại `τc`; các nhãn lịch sử được giữ |
| AC-2 | `NTF-A` có `EV-P` tiếp nhận và `EV-Q` xác nhận đúng cạnh `VER-M → VER-R`, `SET-P` | Áp dụng `RULE-J` trong `SCOPE-K` | `NTF-A` đủ đối chứng theo quy tắc đã cấp, chỉ trong phạm vi metadata của gói |
| AC-3 | `NTF-B` chỉ có `EV-U`, `EV-V` là tiếp nhận; `EV-Q` thuộc cạnh khác | Xét đủ loại chứng cứ cho cạnh `VER-R → VER-T` | `NTF-B` chưa đủ; khoảng trống là xác nhận đúng phạm vi cho chính cạnh ấy; không chuyển `EV-Q` sang |
| AC-4 | Biến thể độc lập thiếu `REL-C` ở mục 7.4 | Kiểm tra đầu vào trước khi khẳng định chuỗi đầy đủ | Ghi thiếu đối chứng lineage của cạnh tới `VER-T`; không lấy bảng kết luận của gói chính áp vào biến thể |
| AC-5 | Biến thể độc lập có chứng cứ `SET-Z` nhưng hồ sơ yêu cầu `SET-P` | Đối chiếu nhãn tập phạm vi | Ghi chưa khớp phạm vi; không mở hai tập để tìm người nhận hoặc tự công nhận tương đương |

Ba lựa chọn thiết kế làm cho đầu ra kiểm chứng được:

1. **Tách chỉ định hiện hành khỏi kết luận thông báo:** `AC-1` không phụ thuộc `AC-2`, `AC-3`, vì sự đầy đủ của chuỗi và mức đủ bằng chứng thông báo trả lời hai câu hỏi khác nhau.
2. **Xét theo cạnh và loại chứng cứ:** `AC-2`, `AC-3` không đếm số dòng để đóng hồ sơ, vì nhiều chứng cứ tiếp nhận vẫn không thay thế loại xác nhận mà `RULE-J` yêu cầu.
3. **Giữ ngoại lệ thành đầu vào riêng:** `AC-4`, `AC-5` không sửa kết luận của gói chính, vì mỗi biến thể chỉ đổi một điều kiện và không được cộng dồn. Kết quả cần đối chiếu vẫn chỉ là nhận định về metadata, không kích hoạt liên hệ hay mở nội dung.

## 8. Quyền truy cập và trách nhiệm đối chứng

Phân quyền trong bài chỉ nói đến metadata niêm phong, không bao gồm quyền truy cập nội dung kết quả. Mô hình vai trò sau là giả lập:

| Vai trò lớp học | Phạm vi được giao | Giới hạn |
|---|---|---|
| `ROLE-P` | Đối chiếu lineage trong `SCOPE-K` | Không suy ra hoặc thay đổi nội dung phiên bản |
| `ROLE-Q` | Đối chiếu nhãn thẩm quyền và chỉ định hiện hành | Không tự tạo thẩm quyền còn thiếu |
| `ROLE-S` | Đối chiếu bằng chứng thông báo theo `RULE-J` | Không liên hệ, gửi hoặc chia sẻ |
| `ROLE-A` | Kiểm tra liên kết giữa các sổ metadata đã cho phép | Không mở rộng sang dữ liệu ngoài gói |

Cần lưu nhãn vai trò và phạm vi liên quan khi ghi nhận đối chứng. Việc một vai trò xem được sổ phiên bản không tự cấp quyền xem sổ khác. Nếu gói không cho phép một phần metadata, kết luận phải phản ánh giới hạn đó thay vì tìm cách truy thêm.

Bài không xác định bên chịu viện phí hoặc điều chỉnh tài chính vì không có hồ sơ tài chính trong gói. Quan hệ kế thừa phiên bản và chứng cứ thông báo không tự làm phát sinh, thay đổi hay chấm dứt nghĩa vụ thanh toán. Khi phân tích liên kết sang nghiệp vụ khác trong tài liệu được giao riêng, phải có đối chứng và thẩm quyền riêng cho nghiệp vụ ấy.

## 9. Lỗi thường gặp và cách sửa

### Chỉ giữ một trạng thái “đã thông báo” trên đối tượng

Hậu quả là không biết nó thuộc cạnh phiên bản nào. Cách khắc phục trong mô hình: giữ hồ sơ riêng theo cặp phiên bản, phạm vi và quy tắc đóng; trạng thái tổng hợp chỉ là cách diễn đạt từ những đối chứng ấy.

### Cập nhật mọi liên kết cũ về phiên bản hiện hành

Hậu quả là mất khả năng tái hiện một bằng chứng lịch sử. Cách khắc phục: liên kết chứng cứ với nhãn phiên bản cụ thể; tham chiếu hiện hành được giữ riêng. Đây là cách cụ thể hóa yêu cầu truy nguyên theo phiên bản, phù hợp với việc Provenance có thể tham chiếu cả phiên bản quá khứ. [HL7 FHIR R4: Provenance, Boundaries and Relationships](https://hl7.org/fhir/R4/provenance.html#bnr).

### Coi thời điểm nhập là thời điểm hiệu lực

Hậu quả là chuỗi diễn giải sai khi metadata đến muộn. Cách khắc phục: phân biệt mốc sự kiện, mốc ghi nhận và mốc chỉ định hiệu lực trong gói, không tự điền mốc chưa biết.

### Gộp mọi chứng cứ thành một loại “thành công”

Hậu quả là chứng cứ tiếp nhận bị coi như xác nhận đúng phạm vi. Cách khắc phục: giữ loại chứng cứ cùng quy tắc diễn giải, không đổi nghĩa theo mong muốn đóng hồ sơ.

### Bổ sung nội dung vào sổ để “dễ hiểu hơn”

Hậu quả là mở rộng dữ liệu vượt mục tiêu đối chứng. Cách khắc phục: chỉ dùng nhãn niêm phong, mã loại metadata và liên kết được phép; phần diễn giải nêu khoảng trống bằng chứng, không sao chép nội dung hay nêu suy đoán.

### Sửa dòng chứng cứ cũ cho khớp câu chuyện mới

Hậu quả là không còn phân biệt bằng chứng ban đầu và phần được đối chiếu sau. Cách khắc phục: giữ lịch sử metadata và dòng đính chính có liên kết, thẩm quyền, mốc ghi nhận riêng. FHIR R4 mô tả việc cập nhật hoặc xóa AuditEvent thường không được chấp nhận để bảo vệ tính toàn vẹn nhật ký; chi tiết quản trị của mô hình lớp học vẫn là quy tắc riêng, không phải tuyên bố hệ thống đã tuân thủ chuẩn. [HL7 FHIR R4: AuditEvent, Background and Context](https://hl7.org/fhir/R4/auditevent.html#bnc).

## 10. Bài thực hành

Bài thực hành chỉ yêu cầu viết kết luận từ metadata, không tạo thêm chứng cứ hoặc thực hiện hành động bên ngoài.

Mỗi bài dưới đây là một gói giả lập độc lập; lớp học cho phép đối chiếu đúng các nhãn được liệt kê và không cấp quyền truy cập nội dung. Các bài được xếp từ nhận diện cơ bản đến kiểm tra ngoại lệ và tổng hợp tiêu chí chấp nhận.

### Bài 1: Tách chuỗi và chỉ định hiện hành

Gói cấp `OBJ-D`, hai phiên bản `VER-G`, `VER-L` và quan hệ `REL-G` xác nhận `VER-G → VER-L`. `VER-G` được xác nhận là gốc; `AUTH-D` xác nhận quan hệ và chỉ định `VER-L` hiện hành tại `τd` trong `SCOPE-D`. Không có hồ sơ thông báo hoặc quy tắc đóng trong gói này.

Yêu cầu: lập bảng ba dòng gồm chuỗi đã xác định, nhãn hiện hành tại `τd` và điều chưa thể kết luận về thông báo. Mỗi dòng phải dẫn dữ kiện cho phép hoặc nêu rõ dữ kiện còn thiếu.

### Bài 2 (Bài A): Thiếu xác nhận theo cạnh

Gói độc lập cấp `OBJ-N`, chuỗi `VER-A → VER-D → VER-F`, cùng `SCOPE-L`. `NTF-D` nhắc `VER-D → VER-F` và `SET-W`. `EV-D` là chứng cứ tiếp nhận gắn đúng hồ sơ. `EV-F` là xác nhận đúng phạm vi nhưng nhắc `VER-A → VER-D`, không có đối chứng cho phép dùng chung. `RULE-L` yêu cầu tiếp nhận và xác nhận đúng cạnh, đúng tập phạm vi.

Yêu cầu: nêu trạng thái đối chứng của `NTF-D`, chỉ ra giới hạn của `EV-F` và viết một câu kết luận không vượt quá gói đã cấp.

### Bài 3 (Bài B): Metadata đến muộn

Gói độc lập cấp `OBJ-S`, chuỗi `VER-H → VER-J`, với chỉ định hiện hành của `VER-J` tại `τh`. Nhãn `EV-H` nhắc rõ phiên bản `VER-H`, có mốc sự kiện `τg` và mốc ghi nhận `τj`. Gói xác định `τg < τh < τj`; không có hồ sơ thông báo hay quy tắc đóng nào khác.

Yêu cầu: phân biệt các mốc và giải thích vì sao không được đổi đích `EV-H` thành `VER-J`. Nêu những điều chưa thể kết luận về đối chứng thông báo.

### Bài 4 (Bài C): Chưa xác định quan hệ

Gói độc lập cấp `OBJ-V`, các nhãn `VER-P`, `VER-U`, `VER-W`. Chỉ có quan hệ được phép `VER-P → VER-U`; không có đối chứng gốc, kế thừa hoặc chỉ định hiện hành cho `VER-W`. Tên nhãn không mang nghĩa thứ tự. Người học chỉ được đối chiếu các metadata này.

Yêu cầu: mô tả phần lineage có thể khẳng định và phần phải giữ là chưa xác định. Không tự tạo quan hệ hoặc chọn phiên bản hiện hành.

### Bài 5: Tổng hợp điều kiện chấp nhận

Gói độc lập cho phép đối chiếu `OBJ-X` trong `SCOPE-X`. `AUTH-X` xác nhận `VER-B` là gốc và quan hệ `REL-X` nối `VER-B → VER-E`; không có chỉ định hiện hành. `NTF-X` nhắc đúng cạnh ấy, tập `SET-X` và `RULE-X`. Quy tắc này yêu cầu chứng cứ tiếp nhận cùng xác nhận đúng cạnh, đúng tập phạm vi; dòng lặp không tạo thêm loại chứng cứ.

| Hồ sơ | Cạnh | Tập phạm vi của chứng cứ | Lần ghi nhận | Chứng cứ | Loại |
|---|---|---|---|---|---|
| `NTF-X` | `VER-B → VER-E` | `SET-X` | `ATT-X1` | `EV-X1` | Tiếp nhận |
| `NTF-X` | `VER-B → VER-E` | `SET-X` | `ATT-X1` | `EV-X1` | Tiếp nhận, bản lặp metadata của dòng trên |
| `NTF-X` | `VER-B → VER-E` | `SET-Y` | `ATT-X2` | `EV-X2` | Xác nhận với `SET-Y` |

Yêu cầu: viết bốn điều kiện Cho trước–Khi–Thì cho việc giữ chuỗi lịch sử, xử lý bản lặp, đối chiếu tập phạm vi và giới hạn kết luận hiện hành. Kèm một câu kết luận về `NTF-X` theo `RULE-X`. Không bổ sung chứng cứ, chỉ định hoặc quan hệ tương đương `SET-X` với `SET-Y`.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–5</summary>

**Bài 1**

| Nội dung | Kết luận | Căn cứ |
|---|---|---|
| Chuỗi | `VER-G → VER-L`, gốc là `VER-G` | `REL-G` cùng đối chứng `AUTH-D` xác nhận, không dựa vào chữ cái |
| Hiện hành | `VER-L` tại `τd` | Chỉ định được gói cấp; không tự kéo kết luận sang mốc khác |
| Thông báo | Chưa thể xác định mức đủ đối chứng | Không có hồ sơ, chứng cứ hay quy tắc đóng; thiếu trong gói không chứng minh chưa từng có liên hệ ngoài gói |

**Bài 2 (Bài A của gói nền)**

`NTF-D` chưa đủ theo `RULE-L`. `EV-D` đáp ứng loại tiếp nhận cho hồ sơ, nhưng `EV-F` nhắc cạnh `VER-A → VER-D`, không phải cạnh `VER-D → VER-F` đang xét; chưa có đối chứng cho phép dùng chung. Câu kết luận phù hợp: “Trong metadata của gói `SCOPE-L`, `NTF-D` chưa có xác nhận đúng cạnh theo `RULE-L`.” Không đổi đích `EV-F` và không suy ra đã hay chưa liên hệ thật.

**Bài 3 (Bài B của gói nền)**

`τg` là mốc sự kiện gắn với `EV-H`, `τh` là mốc chỉ định `VER-J` hiện hành, `τj` là mốc ghi nhận chứng cứ. Quan hệ `τg < τh < τj` cho thấy metadata được ghi nhận sau mốc chỉ định mới, nhưng đích của nó vẫn là `VER-H` theo liên kết đã cấp. Không đủ dữ kiện xác định hồ sơ, cạnh chuyển tiếp, tập phạm vi hay quy tắc đóng của thông báo, nên chưa thể đánh giá mức đủ. Cũng không tự kết luận `VER-H` hiện hành tại `τg` vì gói không cấp chỉ định cho mốc ấy.

**Bài 4 (Bài C của gói nền)**

Có thể khẳng định quan hệ `VER-P → VER-U` của `OBJ-V` vì gói cho phép quan hệ đó. `VER-W` chỉ là nhãn có mặt trong gói; chưa xác định được gốc, quan hệ kế thừa hoặc chỉ định hiện hành của nó. Không tự đặt `VER-W` trước hoặc sau hai nhãn còn lại; cũng chưa đủ đối chứng để gọi `VER-P` là gốc hay chọn bất cứ nhãn nào là hiện hành. Giới hạn này giữ nguyên sự khác nhau giữa “chưa được xác định” và “không tồn tại”.

**Bài 5**

| Cho trước | Khi | Thì |
|---|---|---|
| `AUTH-X` xác nhận gốc `VER-B` và `REL-X` | Dựng chuỗi theo đối chứng | Ghi `VER-B → VER-E`, giữ cả hai nhãn; không sửa lịch sử |
| Hai dòng `EV-X1` có metadata giống nhau | Phân loại chứng cứ | Ghi một nhãn chứng cứ tiếp nhận xuất hiện lặp; giữ dấu vết nguồn theo gói, không nâng thành xác nhận |
| `EV-X2` gắn `SET-Y`, hồ sơ đòi `SET-X` | Đối chiếu tập phạm vi theo `RULE-X` | Ghi chưa khớp tập phạm vi; không tự coi hai nhãn tương đương |
| Không có chỉ định hiện hành | Xét yêu cầu chọn nhãn hiện hành | Ghi chưa xác định được từ gói; không dùng thứ tự dòng hoặc tên nhãn để chọn |

Kết luận: `NTF-X` chưa đủ theo `RULE-X` do chưa có xác nhận đúng tập `SET-X` cho cạnh đã nêu; số dòng lặp không lấp khoảng trống này. Đây là kết luận đối chứng metadata, không phải quyết định xử lý nội dung hoặc gửi thông báo.

</details>

## 11. Câu hỏi tự kiểm tra

1. Provenance và AuditEvent trả lời hai góc nhìn nào; vì sao không dùng chúng như hai tên gọi đồng nghĩa?
2. Vì sao một chuỗi lineage đầy đủ chưa chứng minh hồ sơ thông báo đủ đối chứng?
3. Nếu gói không xác nhận gốc mà `predecessor_ref` trống, có thể coi đó là gốc không? Vì sao?
4. Hai lần ghi nhận tiếp nhận khác nhau có mặc nhiên đáp ứng yêu cầu xác nhận đúng phạm vi không?
5. Nếu cùng một nhãn chứng cứ gắn hai cạnh không tương thích, có được chọn liên kết được ghi nhận sau không?
6. Quyền đối chiếu sổ lineage có tự cho phép đọc sổ bằng chứng khác hoặc mở nội dung phiên bản không?
7. Từ đâu xác định quy tắc đủ đối chứng của lớp học; việc bài tham khảo FHIR có biến quy tắc ấy thành yêu cầu chung của FHIR không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–7</summary>

1. Provenance mô tả nguồn gốc và hoạt động liên quan tới một phiên bản; AuditEvent ghi nhận sự kiện phục vụ kiểm tra. Hai góc nhìn có thể bổ sung nhau nhưng bằng chứng ở góc nhìn này không tự lấp liên kết còn thiếu ở góc nhìn kia.
2. Lineage xác định quan hệ phiên bản; mức đủ đối chứng thông báo còn phụ thuộc hồ sơ, cạnh, tập phạm vi, loại chứng cứ và quy tắc đóng riêng. Vì thế chuỗi đầy đủ và hồ sơ thông báo chưa đủ có thể cùng tồn tại.
3. Không. Trống chỉ là một giá trị thiếu; gốc cần đối chứng xác nhận riêng theo mô hình bài. Tự suy ra gốc sẽ biến thiếu metadata thành quan hệ chưa được cấp.
4. Không. Chúng vẫn là tiếp nhận; chỉ khi quy tắc được cấp coi loại ấy là đủ thì mới được kết luận đủ. Với `RULE-J`, còn cần xác nhận đúng phạm vi cho cùng cạnh.
5. Không. Đây là xung đột liên kết cần ghi nhận để đối chiếu trong phạm vi được phép; mốc nhập sau không phải đối chứng cho tính đúng của liên kết.
6. Không. Mỗi quyền phải gắn hành động và phạm vi; quyền xem một sổ không mở rộng sang sổ khác, nội dung niêm phong hoặc chia sẻ ra ngoài.
7. Từ `closure_rule_ref` và đối chứng thẩm quyền trong gói được cấp. `RULE-J` là giả định giáo học; nguồn FHIR chỉ hỗ trợ khái niệm truy nguyên và nhật ký, không xác lập quy tắc đóng hồ sơ của lớp học.

</details>

## 12. Checklist nghiệm thu

- [ ] Xác nhận mọi nhãn dùng trong phần trình bày thuộc gói metadata được phép; không thêm nội dung niêm phong hoặc thông tin liên hệ.
- [ ] Liên kết mỗi phiên bản với đúng đối tượng; mỗi cạnh đều có nhãn quan hệ và đối chứng thẩm quyền trong phạm vi.
- [ ] Phân biệt gốc được xác nhận với trường nhãn trước còn thiếu; không tự bù cạnh hoặc chọn nhánh chưa rõ.
- [ ] Kiểm tra chuỗi đơn không tự nối, không quay vòng và không có nhánh chưa được giải quyết bị coi là hiện hành.
- [ ] Đối chiếu chỉ định hiện hành cùng mốc áp dụng riêng; không chọn bằng chữ cái hoặc mốc ghi nhận muộn nhất.
- [ ] Gắn từng hồ sơ, lần ghi nhận và chứng cứ vào chính xác cạnh phiên bản và nhãn tập phạm vi của chúng.
- [ ] Giữ loại chứng cứ và dấu vết lần ghi nhận; không đếm dòng lặp như xác nhận mới, không chuyển chứng cứ sang cạnh khác.
- [ ] Áp dụng đúng quy tắc đóng được cấp; nêu rõ điều kiện thiếu hoặc xung đột khi chưa thể kết luận đủ.
- [ ] Phân biệt mốc sự kiện, mốc ghi nhận và mốc chỉ định; giữ đích lịch sử khi metadata đến muộn.
- [ ] Giới hạn kết luận ở mức đủ metadata; không suy ra nội dung đúng, hành động liên hệ thật, quyết định chuyên môn hoặc nghĩa vụ tài chính.

## 13. Tài liệu tham khảo

Các nguồn dưới đây đã được mở để đối chiếu khái niệm trong bài. Dùng bản **FHIR R4 v4.0.1** làm mốc tham khảo cố định, không trộn trường hoặc quy tắc giữa các phiên bản tiêu chuẩn.

- [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html): đối chiếu nguồn gốc, hoạt động liên quan tới phiên bản và tham chiếu đích cụ thể.
- [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html): đối chiếu ý nghĩa nhật ký sự kiện và việc bảo vệ toàn vẹn bản ghi.
- [HL7 FHIR R4: version-specific read](https://hl7.org/fhir/R4/http.html#vread): chỉ dùng để đối chiếu tính không mang nghĩa của nhãn phiên bản; bài không hướng dẫn tương tác giao diện.

Các nhãn `RULE-J`, `SCOPE-K`, cách chia sổ và trạng thái đối chứng là thiết kế giáo học, không phải mã chuẩn HL7, thời hạn lưu trữ bắt buộc hoặc chứng nhận tuân thủ. Chúng giúp người học diễn đạt yêu cầu rõ ràng: giữ được chuỗi phiên bản, gắn đúng chứng cứ, giữ đúng mức kết luận và không vượt phạm vi metadata được cho phép.
