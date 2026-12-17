# Bổ sung hàng từ khu dự trữ sang khu lấy hàng

> Hàng còn trong khu dự trữ không có nghĩa nhân viên có thể lấy ngay tại ô soạn hàng, còn một nhiệm vụ bổ sung đã được tạo chưa chứng minh hàng đã đến nơi. Phải nối nhu cầu xuất với đúng nguồn đủ điều kiện, sức chứa đích, lượng đang di chuyển và bằng chứng nhận tại khu lấy; một lần quét không được cộng thêm hàng hoặc giải phóng trách nhiệm trước khi có căn cứ.

## Mục tiêu học tập

- Phân biệt lượng thực giữ, lượng đủ điều kiện, lượng đã dành và lượng đang di chuyển khi lập kế hoạch bổ sung.
- Tính lượng bổ sung theo nhu cầu, đệm và quy cách nguyên thùng; kiểm tra độc lập giới hạn nguồn và sức chứa đích.
- Lập hồ sơ nhiệm vụ nối đúng nhu cầu, chủ hàng, sản phẩm, lô, vị trí và người giữ qua hai đầu xác nhận.
- Đối chiếu lượng khi nhận từng phần, quét trùng, mất kết nối, thay đích hoặc nhận sự kiện sai thứ tự mà không tạo thêm hàng.
- Viết quy tắc nghiệm thu cho việc đóng nhiệm vụ và sửa sai sau khi lấy/xuất; tách kết quả bổ sung khỏi POD và đối soát COD.

## 1. Bổ sung phục vụ lấy hàng, không tạo thêm tồn kho

Trong kho hoàn tất đơn, **khu dự trữ** thường giữ phần hàng chưa đặt ở vị trí phục vụ thao tác lấy thường xuyên. **Khu lấy hàng** bố trí phần hàng có thể được lấy cho công việc xuất theo điều kiện của kho. Bổ sung là đưa đúng phần hàng từ nguồn sang đích để hoạt động lấy không bị thiếu nguồn thực hiện. Đây là một luồng di chuyển nội bộ có kiểm soát, không phải nhận thêm hàng từ chủ hàng hoặc ghi nhận đã giao khách.

Tên khu vực không tự xác lập quyền sử dụng. Một vị trí dự trữ có thể chứa hàng đang kiểm, hàng đã dành cho việc khác và hàng đủ điều kiện. Một vị trí lấy cũng có thể còn hàng bị chặn. Vì vậy, câu hỏi cần phân tích không chỉ là “ô lấy còn bao nhiêu?” mà là:

- Có những nhu cầu xuất nào cần được phục vụ và cần xong trước mốc nào?
- Phần hàng nào tại ô lấy đã được xác minh, đủ điều kiện và chưa bị dùng cho nghĩa vụ khác?
- Nguồn dự trữ nào được phép cấp, với đúng chủ hàng, mặt hàng, lô và đơn vị tính?
- Khi hàng đang trên đường, ai đang giữ, lượng nào chưa đến đích và có được tiếp tục lấy đơn không?
- Khi người thực hiện báo nhận thiếu hoặc đích hết chỗ, phần còn lại thuộc nhiệm vụ nào?

Bài học xem xét kho hàng thông thường, không nguy hiểm. Các ngưỡng, mã, thời gian và chính sách của ví dụ là giả định để phân tích nghiệp vụ, không phải định mức chung hoặc cấu hình bắt buộc của một sản phẩm quản lý kho.

### 1.1. Phân biệt các đối tượng nối với bổ sung

| Đối tượng | Vai trò trong luồng | Không được suy ra chỉ từ đối tượng đó |
|---|---|---|
| Nhu cầu hoặc dòng đơn hàng | Xác định lượng sản phẩm cần thực hiện cho khách | Đã có kiện đóng gói hoặc đã bàn giao vận chuyển |
| Nhiệm vụ bổ sung | Chuyển một phạm vi nguồn tới đích và theo dõi kết quả | Đã tăng lượng được lấy tại đích |
| Thùng, khay hoặc đơn vị chứa nội bộ | Giữ và nhận diện phần hàng khi vận chuyển trong kho | Là một kiện giao khách hoặc một vận đơn |
| Kiện hàng xuất | Gắn phần hàng đã đóng với định danh vật lý giao nhận | Toàn bộ đơn đã giao chỉ vì một kiện hoàn tất |
| Vận đơn | Tham chiếu phạm vi dịch vụ vận chuyển sau khâu kho | Bằng chứng rằng hàng đã rời vị trí dự trữ hoặc đã đến ô lấy |
| Lần giao và bằng chứng giao | Ghi kết quả thực hiện giao đối với đúng kiện/phần hàng | Nhiệm vụ bổ sung nội bộ đã đúng hoặc COD đã nộp đủ |

Một nhiệm vụ bổ sung có thể phục vụ nhiều dòng đơn, nhưng không được tạo lại các nghĩa vụ đã tồn tại. Ngược lại, một dòng đơn có thể cần nhiều nhiệm vụ bổ sung do nguồn khác lô, khác vị trí hoặc do một lần nhận đích chỉ hoàn tất một phần.

## 2. Khi nào cần bổ sung và ưu tiên nhiệm vụ nào?

Có thể phát sinh bổ sung vì ô lấy xuống dưới ngưỡng duy trì, vì nhu cầu sắp phát hành vượt lượng có thể lấy, hoặc do kế hoạch bố trí hàng thay đổi. Tài liệu [Microsoft: Replenishment overview](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/replenishment) phân biệt các cơ chế theo nhu cầu và ngưỡng tồn tại vị trí. Khi mô tả yêu cầu, cần chốt rõ cơ chế nào tạo nhiệm vụ, không trộn mọi tín hiệu thành các lệnh di chuyển độc lập.

### 2.1. Ba cách dùng tín hiệu trong bài toán nghiệp vụ

| Tín hiệu | Quyết định cần có | Rủi ro nếu chỉ tạo thêm nhiệm vụ |
|---|---|---|
| Lượng đủ điều kiện tại ô lấy xuống dưới ngưỡng | Bổ sung tới mức nào, thời điểm kiểm và phạm vi tính | Các lượt kiểm kế tiếp tạo nhiều lệnh cùng cấp một lượng |
| Đợt lấy có phần thiếu | Cấp đúng phần thiếu trước hạn lấy; có cho lấy tách không | Cộng cả nhu cầu đã được nhiệm vụ đang mở bao phủ |
| Dự kiến cao điểm hoặc thay vị trí lấy | Dành nguồn và sức chứa theo kế hoạch đã duyệt | Hàng ít ưu tiên chiếm chỗ của nhiệm vụ gấp đã được cam kết |

Để tránh đếm kép, người phân tích phải xác định một **phạm vi nhu cầu đã được bao phủ**: chẳng hạn dòng đơn, đợt lấy và lượng còn chưa cấp. Hai tín hiệu khác nhau có thể cùng chỉ vào một thiếu hụt. Được phép hợp nhất nhu cầu theo quy tắc, nhưng phải giữ được quan hệ trở lại từng nghĩa vụ và không cho cùng lượng nguồn được hứa hai lần.

### 2.2. Ưu tiên không chỉ là xếp theo thời điểm tạo

Ưu tiên có thể dựa vào giờ cần xong của công việc lấy, mức độ thiếu, khả năng sử dụng nguồn khác, độ dài hành trình và nguồn lực tiếp nhận tại đích. Các điều kiện bắt buộc về quyền sử dụng hàng, đúng chủ và sức chứa vẫn phải được kiểm trước tiêu chí tối ưu quãng đường.

Một nhiệm vụ được gắn “gấp” không được tự vượt điều kiện chất lượng hoặc chiếm phần đã dành cho đơn khác. Nếu không đủ khả năng hoàn tất, cần trả ra một kết quả có thể hành động: cho phép xuất tách phần nào, đổi ô lấy nào, chuyển giờ nào đã được duyệt, hoặc giữ đơn chờ ai quyết định. Không chỉ đổi trạng thái chung thành “đang xử lý”.

## 3. Chốt đúng lượng: thiếu tại ô lấy khác thiếu toàn kho

### 3.1. Các lượng cần được định nghĩa riêng

| Lượng | Ý nghĩa để ra quyết định | Điểm phải làm rõ |
|---|---|---|
| Thực giữ tại nguồn/đích | Hàng có bằng chứng đang nằm trong phạm vi đó | Mốc dữ liệu, đơn vị, lô, người xác nhận và mức kiểm |
| Đủ điều kiện | Phần được phép dùng theo chất lượng, chủ, lô và yêu cầu xuất | Có thể bị chặn dù vẫn chiếm chỗ vật lý |
| Đã dành cho việc khác | Phần không được cấp thêm cho nhiệm vụ này | Phạm vi nghĩa vụ, hiệu lực giữ và điều kiện thu hồi |
| Bổ sung đang mở | Lượng đã có nhiệm vụ hoặc đang trên đường | Không mặc định là lượng tại đích đã có thể lấy |
| Sức chứa đã dành tại đích | Phần chỗ đã hứa cho lượng chưa đến | Không cộng thêm lần nữa khi chuyển từ kế hoạch sang thực nhận |
| Nhu cầu còn phải lấy | Phần chưa hoàn tất của đúng tập dòng đơn | Tránh cộng lại lượng đã lấy, đã hủy hợp lệ hoặc thuộc cùng lần giữ |

Một vị trí có 18 chiếc, trong đó ba chiếc đang chờ kiểm, có thể chỉ có 15 chiếc đủ điều kiện nhưng vẫn bị chiếm chỗ bởi cả 18. Dùng 15 cho tính đáp ứng nhu cầu và dùng 18 cho kiểm sức chứa là hai phép tính có mục đích khác nhau, không phải sai lệch cần “sửa cho bằng”.

### 3.2. Một mô hình tính được sử dụng trong ví dụ

Kho giả định muốn phục vụ nhu cầu đã chốt và để lại một lượng đệm tại ô lấy:

```text
Lượng thiếu mục tiêu
  = max(0, nhu cầu còn phải lấy + đệm sau lấy
             - lượng đủ điều kiện đang có tại đích
             - lượng đến đã được xác nhận dùng để lập kế hoạch)
```

Đây là mô hình lập kế hoạch của bài, không phải công thức áp dụng cho mọi kho. Cần chốt “lượng đến” chỉ gồm nhiệm vụ đã có nguồn và mốc đến đáng tin nào; trong thực hiện, hàng đó vẫn phải được đích kiểm nhận trước khi cấp cho lấy hàng. Nếu không có lượng đến đủ căn cứ thì thành phần cuối bằng 0.

Nếu nhu cầu 42 chiếc đã bao gồm mười chiếc đang được giữ cho chính các dòng đó, không lấy 42 rồi cộng thêm mười lần nữa. Nếu mười chiếc thuộc nghĩa vụ khác, phải loại chúng khỏi nguồn có thể phục vụ tập nhu cầu này. Phải ghi rõ mẫu số, không chỉ truyền một con số “khả dụng”.

Sau khi tính lượng thiếu, kiểm các giới hạn độc lập:

1. Nguồn đủ điều kiện theo đúng danh tính và không bị giữ cho việc khác.
2. Quy cách di chuyển: được lấy lẻ hay chỉ được lấy nguyên thùng, mỗi thùng bao nhiêu chiếc.
3. Sức chứa đích theo các chiều đang áp dụng; tồn bị chặn vẫn có thể chiếm chỗ.
4. Năng lực thực hiện và mốc cần hoàn tất trước công việc lấy.
5. Quyền tiếp nhận nhiều lô, điều kiện phân ô và bảo toàn dấu vết nếu trộn được phép.

Làm tròn lượng 35 lên 36 vì nguyên thùng sáu chiếc chỉ hợp lệ nếu nguồn và đích đều cho phép 36. Không được làm tròn rồi cố đưa vượt chỗ; cũng không được cắt một thùng thành năm chiếc nếu quy cách thực hiện chưa cho phép mở lẻ.

## 4. Nguồn, đích và hồ sơ nhiệm vụ phải nói cùng một ngôn ngữ

### 4.1. Danh tính hàng không được mất khi đổi khu

Một dòng di chuyển cần ít nhất: kho, chủ hàng theo hồ sơ, mã sản phẩm, đơn vị tính, lô hoặc sê ri nếu áp dụng, trạng thái sử dụng, nguồn, đích và lượng. Mã khay hoặc thùng giúp nối tới vật thể đang được bàn giao, nhưng không thay cho thành phần sản phẩm được xác nhận bên trong.

Nếu một thùng có sáu chiếc, lưu được cả “một thùng” ở cấp thao tác và “sáu chiếc” ở cấp tồn theo quan hệ quy đổi đã duyệt. Không cộng hai đại lượng đó thành bảy. Nếu mở thùng để lấy lẻ được phép, cần giữ dấu vết lượng đã lấy và lượng còn trong thùng cũ; không tạo một bản tồn mới rồi vẫn giữ nguyên lượng đầy đủ tại nguồn.

Với hai chủ hàng có cùng sản phẩm, việc một chủ hết nguồn không cho phép mượn nguồn của chủ còn lại. Nếu chính sách có nghiệp vụ chuyển chủ, đó là quyết định riêng, cần căn cứ và thẩm quyền; không lẩn vào một nhiệm vụ bổ sung thông thường.

### 4.2. Hồ sơ đề xuất của một nhiệm vụ

| Nhóm thông tin | Nội dung cần có |
|---|---|
| Danh tính nhiệm vụ | Mã nội bộ, nguồn phát sinh, phiên bản, quan hệ với nhiệm vụ cũ nếu tách hoặc thay |
| Phạm vi hàng | Chủ, sản phẩm, lô/sê ri, đơn vị gốc và đơn vị thao tác |
| Căn cứ nhu cầu | Các dòng/đợt lấy và phần lượng còn thiếu được nhiệm vụ bao phủ |
| Nguồn | Vị trí, lượng dành, danh tính đơn vị chứa, điều kiện được phép xuất nội bộ |
| Đích | Vị trí/phân ô, điều kiện tiếp nhận, chỗ đã dành và thời hạn hiệu lực |
| Thực hiện | Người nhận việc, người xác nhận nguồn/đích, mốc cần xong, tuyến nội bộ nếu cần |
| Kết quả từng phần | Lượng đề nghị, xác nhận rời nguồn, nhận đích, đang di chuyển, chưa thực hiện và bị tranh chấp |
| Ngoại lệ | Sự việc, bằng chứng, người giữ, quyết định tạm, người có quyền xử lý và thời hạn |

[Oracle: Manage Movement Requests](https://docs.oracle.com/en/cloud/saas/warehouse-management/26b/owmol/manage-movement-requests.html) là một ví dụ tài liệu sản phẩm biểu diễn yêu cầu di chuyển nội bộ theo lượng, đích và trạng thái thực hiện. Bảng trên là sản phẩm phân tích của bài học, không phải bản sao trường dữ liệu hoặc cấu hình Oracle.

## 5. Chuyển hàng phải có hai đầu xác nhận

```mermaid
flowchart TD
    A["Chốt nhu cầu lấy và mốc cần xong"] --> B["Kiểm lượng đủ điều kiện tại ô lấy"]
    B --> C["Đối chiếu nhiệm vụ bổ sung đang mở"]
    C --> D["Chọn nguồn đúng chủ, sản phẩm và lô"]
    D --> E["Kiểm quy cách cùng sức chứa đích"]
    E --> F["Duyệt và dành nguồn, chỗ đích"]
    F --> G["Xác nhận phần hàng rời nguồn"]
    G --> H["Theo dõi lượng đang di chuyển và người giữ"]
    H --> I["Đích kiểm đúng hàng, lượng và điều kiện"]
    I --> J{"Đủ căn cứ chấp nhận?"}
    J -->|Có| K["Ghi lượng nhận đích và quyền cấp dùng"]
    K --> L["Giải phóng phần chờ và phục vụ lấy hàng"]
    J -->|Chưa| M["Giữ đúng phần ngoại lệ, giao người xử lý"]
    M --> I
    L --> N["Đối chiếu toàn nhiệm vụ và phần còn mở"]
```

### 5.1. Cửa ra nguồn

Nhận nhiệm vụ không phải đã lấy hàng. Khi người thực hiện xuất trình phần hàng cần chuyển, xác nhận đúng nguồn, danh tính và lượng thực lấy. Nếu chỉ lấy được 30 trong 36 chiếc, báo 30 đã rời nguồn và sáu chưa lấy; không được ghi sáu đang di chuyển vì kế hoạch ban đầu là 36.

Lượng đang di chuyển phải gắn với người hoặc bộ phận đang giữ cùng bằng chứng giao nhận. Đổi nhân viên không tự đổi người giữ vật lý. Nếu chuyển qua điểm đệm, cần biết đó chỉ là điểm đặt tạm hay một đầu nhận giữ có thẩm quyền; không để hai bên đều cho rằng mình đã hết trách nhiệm.

### 5.2. Cửa vào đích

Đích xác nhận đúng vị trí, phần hàng, lượng và trạng thái được chấp nhận. Việc quét khay tại khu lấy có thể chỉ chứng minh quan sát khay, chưa chứng minh đã kiểm đủ từng sản phẩm hoặc đặt đúng phân ô. Mức xác nhận được suy từ cấp ngoài xuống phải được quy định và có căn cứ về thành phần, niêm phong, lịch sử thay đổi.

Nếu đích nhận đủ lượng nhưng còn phải kiểm chất lượng, tách “đang giữ tại đích” với “được lấy cho đơn”. Nếu đích không còn đủ chỗ do biến động, không tự đổi sang ô bên cạnh rồi coi như đã hoàn thành. Cần một thay đổi có quyền duyệt, kiểm lại điều kiện, ghi vị trí thật và bảo toàn quan hệ với nhu cầu ban đầu.

### 5.3. Đóng một phần khác đóng toàn bộ

Nhiệm vụ có thể có 36 xuất nguồn, 30 nhận đích và sáu còn đang di chuyển. Khi đó phần 30 có thể được sử dụng nếu đủ điều kiện và chính sách cho phép, nhưng nhiệm vụ chưa hoàn tất. Quy tắc đóng phải xử lý hết các phần lượng: nhận đích, trả nguồn, chuyển nhiệm vụ khác được chấp nhận hoặc kết quả ngoại lệ đã được người có quyền kết luận.

Không dùng một dòng “hoàn thành có chênh lệch” để xóa sáu chiếc khỏi phép đối chiếu. Nếu mất hàng thật sự, kết quả xử lý cần liên kết tới hồ sơ được duyệt và tách khỏi kết quả đã chuyển thành công; trách nhiệm và điều chỉnh số liệu phải có căn cứ riêng.

## 6. Ví dụ hoàn chỉnh: cấp sáu thùng nhưng đích nhận thành hai đợt

### 6.1. Dữ kiện và các quy tắc đã chốt

Kho W1 quản lý sách vở thông thường của chủ A. Mặt hàng VO-01 được quản lý bằng **chiếc**, sáu chiếc trong một thùng. Việc bổ sung từ R1 chỉ lấy nguyên thùng; ô lấy P1 cho phép chứa nhiều lô nếu đặt phân ô và ghi nhận riêng. Các lô trong ví dụ đều còn phù hợp yêu cầu xuất, trừ phần bị chặn được nêu cụ thể.

| Vị trí/lô | Thực giữ đầu kỳ | Phần chặn | Dành cho việc khác | Phần đủ điều kiện cho tập nhu cầu đang xét |
|---|---:|---:|---:|---:|
| P1, L09 | 18 | 3 | 0 | 15 |
| R1, L10 | 48 | 12 | 12 | 24 |
| R1, L11 | 48 | 0 | 0 | 48 |
| **Tổng trong hai vị trí** | **114** | **15** | **12** | **87** |

Mười trong 15 chiếc đủ điều kiện tại P1 đã được giữ cho chính nhu cầu DA dưới đây, nên **không phải một nhu cầu bổ sung ngoài 42**. Phần 12 đã dành ở R1 lại thuộc một đơn độc lập không nằm trong DA/DB và không được dùng.

- DA cần lấy 24 chiếc trước 08:45; DB cần 18 chiếc trước cùng mốc. Tổng nhu cầu chưa lấy là **42 chiếc**.
- Mục tiêu trước làm tròn là để lại **tám chiếc đủ điều kiện** sau khi lấy đủ nhu cầu; quy cách nguyên thùng có thể làm đệm thực tế cao hơn.
- P1 có sức chứa vật lý được duyệt cho tối đa **60 chiếc** trong cấu hình bao gói này. Ba chiếc chặn vẫn chiếm chỗ.
- Không có nhiệm vụ bổ sung khác đang mở. Mọi lượng trong bảng là số có căn cứ tại 08:00 ngày D.
- Quy tắc nguồn ưu tiên L10 đủ điều kiện trước L11; không sử dụng phần chặn hoặc phần đã dành cho đơn khác.
- Cả hai nhu cầu được lấy tách khỏi phần bổ sung còn đang đến nếu lượng tại P1 đã đủ điều kiện và có quyết định phát hành lấy phù hợp.

Tính lượng thiếu theo mô hình của kho:

```text
Thiếu trước làm tròn = 42 + 8 - 15 = 35 chiếc
Nguyên thùng sáu chiếc → đề nghị 36 chiếc = sáu thùng
Chỗ trống vật lý tại P1 = 60 - 18 = 42 chiếc
Kiểm đích sau nhận đủ: 18 + 36 = 54 ≤ 60
Nguồn cấp: L10 24 + L11 12 = 36 chiếc
Đệm đủ điều kiện sau lấy đủ: 15 + 36 - 42 = 9 chiếc
```

Nếu lấy nhầm cả 48 chiếc L10 sẽ xâm phạm 12 chiếc chặn và 12 chiếc đã dành. Nếu tính chỗ trống là 60−15 sẽ bỏ qua ba chiếc chặn đang chiếm chỗ, dù phương án 36 trong ví dụ vẫn chưa vượt giới hạn. Sai phương pháp có thể làm một lần cấp lớn hơn được duyệt sai.

### 6.2. Nhật ký thực hiện

Nhiệm vụ BS-97 cấp 36 chiếc. Các thùng T1–T4 chứa L10, T5–T6 chứa L11, mỗi thùng sáu chiếc. Không có thùng nào trong số này là kiện xuất KA/KB được tạo ở bước đóng gói sau đó.

| Mốc | Sự việc và bằng chứng | Quyết định và phần còn mở |
|---|---|---|
| 08:05 | BS-97 được duyệt; nguồn dành 24 L10 + 12 L11; P1 dành chỗ cho 36 | Chưa cộng vào thực giữ P1; không tạo nhiệm vụ thứ hai cho cùng thiếu hụt |
| 08:15 | Nguồn và người M xác nhận sáu thùng/36 chiếc rời R1 | R1 còn 60; M giữ 36 đang di chuyển; P1 vẫn 18 |
| 08:30 | Đích xác nhận T1–T5: 24 L10 + 6 L11 = 30 chiếc, đủ điều kiện | P1 có 48, trong đó 45 đủ điều kiện/ba chặn; M còn giữ T6/sáu chiếc |
| 08:32 | Thiết bị gửi lại cùng bản nhận 30 chiếc do trước đó mất phản hồi | Giữ một kết quả nhận 30; không cộng P1 lên 78 |
| 08:35 | Người có quyền phát hành lấy DA 24 và DB 18; lấy 15 L09 + 24 L10 + 3 L11 = 42, có xác nhận tại khu chờ xuất | P1 còn sáu: ba đủ điều kiện + ba chặn; 42 đang ở khu chờ xuất, chưa phải đã giao khách |
| 08:40 | M bàn giao T6/sáu L11; đích kiểm đúng và chấp nhận | P1 có 12: chín đủ điều kiện + ba chặn; lượng đang di chuyển về 0; BS-97 đủ điều kiện chốt lượng |
| 08:42 | Sự kiện “đã rời R1” xảy ra lúc 08:15 mới được máy chủ tiếp nhận | Bổ sung lịch sử nguồn đúng nhiệm vụ; không lấy tiếp 36 và không làm P1 quay lại đang chờ toàn bộ |
| 08:50 | 42 chiếc được đóng vào các kiện xuất và bàn giao cho chặng vận chuyển có xác nhận | Giảm phạm vi thực giữ của kho theo quy tắc xuất; không sửa lịch sử BS-97 |

Ba chiếc chặn L09 chưa được giải phóng bởi việc BS-97 hoàn thành. Phần 12 L10 đã dành cho đơn độc lập ở R1 cũng không được tự giải phóng. Kết thúc một nhiệm vụ không đồng nghĩa mọi hàng ở nguồn hoặc đích đều khả dụng.

### 6.3. Sản phẩm đầu ra: bảng lượng theo từng mốc

Các cột trong bảng dưới đây cùng dùng đơn vị **chiếc**, xét tổng vật lý giữa hai vị trí, người giữ khi di chuyển và khu chờ xuất. Chưa xuất ra khỏi kho cho đến dòng cuối.

| Mốc nghiệp vụ | R1 | P1 | Đang di chuyển BS-97 | Khu chờ xuất DA/DB | Tổng đang trong phạm vi kho |
|---|---:|---:|---:|---:|---:|
| 08:00 | 96 | 18 | 0 | 0 | 114 |
| 08:15 | 60 | 18 | 36 | 0 | 114 |
| 08:30 | 60 | 48 | 6 | 0 | 114 |
| Sau lấy 42 lúc 08:35 | 60 | 6 | 6 | 42 | 114 |
| Sau nhận T6 lúc 08:40 | 60 | 12 | 0 | 42 | 114 |
| Sau bàn giao vận chuyển 42 lúc 08:50 | 60 | 12 | 0 | 0 | 72 |

Đối chiếu sau xuất: **114 đầu kỳ = 72 còn giữ + 42 đã bàn giao ra**. Tại 08:40, R1 còn 60 gồm 24 L10 và 36 L11; P1 có 12 gồm chín L11 (ba còn sau lấy và sáu vừa nhận) cùng ba L09 bị chặn. Không lấy tổng tồn cả kho làm lượng có thể lấy ở P1.

Bảng kết quả BS-97:

| Phạm vi | Kết quả cuối có căn cứ | Liên kết cần giữ |
|---|---|---|
| L10 | 24 xuất nguồn và 24 nhận đích | T1–T4, xác nhận hai đầu, các dòng lấy dùng nguồn đó |
| L11 | 12 xuất nguồn; nhận sáu rồi sáu | T5/T6, hai mốc nhận, người giữ phần chưa đến |
| Toàn nhiệm vụ | 36 nhận đích, 0 đang di chuyển, 0 chưa xử lý | Phạm vi nhu cầu được bao phủ, sáu thùng, một kết quả cho mỗi sự kiện hợp lệ |
| Nhu cầu DA/DB | Đã lấy 42 và chuyển sang khâu xuất | Không ghi đã giao khách chỉ vì đã lấy đủ |
| Hàng bị chặn | Ba L09 vẫn chặn; 12 L10 ở R1 vẫn chặn | Hồ sơ kiểm chất lượng riêng, không dùng trạng thái BS-97 để giải phóng |

Bốn điểm thiết kế tạo ra khác biệt thực tế:

1. **Dành nguồn và chỗ đích trước:** tránh hai nhiệm vụ cùng hứa một phần hàng hoặc cùng chiếm chỗ trống. Chỗ đã dành được chuyển sang thực chiếm theo lượng thực nhận, không tính thành hai lần.
2. **Theo dõi người giữ phần đang di chuyển:** nhận 30 không làm biến mất T6; biết cần hỏi M và căn cứ nào cần bổ sung.
3. **Cho phép nhận và lấy từng phần có điều kiện:** đáp ứng 42 chiếc khi đích đã có 45 đủ điều kiện, nhưng không giả đóng nhiệm vụ còn sáu chiếc trên đường.
4. **Giữ riêng bằng chứng và trạng thái dẫn xuất:** gửi lại bản tin không làm tăng hàng; bản nguồn đến muộn không phá kết quả đích đã được xác nhận.

### 6.4. Nhánh ngoại lệ độc lập: T6 không thể vào P1

Nhánh này thay cho việc nhận bình thường T6 lúc 08:40, không cộng thêm vào nhật ký chính. Giả sử P1 có một phần kết cấu bị khóa sau lúc lấy 42; người quản lý quyết định không nhận T6 vào ô đó.

M vẫn giữ sáu L11 cho đến khi có đầu nhận mới hợp lệ. Nếu chọn P2, phải kiểm quyền, điều kiện, chỗ trống và khả năng dùng P2 cho DA/DB hoặc đệm tương lai; duyệt phiên bản điều chuyển, xác nhận P2 thực nhận. Không sửa lùi đích ban đầu thành P2 để xóa lịch sử P1 bị khóa. Nếu trả nguồn, phải có xác nhận R1 nhận lại; “đã yêu cầu trả” không làm hàng xuất hiện trong R1.

BS-97 chỉ đóng khi sáu chiếc có kết quả được chấp nhận và liên kết rõ: nhận đích thay thế, nhận lại nguồn hoặc chuyển cho nhiệm vụ kế tiếp đã có người nhận. Nếu chưa đủ bằng chứng, tiếp tục giữ phần còn mở và người chịu trách nhiệm, không ghi một khoản hao hụt tự động để cân bảng.

## 7. Nối bổ sung với giao một phần, POD và COD mà không cộng nhầm

Bổ sung nội bộ không phát sinh COD. Trong phần tiếp diễn độc lập về giao khách của ví dụ, 42 chiếc đã xuất được đóng thành KA1/12 chiếc và KA2/12 chiếc cho đơn DA, cùng KB1/18 chiếc cho đơn DB. Vận đơn VDA tham chiếu KA1/KA2, VDB tham chiếu KB1. Các thùng T1–T6 trước đó là vật chứa bổ sung, không tự được tái dùng danh tính như các kiện giao này.

Chính sách giả định: DA có COD 240.000 đồng, phân bổ KA1 120.000 và KA2 120.000; DB có COD 180.000. Người nhận được phép nhận riêng từng kiện. Kết quả tại mốc đối soát:

| Kết quả | Hàng và bằng chứng | Tiền được ghi nhận |
|---|---|---:|
| LG-A1 | KA1 giao thành công có POD; KA2 chưa giao trong phạm vi lần này | 120.000 đồng thực thu |
| LG-B1 | KB1 giao thành công có POD riêng | 180.000 đồng thực thu |
| Gửi lại kết quả KA1 | Cùng sự kiện và khoản thu, không phải lần giao mới | 0 đồng tăng thêm |
| Nộp tiền | Quỹ xác nhận thực nhận 290.000 đồng từ các khoản trên | Chênh nộp thiếu 10.000 đồng |

Tổng dòng thu thô có thể hiện 420.000 vì khoản KA1 bị gửi lại; sau nhận diện bản trùng, **thực thu hợp lệ là 300.000**, không phải 420.000. COD kế hoạch của KA2 là 120.000 chưa được thu, nên chưa phải tiền thiếu nộp. Chênh 10.000 thuộc đối chiếu **300.000 thực thu − 290.000 quỹ nhận**, không phải lý do sửa số đã bổ sung hoặc xóa POD.

VDA có kết quả giao một phần; VDB giao xong theo bằng chứng. BS-97 vẫn là nhiệm vụ bổ sung 36 đã khép, các dòng lấy 42 đã hoàn tất ở khâu kho; bốn trạng thái này có thể khác nhau mà vẫn nhất quán. Nếu KA2 hoàn về sau đó, kho nhận hàng hoàn bằng nghiệp vụ riêng và xác định điều kiện trước cấp dùng. Không hồi tố rằng 12 chiếc đó chưa từng rời P1.

## 8. Quy tắc nghiệm thu và xử lý sự kiện

Các quy tắc dưới đây dùng được để trao đổi với kho và đội triển khai. Chúng là yêu cầu hành vi, không yêu cầu người học viết hệ thống hoặc cấu hình một phần mềm cụ thể.

| Mã | Điều kiện thử | Kết quả phải quan sát được |
|---|---|---|
| BS-01 | Hai tác nhân đề nghị bổ sung cho cùng thiếu hụt 35 chiếc và cùng nguồn | Chỉ lượng được duyệt được dành; đề nghị sau thấy phạm vi đã được bao phủ, không hứa thêm 36 |
| BS-02 | Nguồn L10 có 48 nhưng 12 chặn/12 dành đơn khác | Không cấp vượt 24 từ phần nguồn phù hợp; có lý do nếu phải chọn L11 hoặc chờ |
| BS-03 | Đích 18 thực giữ/15 đủ điều kiện, sức chứa 60 | Kiểm sức chứa trên 18, không chỉ 15; chỗ đang dành khác cũng được tính |
| BS-04 | Người M chỉ xác nhận lấy 30 trong kế hoạch 36 | Chỉ 30 chuyển vào đang di chuyển, sáu chưa lấy còn gắn nhiệm vụ/người xử lý |
| BS-05 | Đích nhận 30 trong 36 đã lấy | Tăng 30 tại đúng lô/phân ô; giữ sáu đang di chuyển, không đóng nhiệm vụ |
| BS-06 | Gửi lại cùng xác nhận nhận 30 nhiều lần | Một kết quả lượng; có lịch sử tiếp nhận bản gửi lại nhưng tồn không tăng |
| BS-07 | Sự kiện nguồn 08:15 tới sau xác nhận đích | Đối chiếu quan hệ và bằng chứng; không thực hiện lại hoặc hạ trạng thái theo thứ tự đến |
| BS-08 | Hàng được đặt tới đích nhưng còn chặn chất lượng | Có thể ghi nhận giữ nếu đủ căn cứ, nhưng không tự cho phép lấy |
| BS-09 | Cho lấy 42 khi P1 có 45 đủ điều kiện | Lấy đúng nguồn danh tính, không cộng mười đã giữ cho DA thêm vào nhu cầu 42 |
| BS-10 | Đích bị khóa khi sáu chiếc còn trên đường | Có người giữ, quyết định tạm và phương án được duyệt; không tự chọn đích khác |
| BS-11 | Sửa một xác nhận nhận đích sai lô sau khi phần hàng đã được lấy | Giữ bản gốc, căn cứ sửa, người duyệt và rà ảnh hưởng tới phần đã lấy/đóng/xuất; không chỉ đổi một ô tồn |
| BS-12 | POD hoặc bảng kê COD của kiện xuất đến muộn | Cập nhật đúng luồng giao/tiền, không tạo lại BS-97 hoặc cộng trả tồn kho |

Nhật ký cần phân biệt thời điểm sự việc, thời điểm nguồn gửi, thời điểm hệ thống tiếp nhận và thời điểm người có thẩm quyền chấp nhận căn cứ. Trong một hệ thống theo chuẩn GS1 EPCIS, `eventTime` và `recordTime` có ý nghĩa khác nhau; tài liệu [GS1 EPCIS Standard](https://ref.gs1.org/standards/epcis/2.0.1/) giúp tra cứu khái niệm sự kiện. Quy tắc ưu tiên, quyền duyệt và cách đóng BS-97 trong bài vẫn là quyết định nghiệp vụ giả định, không được gán thành yêu cầu do GS1 ban hành.

Mất kết nối không tự kết thúc quyền thực hiện và không chứng minh hàng chưa di chuyển. Khi cần chuyển người hoặc hủy phần còn lại, phải xác minh công việc thực tế, khóa đúng phạm vi theo quy trình và có đầu nhận trách nhiệm; không cấp cùng T6 cho người mới chỉ vì M chưa đồng bộ.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Thấy còn 96 tại dự trữ nên cho lấy ngay 42 ở ô lấy | Người lấy đi tới ô không đủ hàng, công việc dở và khó phân biệt thiếu thật với chưa bổ sung | Tách nguồn ở từng vị trí; chỉ cấp lấy theo lượng tại đích được xác nhận hoặc quy tắc lấy trực tiếp riêng |
| Cộng nhu cầu đã giữ cho cùng đơn thêm lần nữa | Tạo thêm nhiệm vụ, chiếm nguồn và chỗ đích vượt nhu cầu | Chốt tập nghĩa vụ và lượng còn phải lấy; giữ quan hệ phạm vi đã bao phủ |
| Trừ hàng chặn khỏi cả kiểm sức chứa | Đích được lập kế hoạch quá đầy dù hàng chặn vẫn nằm đó | Dùng đúng lượng vật lý cho sức chứa và đúng lượng đủ điều kiện cho phục vụ đơn |
| Đích quét khay thì mặc định nhận toàn bộ thành phần | Hàng thiếu trong khay bị ghi đã nhận đủ, người giữ phần thiếu biến mất | Xác định mức kiểm/phiên bản thành phần; nhận từng phần hoặc mở ngoại lệ theo bằng chứng |
| Nhận nhiệm vụ được coi là hàng đã rời nguồn | Nguồn mất lượng dù vật thể còn đó; dễ giao trùng cho nhân viên khác | Chỉ chuyển lượng theo xác nhận thực lấy đúng phạm vi; giữ riêng trạng thái công việc |
| Gửi lại bản nhận đích làm tăng lượng | Nguồn–đích không cân, lấy hoặc xuất hàng không có thật | Phân biệt định danh bản gửi, sự kiện và kết quả nghiệp vụ; một sự việc chỉ có một hiệu lực lượng |
| Hủy nhiệm vụ đang đi rồi tạo nhiệm vụ mới đầy đủ | Hai người cùng được quyền lấy, hoặc phần đã di chuyển bị bỏ khỏi theo dõi | Chốt lượng chưa làm/đang giữ/đã nhận và bằng chứng dừng; giao tiếp đúng phần còn lại |
| Coi giao thành công hoặc COD khớp là bằng chứng di chuyển nội bộ đúng | Sai lô, sai chủ hoặc lượng chặn được hợp thức hóa bởi kết quả không cùng phạm vi | Đối chiếu riêng bổ sung, lấy, xuất, POD và thu/nộp; chỉ liên kết bằng định danh, không thay thế căn cứ |

## Bài thực hành

Bốn bài dưới đây là các tình huống độc lập, tăng dần từ tính lượng tới thiết kế phương án có ràng buộc. Không cộng số hàng hoặc tiền của chúng vào ví dụ BS-97.

### Bài 1 — Tính lượng bổ sung và kiểm khả năng nhận

Ô P2 có 14 chiếc, trong đó hai chiếc bị chặn. Nhu cầu còn phải lấy là 25 chiếc, đã bao gồm bảy chiếc đang giữ cho chính các dòng này. Mục tiêu đệm sau lấy năm chiếc. Nguồn phù hợp còn 30 chiếc chưa dành; chỉ lấy nguyên hộp sáu chiếc. Sức chứa vật lý P2 là 36 chiếc, chưa có nhiệm vụ đến khác.

Lập phiếu đề xuất gồm lượng thiếu trước làm tròn, lượng đề nghị, kiểm nguồn, kiểm sức chứa và đệm dự kiến. Nêu có được tạo thêm một nhiệm vụ cùng lượng khi tác nhân thứ hai thấy nhu cầu vẫn 25 trước lúc đích nhận không.

### Bài 2 — Thiếu một hộp tại lần nhận đích

Nhiệm vụ BS-202 chuyển 24 chiếc, bốn hộp sáu chiếc, từ R2 sang P3. Đầu kỳ R2 có 54, P3 có sáu; chưa có luồng lấy/xuất khác. Nguồn xác nhận M lấy cả 24. Đích nhận ba hộp/18 chiếc; M xác nhận còn giữ hộp thứ tư trên xe nội bộ. Thiết bị gửi lại cùng bản nhận 18 hai lần. Mất mạng, nhưng không có bằng chứng thất lạc.

Lập bảng lượng tại R2, P3, đang di chuyển và tổng sau xử lý các bản tin. Xác định ai giữ phần còn lại và điều kiện đóng BS-202. Nếu P3 hết chỗ, nêu các cổng quyết định trước khi đưa hộp thứ tư tới P4.

### Bài 3 — Căn cứ nhận đích sai lô sau khi đã xuất một phần

BS-303 được duyệt chuyển 12 chiếc lô L5 của chủ A. Người nhận nhập nhầm xác nhận 12 chiếc vào L6. Sau đó tám chiếc đã được lấy, đóng thành K31 và bàn giao ra chặng vận chuyển; bốn chiếc vẫn nằm tại đích. Tài liệu nguồn và ảnh nhận đủ căn cứ cho thấy thực tế cả 12 đều là L5, nhưng phần hàng còn lại vẫn phải kiểm đối chiếu theo quy trình trước khi sửa.

K31 có COD 160.000 đồng; POD và khoản thu hợp lệ bị gửi lại một lần. Quỹ xác nhận nhận 150.000 đồng, chưa có khoản nộp bổ sung.

Lập danh sách quyết định và hồ sơ cần có để sửa sai lô mà không tạo hàng mới hoặc coi hàng đã xuất vẫn còn tại ô lấy. Đồng thời lập bảng COD dự kiến, dòng thu thô, thực thu hợp lệ và chênh nộp. Giải thích tại sao POD không thay thế căn cứ sửa BS-303.

### Bài 4 — Thiết kế bổ sung hai đợt khi chỗ trống không đủ lượng mục tiêu

Lúc 10:00, ô P6 có mười chiếc, trong đó hai chiếc chặn. Sức chứa vật lý là 24 chiếc. Nhu cầu chưa lấy D6 là 20 chiếc trước 11:00, đệm mục tiêu sau lấy là bốn chiếc. BS-401 đã rời một nguồn khác: N đang giữ sáu chiếc đủ điều kiện, đích P6 đã dành chỗ và lượng này được xác nhận sẽ đến trước 11:00 để phục vụ D6. Không có lượng đến nào khác và không có luồng xuất ngoài D6.

R6 có 36 chiếc cùng chủ, sản phẩm và lô phù hợp; sáu bị chặn, 12 dành cho đơn khác, 18 còn đủ điều kiện. R6 chỉ cho lấy nguyên hộp sáu chiếc; P6 được kiểm nhận từng phần theo số thực đủ căn cứ. Không được chuyển hàng chặn, mượn phần đã dành hoặc vượt sức chứa. Kho cho phép bổ sung theo hai đợt; quản lý có quyền duyệt thiếu đệm tạm thời nhưng không được bỏ điều kiện nguồn/đích. Cả đợt đầu và BS-401 đều có thể đến trước hạn; đợt sau chỉ được duyệt khi đã xác nhận lấy xong D6 và kiểm lại chỗ. Khi đó nguồn, nhu cầu và điều kiện khác giữ nguyên. Hàng đã lấy chuyển sang khu chờ xuất, chưa rời kho.

Lập sản phẩm gồm: (a) lượng thiếu sau tính BS-401, lượng làm tròn và giới hạn đích; (b) phương án hợp lệ phục vụ D6 trước hạn rồi khôi phục đệm, nêu chấp thuận cần có; (c) bảng lượng R6/P6/đang di chuyển/khu chờ xuất tại đầu kỳ, sau xuất đợt đầu, sau nhận cả hai lượng đến, sau lấy D6 và sau nhận đợt cuối; (d) bốn tiêu chí Given–When–Then bao phủ sức chứa, chống tạo trùng, nhận từng phần và điều kiện mở đợt sau. Chỉ dùng phương án đã đủ xác nhận để tính lượng được lấy, không coi lời hứa đến là hàng đã có tại P6.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1.** Đích có 12 chiếc đủ điều kiện, nên thiếu mục tiêu là 25+5−12=18 chiếc, tương ứng ba hộp. Nguồn 30 đủ cấp 18; đích sau nhận có 14+18=32, không vượt 36. Đệm đủ điều kiện sau lấy là 12+18−25=5. Bảy chiếc giữ cho chính nhu cầu không được cộng thêm vào 25. Khi nhiệm vụ đầu đã được duyệt/dành nguồn và chỗ cho cùng phạm vi, tác nhân sau phải đối chiếu phần đã bao phủ, không tạo một lời hứa 18 thứ hai chỉ vì đích chưa nhận.

**Bài 2.** R2 còn 30, P3 có 24 và M còn giữ sáu đang di chuyển; tổng 60 như đầu kỳ 54+6. Gửi lại bản nhận không tăng P3. BS-202 chưa đóng; hộp thứ tư cần được đích hoặc nguồn/đích thay thế chấp nhận có căn cứ. Đưa sang P4 đòi kiểm danh tính/đơn vị/điều kiện/sức chứa, người duyệt thay đích, hiệu lực chỉ dẫn và xác nhận thực nhận; không sửa lịch sử rằng P3 đã nhận đủ.

| Mốc | R2 | P3 | M giữ đang di chuyển | Tổng |
|---|---:|---:|---:|---:|
| Đầu kỳ | 54 | 6 | 0 | 60 |
| Nguồn xác nhận lấy 24 | 30 | 6 | 24 | 60 |
| Đích nhận 18 và xử lý xong các bản gửi lại | 30 | 24 | 6 | 60 |

**Bài 3.** Giữ xác nhận gốc sai L6, mở hồ sơ hiệu chỉnh có phạm vi 12 chiếc và bằng chứng L5; tách bốn còn ở đích với tám đã xuất. Người có quyền kiểm/duyệt điều chỉnh danh tính và các bản dẫn xuất: dòng lấy, nội dung K31, chứng từ bàn giao, thông tin cho bên nhận tiếp theo nếu cần. Không cộng thêm 12 L5 mà vẫn giữ 12 L6 hoặc sửa vị trí để tám đã xuất xuất hiện lại. Theo dõi việc cập nhật liên quan và phần chưa xác minh tới khi có người nhận xử lý.

COD dự kiến của K31 là 160.000; dòng thu thô 320.000 vì cùng khoản gửi lại; thực thu hợp lệ 160.000; quỹ thực nhận 150.000; chênh thiếu nộp 10.000. POD chứng minh kết quả giao đúng phạm vi nếu hợp lệ, không chứng minh lần nhận nội bộ đã ghi đúng lô, và không tự xác nhận tiền đã nộp đủ. Sửa lô không được xóa khoản thu hoặc chỉnh tiền để làm khớp.

| Chỉ tiêu COD của K31 | Số tiền (đồng) | Căn cứ đối chiếu |
|---|---:|---|
| Dự kiến phải thu | 160.000 | Nghĩa vụ theo K31 |
| Tổng dòng thu thô | 320.000 | Khoản 160.000 xuất hiện hai lần |
| Thực thu hợp lệ | 160.000 | Một khoản thu sau loại bản gửi lại |
| Quỹ thực nhận | 150.000 | Xác nhận nộp tiền, chưa có bổ sung |
| Thiếu nộp | 10.000 | 160.000 hợp lệ trừ 150.000 quỹ nhận |

**Bài 4.** P6 đủ điều kiện tám chiếc; lượng thiếu có tính BS-401 là 20+4−8−6=10 chiếc, làm tròn nguyên hộp thành 12. Nhưng chỗ trống chưa cam kết chỉ là 24−10−6=8, nên một nhiệm vụ mới 12 chiếc không hợp lệ. Chỉ có thể dành thêm một hộp/sáu chiếc trước khi giải phóng chỗ. R6 đủ cấp sáu từ phần 18 phù hợp, không lấy phần chặn hoặc đã dành.

Phương án: quản lý duyệt đệm tạm bằng không sau khi phục vụ D6, tạo BS-402 cấp sáu chiếc và giữ yêu cầu bù đệm còn mở. Khi BS-401 và BS-402 đều được đích chấp nhận, P6 có 22 thực giữ/20 đủ điều kiện; phát hành lấy đúng 20 cho D6 trước 11:00. Sau xác nhận lấy, P6 còn hai chiếc chặn; kiểm lại nguồn và chỗ, duyệt BS-403 cấp sáu để khôi phục đệm. Đệm thực tế sáu, cao hơn mục tiêu bốn do nguyên hộp. Không tạo sẵn BS-403 như một nhiệm vụ đã giữ chỗ khi chỗ đó chưa được giải phóng; chỉ giữ nhu cầu bù và điều kiện kích hoạt. Nếu thiếu xác nhận nhận đích hoặc không còn chắc kịp hạn, phải báo người có quyền quyết định, không ghi lấy đủ theo kế hoạch.

| Mốc của phương án | R6 | P6 | Đang di chuyển tới P6 | Khu chờ xuất D6 | Tổng phạm vi theo dõi |
|---|---:|---:|---:|---:|---:|
| Đầu kỳ, BS-401 đã rời nguồn khác | 36 | 10 | 6 | 0 | 52 |
| BS-402 đã xuất nguồn sáu | 30 | 10 | 12 | 0 | 52 |
| Nhận đủ BS-401 và BS-402 | 30 | 22 | 0 | 0 | 52 |
| Lấy đủ D6 | 30 | 2 | 0 | 20 | 52 |
| BS-403 xuất sáu rồi đích nhận đủ | 24 | 8 | 0 | 20 | 52 |

Phạm vi bảng bắt đầu sau khi BS-401 rời nguồn khác, nên chỉ gồm sáu chiếc đang đi từ nguồn đó, không cộng lại toàn bộ tồn của nguồn đó. Tại dòng cuối P6 có hai chặn và sáu đủ điều kiện; 12 chiếc dành cho đơn khác cùng sáu chặn ở R6 vẫn được giữ nguyên. Bảng cân vì bổ sung chỉ đổi nơi giữ, còn lấy D6 mới chuyển 20 sang khu chờ xuất.

Bốn tiêu chí nghiệm thu mẫu:

1. **Given** P6 thực giữ mười, đã dành chỗ cho BS-401/sáu và sức chứa 24; **When** đề nghị BS-402/12; **Then** không duyệt lượng 12, chỉ đề xuất sáu hoặc phương án chờ được duyệt. Lý do: lượng chiếm và đã hứa sẽ thành 28, vượt 24.
2. **Given** BS-402/sáu đã bao phủ phần tương ứng của D6; **When** tín hiệu nhu cầu D6 được gửi lại; **Then** đối chiếu lượng đã bao phủ, không sinh thêm một lệnh sáu cùng nghĩa vụ. Lý do: chưa nhận không có nghĩa chưa có nhiệm vụ.
3. **Given** BS-401 đã nhận đủ nhưng BS-402 mới nhận ba trong sáu, người M giữ ba còn lại; **When** đánh giá phát hành lấy toàn D6; **Then** chỉ có 17 chiếc đủ điều kiện tại P6, giữ ba đang đi với M, không ghi đã lấy đủ 20 hay đóng BS-402. Lý do: nguyên hộp ở nguồn không thay thế kiểm nhận thực tế từng phần tại đích.
4. **Given** chưa có bằng chứng lấy D6; **When** đề nghị duyệt BS-403 để khôi phục đệm; **Then** giữ yêu cầu chờ, chưa dành chỗ hoặc cho xuất nguồn. Chỉ sau xác nhận P6 còn hai và kiểm lại nguồn/chỗ mới duyệt sáu. Lý do: giải phóng chỗ phải dựa vào thực hiện, không dựa vào giờ kế hoạch.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hàng bị chặn có thể không phục vụ được đơn nhưng vẫn phải tính khi kiểm sức chứa ô lấy?
2. Nhiệm vụ đã dành nguồn và chỗ đích có phải là bằng chứng hàng đã có thể lấy tại đích không? Tác dụng thực sự của việc dành là gì?
3. Có thể đóng nhiệm vụ chỉ vì toàn bộ dòng đơn liên quan đã được lấy đủ không? Điều kiện nào của chính nhiệm vụ còn phải kiểm?
4. Khác biệt giữa một bản tin gửi lại và một lần nhận đích mới là gì? Chỉ so cùng sản phẩm và cùng lượng có đủ để kết luận trùng không?
5. Vì sao phải lưu cả thời điểm sự việc và thời điểm tiếp nhận, thay vì coi bản tin đến cuối cùng luôn là trạng thái đúng nhất?
6. POD hợp lệ và bảng kê COD khớp có cho phép bỏ qua hồ sơ sai lô của nhiệm vụ bổ sung không? Cần nối các hồ sơ ra sao?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. Điều kiện sử dụng và mức chiếm chỗ là hai thuộc tính khác nhau. Hàng chặn chưa được lấy nhưng còn nằm vật lý ở ô; bỏ nó khỏi kiểm sức chứa sẽ cho phép đưa quá đầy. Chỉ loại khỏi lượng chiếm khi có căn cứ hàng đã rời phạm vi hoặc cấu hình sức chứa thay đổi hợp lệ.
2. Không. Dành nguồn/chỗ ngăn lời hứa cạnh tranh và giúp tính phần nhu cầu đã được bao phủ; quyền cấp lấy chỉ xuất hiện khi đích đã kiểm nhận và hàng thỏa điều kiện sử dụng. Bằng không, một kế hoạch trễ có thể biến thành hàng sẵn có không thật.
3. Không. Dòng đơn có thể được phục vụ bằng lượng cũ hoặc nguồn khác trong khi nhiệm vụ vẫn còn hàng trên đường. Phải đối chiếu phần đã nhận, chưa lấy, đang đi, trả nguồn hoặc ngoại lệ được kết luận; mỗi phần còn mở cần bằng chứng và người giữ/trách nhiệm rõ ràng.
4. Bản gửi lại đại diện cùng sự việc đã có hiệu lực, còn lần nhận mới là một lần bàn giao thực sự khác. Cần định danh sự kiện, nhiệm vụ, vật chứa/thành phần, phần lượng và bằng chứng hai đầu; chỉ trùng sản phẩm/lượng có thể là hai hộp hợp lệ khác nhau, nên không đủ để gộp.
5. Mất mạng có thể làm sự kiện rời nguồn cũ tới sau sự kiện nhận đích. Hai mốc giúp dựng đúng chuỗi thực tế và phát hiện điều cần xác minh; không tự lặp hiệu lực trừ nguồn hoặc đưa nhiệm vụ đã nhận về trạng thái chờ theo thứ tự bản tin đến.
6. Không. POD nói về kết quả giao đúng phạm vi; bảng kê nói về thu/nộp, không xác nhận đúng lô ở lần bổ sung. Nối hồ sơ sai lô tới nhiệm vụ, lần nhận, dòng lấy, thành phần kiện, chứng từ bàn giao và kết quả giao/tiền liên quan; sửa theo căn cứ và thẩm quyền, giữ lịch sử mà không tạo lại tồn hoặc xóa khoản thu.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ tập dòng nhu cầu còn phải lấy, đệm, hạn cần xong và lượng đã được nhiệm vụ đang mở bao phủ; thử hai tín hiệu cùng một thiếu hụt mà không tạo lời hứa trùng.
- [ ] Tính riêng thực giữ, phần chặn, phần đã dành cho chính nhu cầu và phần dành cho nghĩa vụ khác; kiểm phép tính không cộng nhu cầu hai lần.
- [ ] Đối chiếu nguồn theo kho, chủ, sản phẩm, lô và đơn vị; thử nguồn còn hàng nhưng toàn bộ phần phù hợp đã bị chặn hoặc dành hết.
- [ ] Kiểm quy cách nguyên thùng/lấy lẻ cùng sức chứa vật lý và chỗ đã dành; từ chối phương án làm tròn vượt chỗ dù nguồn còn đủ.
- [ ] Xác nhận rời nguồn bằng đúng lượng thực lấy và người giữ; thử chỉ lấy một phần mà phần chưa lấy không bị ghi đang di chuyển.
- [ ] Xác nhận nhận đích theo đúng vị trí, lô và lượng; thử nhận một phần mà phần còn trên đường vẫn có người chịu trách nhiệm.
- [ ] Gửi lại cùng sự kiện nhận nhiều lần và xác minh chỉ một hiệu lực lượng; thử hai lần nhận thật cùng lượng để không gộp nhầm.
- [ ] Đưa sự kiện nguồn tới muộn sau nhận đích, lưu được các mốc và căn cứ mà không trừ nguồn lần hai hoặc hạ trạng thái sai.
- [ ] Thử mất mạng, đích bị khóa và đổi người giữ; chỉ đổi đích/hủy phần còn lại khi có quyết định đúng quyền cùng xác nhận bàn giao thực tế.
- [ ] Chỉ đóng nhiệm vụ khi mọi phần lượng có kết quả có căn cứ; kiểm hàng chặn và phần dành cho đơn khác không được tự giải phóng theo trạng thái đóng.
- [ ] Sửa sai lô sau lấy/xuất mà giữ được bản gốc và ảnh hưởng tới kiện/chứng từ; tách riêng POD, hàng hoàn, thực thu và tiền quỹ nhận.

## 9. Ghi nhớ khi chốt yêu cầu bổ sung

Một luồng bổ sung tốt duy trì được ba phép đối chiếu: **nhu cầu nào được bao phủ**, **hàng đang nằm ở đâu và do ai giữ**, **đích được quyền cấp dùng bao nhiêu**. Lượng kế hoạch, chỗ đã dành và hàng thực nhận có liên hệ nhưng không được đồng nhất.

Hãy truy từ phần còn thiếu của đơn tới nhiệm vụ, nguồn, đơn vị chứa, lần nhận đích rồi đến dòng lấy và kiện xuất. Khi nhận tách, mất mạng hoặc sửa sai, giữ phần còn mở cùng người chịu trách nhiệm và bằng chứng cần có. Không để một nhãn “xong” đóng luôn các luồng khác như giao khách, nhận hoàn và đối soát COD.

## Tài liệu tham khảo

1. [Microsoft Learn — Replenishment overview](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/replenishment): tra cứu các cách phát sinh công việc bổ sung theo ngưỡng và nhu cầu; giúp phân biệt tín hiệu duy trì ô lấy với thiếu hụt phục vụ đợt xuất. Không coi cấu hình sản phẩm là chính sách mặc định cho mọi kho.
2. [Oracle Warehouse Management — Manage Movement Requests](https://docs.oracle.com/en/cloud/saas/warehouse-management/26b/owmol/manage-movement-requests.html): tham khảo yêu cầu di chuyển nội bộ theo phạm vi hàng, lượng và đích, cùng việc theo dõi thực hiện. Hồ sơ BS-97 trong bài là mô hình phân tích riêng.
3. [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/2.0.1/): đối chiếu cách diễn đạt sự kiện, đối tượng, bối cảnh và các mốc thời gian khi giữ nhật ký di chuyển; không dùng chuẩn sự kiện để tự suy quyền cấp dùng, chính sách COD hoặc trách nhiệm pháp lý.
