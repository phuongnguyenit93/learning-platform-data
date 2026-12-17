# Các bên tham gia và đường đi của khoản chuyển tiền

Chuyển tiền liên ngân hàng là giao dịch trong đó ngân hàng phục vụ người chuyển gửi chỉ thị thanh toán qua một hệ thống thanh toán hoặc ngân hàng trung gian đến ngân hàng phục vụ người nhận. Để khoản tiền đến đúng người thụ hưởng, nhiều bên phải phối hợp: khách hàng trả tiền, ngân hàng gửi, đơn vị vận hành hệ thống thanh toán/clearing, ngân hàng nhận, ngân hàng quyết toán và đôi khi có ngân hàng đại lý hoặc ngân hàng trung gian.

Khi phân tích đường đi của tiền, cần tách ba luồng có liên quan nhưng không đồng nhất: **luồng chỉ thị** do khách hàng tạo và phê duyệt; **luồng thông điệp thanh toán** được các ngân hàng gửi, nhận và xác nhận; **luồng tiền quyết toán** giữa các ngân hàng. Một thông điệp được gửi thành công chưa chắc người nhận đã được ghi Có; một lệnh được ngân hàng gửi đi chưa chắc đã quyết toán; và một khoản giữ tiền trên tài khoản người gửi chưa phải là bút toán thanh toán cuối cùng.

Bài học tập trung vào vai trò của từng bên, các chặng xử lý trong nước và xuyên biên giới, thời điểm ghi Nợ/ghi Có, cơ chế clearing và settlement, cùng cách xử lý giao dịch bị từ chối hoặc chưa rõ kết quả. Tên hệ thống, thời hạn xử lý, thời điểm quyết toán và tính chung cuộc phụ thuộc vào sơ đồ thanh toán, đồng tiền, quốc gia, hợp đồng và quy định của từng hệ thống.

## 1. Các bên tham gia trong một khoản chuyển tiền

### 1.1. Khách hàng chuyển tiền (người trả tiền)

Người trả tiền là cá nhân hoặc tổ chức sở hữu tài khoản nguồn hoặc có quyền hợp pháp yêu cầu ngân hàng thực hiện thanh toán. Khách hàng cung cấp thông tin người nhận, số tiền, đồng tiền, nội dung, phí và thời điểm mong muốn chuyển.

Với tài khoản tổ chức, người lập lệnh chưa chắc là người có quyền phê duyệt. Ngân hàng phải kiểm tra mandate, số chữ ký, hạn mức người lập/người duyệt và phương thức xác thực. Một lệnh chỉ được xem là chỉ thị hợp lệ khi đáp ứng điều kiện của tài khoản và kênh.

### 1.2. Ngân hàng gửi (ngân hàng khởi tạo lệnh)

Ngân hàng gửi duy trì tài khoản của người trả tiền và chịu trách nhiệm tiếp nhận, xác thực, kiểm tra điều kiện và gửi lệnh qua tuyến thanh toán phù hợp. Các kiểm tra thường gồm:

- Tài khoản nguồn đang hoạt động và được phép ghi Nợ cho loại giao dịch này.
- Người lập/người ký có quyền; lệnh đủ số chữ ký và hạn mức.
- Số dư khả dụng hoặc hạn mức tín dụng đủ cho tiền chuyển, phí và khoản phải thu.
- Thông tin người thụ hưởng, ngân hàng nhận, đồng tiền và mục đích thanh toán hợp lệ.
- Các kiểm soát tuân thủ, gian lận, danh sách hạn chế và quy định sản phẩm đã được đáp ứng.

Ngân hàng gửi cũng phải quản lý trạng thái lệnh, khoản giữ chỗ, bút toán Nợ, phí, thông điệp gửi đi, phản hồi và việc tra soát. Ngân hàng không được coi việc đã gửi thông điệp là bằng chứng duy nhất rằng tiền đã đến người nhận.

### 1.3. Hệ thống thanh toán, đơn vị chuyển mạch và đơn vị clearing

Hệ thống thanh toán cung cấp quy tắc và hạ tầng để định tuyến, tiếp nhận, kiểm tra, trao đổi thông điệp hoặc tính toán nghĩa vụ giữa các thành viên. Tùy mô hình, một đơn vị có thể thực hiện chuyển mạch và định tuyến; đơn vị khác có thể thực hiện clearing hoặc quản lý quyết toán.

- **Chuyển mạch/định tuyến:** xác định ngân hàng nhận và chuyển thông điệp đến đúng thành viên.
- **Clearing/bù trừ:** xác định nghĩa vụ phải trả/phải nhận giữa các ngân hàng, có thể theo từng giao dịch hoặc theo vị thế ròng.
- **Settlement/quyết toán:** chuyển giao giá trị thanh toán giữa các ngân hàng hoặc trên tài khoản quyết toán tại ngân hàng trung ương/đơn vị quyết toán.

Không phải mọi hệ thống đều có ba tổ chức riêng. Có hệ thống tích hợp nhiều chức năng; có hệ thống chỉ định tuyến thông điệp trong khi việc bù trừ và quyết toán diễn ra ở nơi khác. Khi lập sơ đồ nghiệp vụ, phải xác định đơn vị nào thực hiện từng chức năng thay vì gọi tất cả là “cổng thanh toán”.

### 1.4. Ngân hàng nhận (ngân hàng phục vụ người thụ hưởng)

Ngân hàng nhận nhận thông điệp chuyển tiền, xác minh thông tin tài khoản thụ hưởng và các điều kiện tiếp nhận. Ngân hàng có thể kiểm tra:

- Tài khoản người nhận có tồn tại, đang hoạt động và nhận được loại tiền/giao dịch đó không.
- Tên, số tài khoản, mã định danh hoặc thông tin người nhận có đáp ứng quy tắc kiểm tra không.
- Tài khoản có bị đóng, phong tỏa, hạn chế nhận tiền hoặc cần tra soát không.
- Giao dịch có vi phạm yêu cầu tuân thủ, hạn mức hoặc quy tắc của hệ thống không.

Khi đủ điều kiện, ngân hàng nhận ghi Có tài khoản người thụ hưởng theo quy tắc của tuyến thanh toán. Nếu không thể ghi Có, ngân hàng trả thông điệp từ chối hoặc khởi tạo quy trình hoàn trả/tra soát phù hợp.

### 1.5. Người thụ hưởng (người nhận tiền)

Người thụ hưởng là cá nhân hoặc tổ chức được chỉ định nhận tiền. Người nhận có thể nhận thông báo trước hoặc sau khi tài khoản được ghi Có, tùy kênh. Thông báo đến điện thoại không tự chứng minh số tiền đã được ghi sổ; sao kê hoặc xác nhận của ngân hàng nhận là bằng chứng về tác động lên tài khoản.

### 1.6. Ngân hàng trung gian/ngân hàng đại lý

Ngân hàng trung gian có thể tham gia khi ngân hàng gửi và ngân hàng nhận không có quan hệ thanh toán trực tiếp, đặc biệt trong chuyển tiền xuyên biên giới hoặc khi đồng tiền cần đi qua tài khoản đại lý. Ngân hàng trung gian chuyển tiếp thông điệp và/hoặc xử lý dòng tiền qua tài khoản nostro/vostro theo quan hệ đại lý.

Một tuyến có thể có nhiều ngân hàng trung gian. Mỗi chặng có thể phát sinh phí, kiểm tra tuân thủ, chuyển đổi ngoại tệ hoặc yêu cầu bổ sung thông tin. Số tiền người thụ hưởng nhận được có thể khác số tiền ngân hàng gửi khởi tạo nếu có phí trung gian hoặc quy tắc phân bổ phí.

### 1.7. Ngân hàng trung ương/đơn vị quyết toán

Trong một số hệ thống, nghĩa vụ giữa các ngân hàng được quyết toán trên tài khoản thanh toán của thành viên tại ngân hàng trung ương hoặc đơn vị được chỉ định. Đơn vị quyết toán ghi nhận việc chuyển giá trị giữa các thành viên theo mô hình RTGS hoặc quyết toán ròng. Đây là chặng liên ngân hàng; nó khác với bút toán ghi Có tài khoản người thụ hưởng tại ngân hàng nhận.

## 2. Ba luồng cần theo dõi riêng

| Luồng | Nội dung di chuyển | Bằng chứng chính | Câu hỏi cần trả lời |
|---|---|---|---|
| Chỉ thị khách hàng | Yêu cầu chuyển tiền, xác thực và phê duyệt | Lệnh chuyển, chữ ký/xác thực, mandate | Ai yêu cầu? Ai duyệt? Lệnh có hợp lệ không? |
| Thông điệp thanh toán | Dữ liệu lệnh đi qua ngân hàng gửi, hệ thống thanh toán, ngân hàng trung gian/nhận | Mã thông điệp, mã tham chiếu, trạng thái gửi/nhận/accept/reject | Ngân hàng nào đang xử lý? Thông điệp đã được nhận hay bị từ chối? |
| Tiền quyết toán | Giá trị được chuyển giữa các ngân hàng và ghi nhận vào tài khoản khách hàng | Bút toán clearing/settlement, tài khoản quyết toán, bút toán khách hàng | Nghĩa vụ liên ngân hàng đã được quyết toán chưa? Người nhận đã được ghi Có chưa? |

Ba luồng có thể hoàn tất ở các thời điểm khác nhau. Ví dụ, ngân hàng gửi đã ghi Nợ tài khoản khách hàng và gửi thông điệp; ngân hàng nhận đã nhận lệnh nhưng chưa ghi Có vì cần kiểm tra. Khi đó, người gửi có thể thấy tiền đã trừ trong khi người nhận chưa thấy tiền vào. Trạng thái này phải được giải thích là đang xử lý/đang chờ, không tự kết luận giao dịch thất bại.

## 3. Đường đi của khoản chuyển tiền trong nước

Một tuyến chuyển tiền trong nước điển hình có các chặng sau. Thứ tự ghi Nợ, giữ chỗ, clearing, settlement và ghi Có có thể thay đổi theo hệ thống thanh toán cụ thể.

### Chặng 1. Khách hàng lập và xác nhận lệnh

Khách hàng nhập tài khoản nguồn, ngân hàng nhận, tài khoản người thụ hưởng, số tiền, đồng tiền và nội dung. Với tài khoản doanh nghiệp, lệnh được chuyển qua các bước lập và phê duyệt theo mandate. Ngân hàng lưu mã yêu cầu gốc, thời điểm xác nhận, người lập/người duyệt và dữ liệu đã được khách hàng chấp thuận.

Nếu khách hàng gửi lại cùng một yêu cầu do không nhận được phản hồi, ngân hàng phải nhận diện mã yêu cầu gốc để không tạo thêm một lệnh chuyển tiền.

### Chặng 2. Ngân hàng gửi kiểm tra và dành tiền

Ngân hàng gửi kiểm tra tài khoản, quyền giao dịch, hạn mức, số dư khả dụng, phí và các kiểm soát liên quan. Tùy sản phẩm, ngân hàng có thể:

- Giữ chỗ số tiền chuyển và phí, làm giảm số dư khả dụng nhưng chưa ghi Nợ sổ cái.
- Ghi Nợ tài khoản khách hàng ngay khi chấp nhận lệnh.
- Chỉ ghi Nợ ở một mốc khác được quy định trong sản phẩm.

Hồ sơ phải cho biết đang dùng cách nào. Không được vừa giữ chỗ vừa tính cùng khoản tiền là một khoản ghi Nợ đang chờ độc lập, dẫn đến trừ hai lần số dư khả dụng.

### Chặng 3. Ngân hàng gửi chuyển thông điệp vào hệ thống thanh toán

Ngân hàng gửi tạo thông điệp thanh toán chứa thông tin người trả, người nhận, ngân hàng nhận, số tiền, đồng tiền, ngày giá trị và mã tham chiếu. Hệ thống chuyển mạch/định tuyến tiếp nhận và chuyển thông điệp đến ngân hàng nhận.

Phản hồi kỹ thuật “đã nhận thông điệp” chỉ xác nhận thông điệp đã tới một điểm trong tuyến. Nó chưa nhất thiết là xác nhận người nhận đã được ghi Có hoặc nghĩa vụ liên ngân hàng đã quyết toán.

### Chặng 4. Ngân hàng nhận kiểm tra và phản hồi

Ngân hàng nhận kiểm tra tài khoản thụ hưởng và các điều kiện tiếp nhận. Nếu hợp lệ, ngân hàng nhận chấp nhận lệnh và thực hiện ghi Có theo quy tắc hệ thống. Nếu không hợp lệ, ngân hàng gửi phản hồi từ chối hoặc yêu cầu xử lý ngoại lệ.

Thông tin từ chối cần có mã/lý do đủ để ngân hàng gửi giải thích cho khách hàng và quyết định giải phóng khoản giữ, hoàn tiền hoặc tra soát. Không được chỉ lưu trạng thái chung “failed” nếu chưa biết lệnh bị từ chối ở bước nào.

### Chặng 5. Clearing và settlement giữa các ngân hàng

Hệ thống thanh toán tính toán nghĩa vụ giữa ngân hàng gửi và ngân hàng nhận. Với thanh toán gộp tức thời, từng giao dịch có thể được quyết toán riêng. Với thanh toán ròng hoãn lại, hệ thống cộng các nghĩa vụ trong một chu kỳ rồi quyết toán số ròng phải trả/phải nhận của từng thành viên.

Nếu hệ thống sử dụng tài khoản tại ngân hàng trung ương/đơn vị quyết toán, tài khoản của ngân hàng gửi bị giảm và tài khoản ngân hàng nhận được tăng theo kết quả quyết toán. Thời điểm này là việc chuyển giá trị giữa các thành viên; nó không đồng nhất với thời điểm khách hàng được ghi Nợ hoặc ghi Có.

### Chặng 6. Hoàn tất và thông báo

Ngân hàng gửi cập nhật trạng thái lệnh dựa trên phản hồi có thẩm quyền của hệ thống thanh toán/ngân hàng nhận. Ngân hàng nhận cập nhật tài khoản người thụ hưởng và cung cấp thông báo/sao kê. Ngân hàng gửi cung cấp xác nhận cho người trả tiền.

Thông báo phải phân biệt đã tiếp nhận, đã chấp nhận, đang quyết toán, đã ghi Có người nhận, bị từ chối, hoàn trả hoặc chưa rõ kết quả. Không dùng “thành công” cho mọi trường hợp chỉ vì ngân hàng gửi đã nhận phản hồi kỹ thuật.

## 4. Sơ đồ tuyến chuyển tiền trong nước

```mermaid
flowchart LR
  A["Người trả tiền"] --> B["Ngân hàng gửi"]
  B --> C["Hệ thống thanh toán / chuyển mạch"]
  C --> D["Ngân hàng nhận"]
  D --> E["Người thụ hưởng"]
  C --> F["Clearing / tính nghĩa vụ"]
  F --> G["Đơn vị quyết toán"]
  G --> B
  G --> D
```

Sơ đồ thể hiện vai trò khái quát. Trong một số hệ thống, clearing và settlement tích hợp trong cùng hạ tầng; trong hệ thống khác, ngân hàng trung ương hoặc một đơn vị quyết toán độc lập xử lý phần quyết toán. Mũi tên từ đơn vị quyết toán tới hai ngân hàng biểu thị thay đổi vị thế/tài khoản quyết toán giữa thành viên, không phải một khoản chuyển tiền thứ hai của khách hàng.

## 5. Đường đi của chuyển tiền xuyên biên giới

Chuyển tiền xuyên biên giới thường có thêm ngân hàng đại lý/trung gian, khác biệt đồng tiền, lịch làm việc và quy tắc phí. Tuyến đơn giản có thể là:

1. Người trả tiền gửi chỉ thị tại ngân hàng khởi tạo.
2. Ngân hàng khởi tạo kiểm tra khách hàng, mục đích, thông tin người nhận, ngoại hối, tuân thủ và nguồn tiền.
3. Ngân hàng gửi chuyển thông điệp thanh toán qua mạng thông điệp phù hợp đến ngân hàng trung gian hoặc ngân hàng nhận.
4. Ngân hàng trung gian xử lý thông điệp và dòng tiền qua tài khoản đại lý tương ứng; có thể khấu trừ phí hoặc chuyển tiếp sang ngân hàng khác.
5. Ngân hàng nhận cuối cùng kiểm tra và ghi Có cho người thụ hưởng nếu đủ điều kiện.
6. Các ngân hàng đối chiếu thông điệp, tài khoản đại lý, phí, tỷ giá và trạng thái quyết toán.

### 5.1. Vai trò tài khoản nostro/vostro

Trong quan hệ ngân hàng đại lý, một ngân hàng có thể duy trì tài khoản bằng ngoại tệ tại ngân hàng khác:

- **Nostro:** tài khoản “của chúng tôi tại ngân hàng bạn”, nhìn từ ngân hàng sở hữu tài khoản.
- **Vostro:** tài khoản “của ngân hàng bạn tại chúng tôi”, nhìn từ ngân hàng đang giữ tài khoản.

Khi chuyển tiền qua đại lý, bút toán có thể làm giảm số dư nostro của ngân hàng gửi tại ngân hàng đại lý và tăng/giảm các khoản phải thu/phải trả tương ứng. Cần phân biệt số dư tài khoản đại lý của ngân hàng với số dư tiền gửi của khách hàng cuối cùng.

### 5.2. Mạng thông điệp không đồng nghĩa với dòng tiền

Mạng thông điệp như SWIFT truyền dữ liệu thanh toán và trạng thái giữa các tổ chức tham gia. Bản thân việc gửi một thông điệp không tự chuyển tiền và không chứng minh tài khoản người thụ hưởng đã được ghi Có. Việc chuyển giá trị được thực hiện qua tài khoản thanh toán/đại lý hoặc hệ thống quyết toán tương ứng.

Vì vậy, khi tra soát chuyển tiền quốc tế, phải kiểm tra cả tham chiếu thông điệp, các ngân hàng trung gian, bút toán tài khoản đại lý, phí và xác nhận ghi Có cuối cùng. Mã theo dõi như UETR chỉ được sử dụng khi tuyến thanh toán hỗ trợ và phải liên kết với mã lệnh gốc của ngân hàng.

### 5.3. Phí và ngoại tệ

Chuyển tiền xuyên biên giới có thể áp dụng cơ chế người gửi chịu phí, chia sẻ phí hoặc người nhận chịu phí (thường được mô tả là OUR, SHA, BEN tùy tuyến và quy tắc). Cần thể hiện rõ:

- Số tiền và đồng tiền khách hàng yêu cầu chuyển.
- Phí ngân hàng gửi và bên chịu phí.
- Phí ngân hàng trung gian/ngân hàng nhận nếu được khấu trừ trên tuyến.
- Tỷ giá, thời điểm quy đổi và đồng tiền ghi Có cho người nhận.
- Số tiền thực nhận và lý do chênh lệch so với số tiền khởi tạo.

Không cam kết số tiền người nhận sẽ bằng số tiền người gửi yêu cầu nếu tuyến có phí trung gian hoặc quy đổi ngoại tệ, trừ khi sản phẩm/điều khoản bảo đảm số tiền nhận.

## 6. Clearing và settlement: hai việc khác nhau

### 6.1. Clearing/bù trừ

Clearing xác định các nghĩa vụ thanh toán giữa các ngân hàng từ những lệnh hợp lệ đã được đưa vào hệ thống. Có thể thực hiện theo từng giao dịch hoặc cộng gộp thành vị thế ròng theo chu kỳ.

Ví dụ, trong một chu kỳ:

- Ngân hàng A phải trả Ngân hàng B 100 triệu đồng.
- Ngân hàng B phải trả Ngân hàng A 70 triệu đồng.

Nếu hệ thống áp dụng bù trừ song phương ròng, nghĩa vụ ròng của A là trả B 30 triệu đồng. Đây là cách xác định nghĩa vụ giữa hai ngân hàng, không có nghĩa một giao dịch khách hàng 100 triệu bị sửa thành 30 triệu. Từng lệnh khách hàng vẫn được theo dõi với số tiền gốc riêng.

### 6.2. Settlement/quyết toán

Settlement là việc thực hiện nghĩa vụ thanh toán đã được xác định. Với ví dụ trên, tài khoản quyết toán của A giảm 30 triệu và tài khoản của B tăng 30 triệu theo cơ chế của hệ thống. Nếu hệ thống dùng quyết toán gộp tức thời, từng lệnh có thể làm thay đổi tài khoản quyết toán riêng.

### 6.3. Tính chung cuộc và thời điểm ghi Có

Thời điểm giao dịch trở nên không thể hủy ngang hoặc có tính chung cuộc phụ thuộc quy tắc hệ thống và pháp luật áp dụng. Ngân hàng nhận có thể ghi Có người thụ hưởng sau khi nhận được xác nhận quyết toán, hoặc ghi Có sớm hơn theo mô hình chấp nhận rủi ro và cơ chế bảo đảm của hệ thống.

Ngân hàng phải quy định rõ trạng thái nào cho phép hiển thị “đã ghi Có”, “đã quyết toán” hoặc “đã hoàn tất”. Không suy luận rằng settlement luôn xảy ra trước credit hoặc credit luôn xảy ra sau settlement trong mọi hệ thống.

## 7. Tác động đến tài khoản khách hàng và bút toán

### 7.1. Ngân hàng gửi ghi Nợ tài khoản người trả tiền

Giả sử khách hàng chuyển 25.000.000 VND và chịu phí 5.000 VND. Khi ngân hàng gửi chấp nhận và ghi Nợ tài khoản, bút toán minh họa:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng | 25.005.000 | |
| Phải trả thanh toán liên ngân hàng/clearing | | 25.000.000 |
| Thu nhập phí dịch vụ | | 5.000 |

Nếu phí được thu riêng hoặc theo thời điểm khác, bút toán phí có thể tách riêng. Nếu ngân hàng chỉ giữ chỗ trước, số dư khả dụng giảm 25.005.000 VND nhưng số dư sổ cái chưa thay đổi cho đến khi hạch toán.

### 7.2. Ngân hàng gửi quyết toán nghĩa vụ

Khi nghĩa vụ 25.000.000 VND được quyết toán qua tài khoản tại đơn vị quyết toán, bút toán giản lược ở ngân hàng gửi có thể là:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả thanh toán liên ngân hàng/clearing | 25.000.000 | |
| Tài sản thanh toán tại ngân hàng trung ương/đơn vị quyết toán | | 25.000.000 |

Trong mô hình quyết toán ròng, bút toán tài khoản quyết toán có thể phản ánh tổng vị thế ròng của nhiều lệnh; hệ thống phụ trợ vẫn phải giữ phân bổ theo từng giao dịch khách hàng.

### 7.3. Ngân hàng nhận ghi Có tài khoản người thụ hưởng

Sau khi ngân hàng nhận đủ điều kiện ghi Có và nhận được giá trị thanh toán theo quy tắc, bút toán giản lược:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tài sản thanh toán tại ngân hàng trung ương/đơn vị quyết toán | 25.000.000 | |
| Tiền gửi khách hàng thụ hưởng | | 25.000.000 |

Nếu ngân hàng nhận ghi Có trước khi quyết toán cuối cùng theo mô hình được phép, có thể ghi nhận khoản phải thu clearing thay cho tài sản quyết toán ở bước đầu; khi settlement hoàn tất, tất toán khoản phải thu đó. Sơ đồ tài khoản cụ thể phụ thuộc hệ thống kế toán và mô hình thanh toán của ngân hàng.

### 7.4. Không nhầm bút toán khách hàng với bút toán liên ngân hàng

Ghi Nợ tài khoản người trả tiền, ghi Có tài khoản người thụ hưởng và chuyển tiền giữa tài khoản quyết toán của hai ngân hàng là các bút toán ở những sổ khác nhau. Chúng có thể phát sinh ở thời điểm khác nhau và phải liên kết bằng mã giao dịch/tham chiếu.

Không ghi Có người thụ hưởng chỉ vì ngân hàng gửi đã ghi Nợ người trả tiền. Cũng không ghi Nợ lại người trả tiền khi nhận phản hồi settlement nếu khoản ghi Nợ khách hàng đã được hạch toán trước đó. Settlement tất toán nghĩa vụ clearing giữa ngân hàng; nó không phải lệnh thu tiền thứ hai từ khách hàng.

## 8. Trạng thái của khoản chuyển tiền qua từng chặng

Tên trạng thái có thể khác giữa các hệ thống, nhưng nghiệp vụ cần phân biệt các mốc:

| Trạng thái khái quát | Ý nghĩa | Kiểm tra tiếp theo |
|---|---|---|
| Nháp/chờ xác nhận | Khách hàng chưa hoàn tất chỉ thị | Xác thực và phê duyệt |
| Đã xác nhận/đã tiếp nhận | Ngân hàng đã nhận yêu cầu | Kiểm tra tài khoản, quyền, hạn mức và số dư |
| Đã giữ tiền/chờ xử lý | Tiền đã được dành hoặc đã ghi Nợ theo mô hình | Kiểm tra trạng thái gửi thông điệp |
| Đã gửi hệ thống thanh toán | Ngân hàng gửi đã phát thông điệp | Xác nhận hệ thống/ ngân hàng nhận đã nhận |
| Đang clearing/settlement | Đang xác định hoặc thực hiện nghĩa vụ liên ngân hàng | Kiểm tra kết quả clearing và settlement |
| Ngân hàng nhận đã chấp nhận | Ngân hàng nhận chấp nhận xử lý | Xác nhận đã ghi Có hay còn điều kiện |
| Đã ghi Có người thụ hưởng | Tài khoản nhận đã được ghi Có | Lưu bút toán và xác nhận cuối |
| Bị từ chối | Một bên từ chối lệnh theo lý do cụ thể | Xác định đã ghi Nợ/giữ tiền chưa để hoàn/giải phóng |
| Hoàn trả/đang hoàn trả | Khoản tiền được gửi trả theo quy trình | Đối chiếu bút toán hoàn và trạng thái tài khoản nguồn |
| Chưa rõ kết quả | Không đủ phản hồi để kết luận | Tra cứu mã gốc, sổ cái, clearing và settlement |

Không gộp “đã gửi”, “đã nhận”, “đã chấp nhận”, “đã quyết toán” và “đã ghi Có” thành một trạng thái thành công. Mỗi mốc chứng minh một việc khác nhau và quyết định cách xử lý khi có sự cố.

## 9. Các trường hợp từ chối, hoàn trả và tra soát

### 9.1. Bị từ chối trước khi ngân hàng gửi ghi Nợ

Nếu lệnh không hợp lệ hoặc thiếu điều kiện trước khi ghi Nợ, ngân hàng từ chối. Nếu đã giữ chỗ, ngân hàng giải phóng đúng khoản giữ liên kết với lệnh. Số dư sổ cái không thay đổi nếu chưa có bút toán ghi Nợ.

### 9.2. Bị từ chối sau khi đã ghi Nợ

Nếu ngân hàng đã ghi Nợ nhưng lệnh bị từ chối ở hệ thống thanh toán hoặc ngân hàng nhận, cần xác định quy tắc hoàn tiền. Có thể ghi Có trả lại tài khoản khách hàng và giải phóng khoản giữ còn lại. Bút toán hoàn phải liên kết với lệnh gốc, có lý do và trạng thái từ chối; không xóa bút toán Nợ ban đầu.

### 9.3. Ngân hàng nhận không thể ghi Có

Nguyên nhân có thể là tài khoản đóng, sai thông tin, bị hạn chế nhận tiền hoặc không đáp ứng quy tắc tiếp nhận. Ngân hàng nhận gửi thông điệp từ chối/hoàn trả theo quy trình. Ngân hàng gửi cần xác định tiền đang ở clearing, tài khoản trung gian hay đã quay về trước khi ghi Có lại khách hàng.

### 9.4. Yêu cầu thu hồi (recall)

Yêu cầu thu hồi là đề nghị ngân hàng nhận hoặc bên liên quan dừng/hoàn trả giao dịch. Sau khi lệnh đã được chấp nhận hoặc quyết toán, ngân hàng gửi không thể mặc nhiên đơn phương xóa giao dịch. Kết quả phụ thuộc trạng thái, quy tắc hệ thống, sự đồng ý của bên nhận hoặc căn cứ pháp lý. Phí tra soát/thu hồi (nếu có) phải được thể hiện theo biểu phí và điều khoản.

### 9.5. Tra soát giao dịch chưa rõ kết quả

Nếu ngân hàng gửi timeout sau khi phát thông điệp, không thể kết luận lệnh thất bại. Cần truy vấn mã giao dịch gốc tại hệ thống thanh toán, kiểm tra phản hồi ngân hàng nhận, tài khoản clearing/settlement, bút toán Nợ và khoản giữ chỗ. Chỉ sau khi xác định lệnh chưa được thực hiện hoặc đã được hoàn trả mới xử lý lệnh mới hoặc giải phóng tiền.

## 10. Phân biệt gửi lại cùng lệnh với hai lệnh chuyển tiền hợp lệ

Đây là điểm kiểm soát quan trọng vì hai trường hợp có thể tạo ra các dòng thông điệp giống nhau nhưng tác động tài khoản khác nhau.

**Gửi lại cùng lệnh:** khách hàng chỉ đưa ra một chỉ thị và lần gửi lại sử dụng cùng mã yêu cầu/mã lệnh gốc. Ví dụ ứng dụng không nhận được phản hồi nên gửi lại yêu cầu cũ. Ngân hàng phải truy xuất trạng thái giao dịch gốc, trả lại kết quả hoặc tiếp tục xử lý cùng lệnh; không tạo lệnh thanh toán mới, không giữ tiền lần hai, không ghi Nợ lần hai và không thu phí lần hai.

**Hai lệnh hợp lệ:** khách hàng chủ động xác nhận hai chỉ thị độc lập, mỗi lệnh có mã riêng, bằng chứng xác thực/phê duyệt riêng và đáp ứng điều kiện số dư, hạn mức. Nếu cả hai được thực hiện, tài khoản có thể bị ghi Nợ hai lần và phát sinh hai khoản phí nếu biểu phí quy định thu theo từng lệnh. Cùng số tiền, cùng người nhận hoặc cùng nội dung không đủ để kết luận là gửi trùng.

| Dấu hiệu | Gửi lại cùng lệnh | Hai lệnh hợp lệ |
|---|---|---|
| Mã yêu cầu | Cùng mã gốc | Hai mã riêng |
| Chỉ thị khách hàng | Một chỉ thị được gửi lại | Hai lần xác nhận độc lập |
| Phê duyệt | Dựa trên hồ sơ của lệnh gốc; không tự tạo chỉ thị mới | Mỗi lệnh phải đáp ứng mandate riêng |
| Giữ chỗ | Một lần cho lệnh gốc | Mỗi lệnh có thể có khoản giữ riêng |
| Ghi Nợ khách hàng | Một lần nếu lệnh được thực hiện | Mỗi lệnh một lần |
| Phí | Một lần theo sự kiện gốc | Theo từng lệnh nếu điều khoản quy định |
| Đối soát | Tra cứu mã gốc và trạng thái gốc | Đối chiếu từng mã độc lập |

Khi timeout, tuyệt đối không tạo một mã giao dịch mới chỉ để thử lại. Cần truy vấn mã gốc và đối chiếu bút toán/giữ chỗ với trạng thái clearing. Nếu khách hàng thật sự muốn chuyển thêm một khoản nữa, phải tiếp nhận như chỉ thị mới và xác nhận rõ đó là giao dịch thứ hai.

## 11. Đối soát toàn tuyến

Đối soát chuyển tiền liên ngân hàng phải nối được hồ sơ từ ngân hàng gửi đến ngân hàng nhận và đơn vị quyết toán. Các lớp dữ liệu cần đối chiếu gồm:

1. **Lệnh khách hàng:** mã yêu cầu, tài khoản nguồn, người thụ hưởng, số tiền, đồng tiền, phí, người lập/người duyệt và thời điểm xác nhận.
2. **Sổ ngân hàng gửi:** bút toán Nợ khách hàng, phí, khoản giữ chỗ, tài khoản phải trả clearing và trạng thái hoàn/đảo.
3. **Hệ thống thanh toán:** mã thông điệp, mã tham chiếu, thời điểm gửi/nhận, trạng thái accept/reject, mã trả lời và thông tin định tuyến.
4. **Clearing:** số tiền từng lệnh, vị thế phải trả/phải nhận, chu kỳ bù trừ và mã lô.
5. **Settlement:** số tiền quyết toán, ngày giá trị, tài khoản quyết toán và xác nhận hoàn tất.
6. **Sổ ngân hàng nhận:** khoản phải thu clearing/tài sản quyết toán, bút toán ghi Có người thụ hưởng hoặc bút toán hoàn trả.
7. **Thông báo và sao kê:** nội dung khách hàng nhìn thấy phải phù hợp với trạng thái và bút toán thực tế.

Đối soát phải so cả số lượng và tổng giá trị theo từng ngân hàng, đồng tiền, ngày giá trị, chu kỳ clearing và trạng thái. Tổng giá trị có thể khớp dù một lệnh thiếu và một lệnh thừa cùng số tiền; số lượng có thể khớp nhưng một lệnh bị ghi sai tài khoản nhận. Cần đối chiếu theo mã tham chiếu gốc, không chỉ so tổng lô.

Các trường hợp cần đưa vào danh sách ngoại lệ:

- Ngân hàng gửi đã ghi Nợ nhưng không tìm thấy thông điệp ở hệ thống thanh toán.
- Hệ thống thanh toán đã chấp nhận nhưng ngân hàng nhận chưa phản hồi.
- Ngân hàng nhận báo đã ghi Có nhưng clearing/settlement chưa khớp.
- Settlement đã hoàn tất nhưng tài khoản người thụ hưởng chưa được ghi Có.
- Giao dịch bị từ chối/hoàn trả nhưng khoản giữ hoặc bút toán Nợ chưa được xử lý.
- Cùng mã lệnh có nhiều thông điệp gửi lại hoặc nhiều bút toán.
- Hai lệnh riêng bị nhận diện nhầm là một giao dịch trùng.

Mỗi ngoại lệ phải có mã giao dịch, số tiền, đồng tiền, chặng cuối cùng đã xác nhận, trạng thái hiện tại, đơn vị chịu trách nhiệm và thời hạn xử lý. Không tự đóng ngoại lệ chỉ vì đã quá thời gian chờ.

## 12. Yêu cầu khi tải cao

Trong giờ cao điểm, số lượng lệnh chuyển tiền có thể tăng mạnh và nhiều lệnh đi qua cùng một hệ thống thanh toán. Yêu cầu nghiệp vụ cần xác định:

- **Độ trễ đầu cuối:** đo từ lúc ngân hàng chấp nhận lệnh đến lúc người thụ hưởng được ghi Có hoặc lệnh có kết quả cuối cùng; theo dõi riêng thời gian kiểm tra, định tuyến, clearing, settlement và cập nhật ngân hàng nhận. Đặt SLA theo loại dịch vụ và theo dõi p95/p99, tỷ lệ timeout, tỷ lệ pending và tuổi của lệnh chờ.
- **Tính đúng của số dư:** mỗi lệnh chỉ được ghi Nợ một lần; khoản giữ được tất toán hoặc giải phóng đúng một lần; số dư khả dụng không được tính trùng với khoản đang giữ hoặc khoản đã ghi sổ.
- **Tính đúng của clearing/settlement:** tổng giá trị lệnh được chấp nhận phải đối chiếu được với nghĩa vụ clearing và giá trị settlement; giao dịch không bị mất hoặc xuất hiện hai lần khi trao đổi giữa các hệ thống.
- **Kiểm soát giao dịch đồng thời:** hai lệnh độc lập cùng sử dụng số dư phải được kiểm tra theo số dư và hạn mức sau khi đã dành tiền cho lệnh trước; không để cả hai cùng tiêu dùng một phần số dư.
- **Retry an toàn:** gửi lại cùng mã yêu cầu trả về trạng thái lệnh gốc; không tạo thêm bút toán, khoản giữ, phí hoặc thông điệp thanh toán mới làm phát sinh nghĩa vụ thứ hai.
- **Xử lý kết quả chưa rõ:** timeout không đồng nghĩa thành công hay thất bại. Tra cứu mã gốc tại ngân hàng gửi, hệ thống thanh toán, ngân hàng nhận và tài khoản quyết toán trước khi gửi lại, hoàn tiền hoặc giải phóng khoản giữ.
- **Đối soát liên tục và cuối ngày:** đối chiếu theo lệnh, lô, ngân hàng, đồng tiền và ngày giá trị; phân loại các khoản lệch đang chờ, người xử lý và thời hạn.

SLA phải nêu rõ điểm bắt đầu/kết thúc và kết quả nào được tính là hoàn tất. Không dùng thời gian phản hồi của API ngân hàng gửi làm đại diện cho thời gian tiền đến người thụ hưởng. Dù tải cao, tính đúng của số dư, tính chung cuộc của thanh toán và khả năng truy vết giao dịch phải được bảo đảm.

## 13. Ví dụ tổng hợp đường đi và hạch toán

Khách hàng A tại Ngân hàng X chuyển 25.000.000 VND cho khách hàng B tại Ngân hàng Y. Phí chuyển tiền 5.000 VND do A chịu. Giả sử hai ngân hàng là thành viên trực tiếp của một hệ thống thanh toán trong nước và khoản thanh toán được quyết toán theo từng giao dịch.

**Luồng nghiệp vụ:**

1. A lập và xác thực lệnh 25.000.000 VND; ngân hàng X kiểm tra quyền, số dư và phí.
2. Ngân hàng X ghi Nợ tài khoản A 25.005.000 VND hoặc giữ chỗ theo quy tắc sản phẩm; phí 5.000 VND được ghi nhận riêng.
3. Ngân hàng X gửi thông điệp thanh toán đến hệ thống; hệ thống định tuyến đến ngân hàng Y.
4. Ngân hàng Y kiểm tra tài khoản B và chấp nhận giao dịch.
5. Hệ thống quyết toán chuyển 25.000.000 VND từ vị thế/tài khoản quyết toán của X sang Y.
6. Ngân hàng Y ghi Có tài khoản B 25.000.000 VND và trả trạng thái cuối cho hệ thống/ngân hàng X.
7. Ngân hàng X cập nhật lệnh hoàn tất và cung cấp xác nhận cho A.

**Bút toán giản lược tại Ngân hàng X:**

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng A | 25.005.000 | |
| Phải trả thanh toán liên ngân hàng | | 25.000.000 |
| Thu nhập phí dịch vụ | | 5.000 |

**Bút toán quyết toán tại Ngân hàng X:**

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả thanh toán liên ngân hàng | 25.000.000 | |
| Tài sản thanh toán tại đơn vị quyết toán | | 25.000.000 |

**Bút toán tại Ngân hàng Y khi nhận quyết toán và ghi Có B:**

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tài sản thanh toán tại đơn vị quyết toán | 25.000.000 | |
| Tiền gửi khách hàng B | | 25.000.000 |

Các bút toán trên là ví dụ giản lược; ngân hàng có thể dùng tài khoản clearing phải thu/phải trả và tài khoản trung gian khác tùy thời điểm ghi Có và sơ đồ kế toán. Điểm cần đối chiếu là tài khoản A bị ghi Nợ tổng 25.005.000 VND, ngân hàng X ghi nhận nghĩa vụ chuyển 25.000.000 VND và phí 5.000 VND, ngân hàng Y ghi Có B 25.000.000 VND, còn tài khoản quyết toán phản ánh đúng giá trị liên ngân hàng.

Nếu A gửi lại cùng mã lệnh do không nhận được phản hồi sau bước 3, ngân hàng X phải truy vấn lệnh gốc và không ghi Nợ thêm 25.005.000 VND. Nếu A chủ động tạo lệnh thứ hai với mã riêng, ngân hàng X phải kiểm tra lại số dư/hạn mức và có thể ghi Nợ thêm nếu lệnh thứ hai hợp lệ.

## 14. Tiêu chí nghiệm thu nghiệp vụ

Quy trình và chức năng chuyển tiền liên ngân hàng được nghiệm thu khi đáp ứng các điều kiện sau:

1. **Nhận diện đầy đủ các bên:** lưu người trả tiền, ngân hàng gửi, hệ thống thanh toán, ngân hàng nhận, người thụ hưởng, đơn vị clearing/settlement và ngân hàng trung gian nếu có.
2. **Phân biệt ba luồng:** chỉ thị khách hàng, thông điệp thanh toán và tiền quyết toán có trạng thái, mã tham chiếu và thời điểm riêng; không coi một luồng là bằng chứng thay thế hai luồng còn lại.
3. **Kiểm tra đúng chỉ thị:** xác thực người lập/người duyệt, mandate, hạn mức, số dư khả dụng, phí và thông tin người thụ hưởng trước khi chấp nhận.
4. **Định tuyến đúng:** thông điệp được chuyển đến đúng thành viên/ngân hàng nhận; lưu mã hệ thống, mã ngân hàng, thời điểm gửi/nhận và phản hồi.
5. **Trạng thái rõ ràng:** phân biệt đã tiếp nhận, đã gửi, đã nhận, đã chấp nhận, đang clearing/settlement, đã ghi Có, bị từ chối, hoàn trả và chưa rõ kết quả.
6. **Bút toán đúng tại ngân hàng gửi:** ghi Nợ tài khoản khách hàng, ghi nhận phí và nghĩa vụ clearing đúng số tiền; khoản giữ chỗ không bị trừ hai lần.
7. **Bút toán đúng tại ngân hàng nhận:** ghi Có đúng tài khoản thụ hưởng và đúng số tiền được xác nhận; nếu ghi Có trước settlement, khoản phải thu clearing được theo dõi và tất toán đúng.
8. **Clearing và settlement khớp:** tổng nghĩa vụ theo lệnh khớp vị thế clearing và giá trị quyết toán; mô hình ròng không làm mất khả năng truy vết từng lệnh.
9. **Xử lý từ chối/hoàn trả đúng:** lệnh chưa ghi Nợ được giải phóng khoản giữ; lệnh đã ghi Nợ được hoàn bằng bút toán liên kết; yêu cầu recall không bị coi là hủy thành công khi chưa có xác nhận.
10. **Phân biệt retry với hai lệnh hợp lệ:** gửi lại cùng mã yêu cầu không tạo thêm ghi Nợ, khoản giữ, phí hoặc thông điệp nghĩa vụ mới; hai chỉ thị độc lập có mã và xác thực riêng được xử lý riêng.
11. **Xử lý timeout:** có thể tra cứu cùng mã gốc tại ngân hàng gửi, hệ thống thanh toán, ngân hàng nhận và settlement; không tự gửi lệnh mới, hoàn tiền hoặc giải phóng tiền khi kết quả chưa rõ.
12. **Đối soát toàn tuyến:** đối chiếu lệnh, bút toán khách hàng, thông điệp, clearing, settlement, bút toán người nhận và sao kê theo số lượng lẫn giá trị; mọi chênh lệch có chủ sở hữu và thời hạn.
13. **Đáp ứng SLA khi tải cao:** đo được độ trễ đầu cuối và từng chặng theo SLA/p95/p99; dưới tải kiểm thử không phát sinh ghi Nợ trùng, ghi Có trùng, sai số dư, mất lệnh hoặc chênh lệch clearing không truy vết được.
14. **Có lịch sử kiểm toán:** lưu chỉ thị, người phê duyệt, mã giao dịch gốc, mã thông điệp, tuyến ngân hàng, phí/tỷ giá, bút toán, trạng thái clearing/settlement, người xử lý ngoại lệ và thời điểm.

## 15. Kết luận

Một khoản chuyển tiền liên ngân hàng đi qua nhiều bên và nhiều chặng. Ngân hàng gửi tiếp nhận chỉ thị và kiểm tra khách hàng; hệ thống thanh toán định tuyến và hỗ trợ clearing; ngân hàng nhận kiểm tra người thụ hưởng; đơn vị quyết toán chuyển giá trị giữa các ngân hàng; sau đó trạng thái và bút toán được đối chiếu để xác nhận kết quả cuối.

Khi phân tích giao dịch, phải tách chỉ thị, thông điệp và tiền quyết toán; phân biệt ghi Nợ khách hàng với settlement liên ngân hàng và ghi Có người thụ hưởng. Nếu lệnh bị gửi lại, truy vấn mã gốc để không ghi Nợ hai lần; nếu khách hàng đưa ra hai chỉ thị độc lập, mỗi lệnh được xét và hạch toán riêng. Khi timeout hoặc tải cao, đối chiếu toàn tuyến trước khi gửi lại, hoàn tiền hay giải phóng khoản giữ để bảo đảm số dư chính xác và giao dịch có thể truy vết.
