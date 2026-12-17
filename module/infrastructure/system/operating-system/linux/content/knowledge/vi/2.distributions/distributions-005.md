# Chu kỳ phát hành Ubuntu LTS và các bản phát hành trung gian

Một máy Ubuntu cần được cập nhật trong suốt thời gian sử dụng, nhưng không phải mọi cập nhật đều đưa máy sang một bản Ubuntu mới. Phân biệt bản LTS, bản trung gian, point release và cập nhật gói giúp bạn chọn môi trường phù hợp và lập kế hoạch bảo trì có thể thực hiện được.

Trong module **OPERATING_SYSTEM_LINUX**, Ubuntu là môi trường thực hành để học cài đặt, quản trị và chẩn đoán Linux trên máy trạm và máy chủ. Bài này thuộc chương **Bản phân phối**, giải thích mối liên hệ giữa chu kỳ phát hành và những công việc sẽ học tiếp như dùng APT hoặc Snap, quản lý nhân, cấu hình Netplan và nâng cấp LTS.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Đọc số phiên bản Ubuntu và nhận diện một point release.
- Phân biệt mục tiêu sử dụng của LTS và bản trung gian.
- Tách cập nhật gói, cập nhật nhân và nâng cấp bản phát hành.
- Giải thích phạm vi của thời hạn hỗ trợ thay vì suy rằng mọi phần mềm có cùng vòng đời.
- Phác thảo một kế hoạch duy trì hệ thống trước khi phiên bản hiện tại hết hỗ trợ.

## 2. Hai loại bản phát hành trong cùng một nhịp phát triển

Ubuntu thường phát hành một phiên bản mới mỗi sáu tháng. LTS, viết tắt của **Long Term Support**, xuất hiện mỗi hai năm và có năm năm bảo trì bảo mật tiêu chuẩn. Các bản trung gian, hay **interim releases**, có chín tháng cập nhật. Phạm vi bảo trì phải được đọc cùng thông tin về kho và gói được bao phủ. [Chu kỳ phát hành Ubuntu](https://ubuntu.com/about/release-cycle).

LTS hướng tới người dùng cần một nền tảng để duy trì lâu dài. Bản trung gian phù hợp hơn khi công việc cần tiếp cận những thay đổi sớm và có thể theo lịch nâng cấp ngắn. Cả hai đều là các bản phát hành chính thức; bản trung gian không đồng nghĩa với một ảnh thử nghiệm hoặc một bản đang phát triển. [Các loại bản phát hành Ubuntu](https://ubuntu.com/project/docs/release-team/ubuntu-releases/).

Một chu kỳ hai năm có thể được hình dung như sau:

```text
Thời điểm tương đối:  0       6       12       18       24 tháng
                     |       |        |        |        |
                    LTS-A   Interim-1 Interim-2 Interim-3 LTS-B

Người theo LTS:      LTS-A ----------------------------> LTS-B
Người theo bản mới:  LTS-A -> I-1 ----> I-2 ----> I-3 ---> LTS-B
```

Sơ đồ biểu diễn nhịp phát hành và hai cách theo dõi hệ thống, không phải cam kết rằng mọi đường nâng cấp đều được mở đúng ngày có ảnh cài đặt. Thời điểm một máy được đề nghị nâng cấp còn cần đối chiếu hướng dẫn và trạng thái công bố.

## 3. Đọc số phiên bản và point release

Trong cách đặt tên Ubuntu, số phiên bản có dạng năm và tháng. Chẳng hạn, `24.04` chỉ bản phát hành tháng 4 năm 2024. Nhãn `LTS` cho biết loại hỗ trợ của bản phát hành, không phải một phiên bản nhân Linux.

Một số phiên bản có thêm thành phần phía sau, ví dụ `24.04.1`. Đây là **point release** thuộc cùng dòng `24.04 LTS`, không phải một bản Ubuntu ở tháng thứ nhất. Ảnh cài đặt point release tích hợp các cập nhật đã có để việc cài mới thuận tiện hơn. [Cách đánh số và point release của Ubuntu](https://ubuntu.com/project/docs/release-team/ubuntu-releases/).

### Điều một point release không làm

Một point release không khởi động lại đồng hồ hỗ trợ của cả dòng LTS. Nếu một nhóm cài hệ thống ở giữa vòng đời, thời gian hỗ trợ còn lại phải được tính từ mốc kết thúc của dòng phát hành, không phải lấy ngày cài đặt cộng thêm năm năm.

Point release cũng không đòi hỏi mọi máy đang hoạt động phải cài lại từ ảnh mới. Máy đã cài trong cùng dòng cần được duy trì bằng quy trình cập nhật phù hợp. Tuy nhiên, không nên chỉ so một chuỗi số rồi kết luận mọi máy có cùng nhân, cùng tập gói hoặc cùng cấu hình: lựa chọn kernel stack và phần mềm cài thêm vẫn tạo ra khác biệt.

Ví dụ, hai máy cùng thuộc một dòng LTS có thể phục vụ những công việc khác nhau: máy trạm có môi trường đồ họa và công cụ phát triển; máy chủ có cơ sở dữ liệu và dịch vụ mạng. Nhãn bản phát hành là điểm bắt đầu của hồ sơ hệ thống, không mô tả toàn bộ trạng thái máy.

## 4. Phân biệt bốn loại thay đổi

| Loại thay đổi | Điều đang thay đổi | Có nhất thiết đổi dòng Ubuntu không? |
|---|---|---|
| Làm mới chỉ mục gói | Dữ liệu về các gói trong nguồn APT đang cấu hình | Không |
| Cập nhật gói | Các phiên bản gói theo nguồn phần mềm hiện tại | Không |
| Cập nhật nhân | Gói nhân và những thành phần liên quan | Không |
| Nâng cấp bản phát hành | Chuyển hệ thống sang một dòng Ubuntu khác | Có |

### 4.1. Cập nhật thường xuyên

Trong một dòng Ubuntu, hệ thống vẫn nhận những cập nhật phù hợp. Các công cụ APT làm việc với nguồn gói đang được cấu hình; việc chạy cập nhật không tự động có nghĩa máy đã chuyển sang LTS tiếp theo.

Ngay cả tên thao tác như `dist-upgrade` hoặc `full-upgrade` trong hệ sinh thái APT cũng không nên được hiểu đơn giản là “chuyển Ubuntu sang bản phát hành kế tiếp”. Cần đọc mục tiêu của công cụ, nguồn gói và hướng dẫn nâng cấp bản phát hành riêng. [Quản lý gói trên Ubuntu](https://ubuntu.com/server/docs/package-management/).

Một số cập nhật gói có thể được phân phối theo từng giai đoạn, gọi là **phased updates**, thay vì đến tất cả máy đồng thời. Vì vậy, hai máy cùng bản phát hành có thể tạm thời nhận đề xuất cập nhật khác nhau. Đừng ép cài một gói chỉ vì thấy máy khác đã nhận; trước hết cần xác định lý do gói được giữ lại. [Phased updates trên Ubuntu](https://ubuntu.com/server/docs/explanation/software/about-apt-upgrade-and-phased-updates/).

### 4.2. Cập nhật nhân không đồng nghĩa đổi bản Ubuntu

Nhân đang chạy có thể khác nhân vừa được cài. Có thể xem nhân đang chạy bằng:

```bash
uname -r
```

Cài gói nhân mới và thực sự khởi động bằng nhân mới là hai sự kiện khác nhau. Khi đánh giá một lần cập nhật, cần biết hệ thống đã khởi động lại chưa và nhân nào đang được sử dụng. Những chi tiết về các nhánh nhân sẽ được học ở phần quản lý kernel.

### 4.3. Phần mềm Snap có vòng cập nhật riêng

Một ứng dụng được cung cấp qua Snap có thể được cập nhật độc lập với việc chuyển dòng Ubuntu. Vì vậy, duy trì một máy cần xem cả hệ điều hành nền lẫn những cơ chế phân phối ứng dụng đã dùng. Nhãn LTS không có nghĩa mọi ứng dụng phải giữ nguyên một phiên bản trong suốt vòng đời. [Các định dạng đóng gói trong Ubuntu](https://ubuntu.com/about/release-cycle).

## 5. Thời hạn hỗ trợ phải được đọc theo phạm vi

Câu “LTS được hỗ trợ năm năm” là một điểm bắt đầu, chưa phải mô tả đầy đủ cho mọi thành phần trên máy. Cần phân biệt ít nhất:

- Bảo trì bảo mật của hệ điều hành và những gói trong phạm vi áp dụng.
- Cập nhật của phần mềm cài từ nguồn bên thứ ba.
- Hỗ trợ kỹ thuật theo hợp đồng hoặc quyền lợi sản phẩm.
- Những thời hạn riêng của ứng dụng, kernel stack hoặc sản phẩm chuyên biệt.

Ubuntu Pro có cơ chế Expanded Security Maintenance, viết tắt **ESM**, để mở rộng phạm vi bảo trì bảo mật cho các bản LTS theo điều kiện sản phẩm. ESM được kích hoạt và quản lý qua Pro client; thời hạn và mức hỗ trợ cần được kiểm tra trong mô tả sản phẩm. Một dịch vụ gia hạn không tự bao phủ mọi phần mềm lấy từ Internet. [Tài liệu ESM](https://documentation.ubuntu.com/security/security-updates/esm/).

### Hỗ trợ phần mềm và kết quả vận hành là hai câu hỏi khác nhau

Một hệ điều hành còn nhận cập nhật không chứng minh ứng dụng của bạn đã được cấu hình đúng, có bản sao lưu hoặc có khả năng chịu lỗi. Ngược lại, một máy đang chạy bình thường có thể đã hết nhận cập nhật cho một thành phần quan trọng.

Ví dụ, nhóm vận hành ghi nhận website vẫn trả trang nhưng runtime ứng dụng không còn được bên cung cấp duy trì. Dấu hiệu “website mở được” trả lời câu hỏi về hoạt động hiện tại; nó không trả lời được câu hỏi về khả năng duy trì an toàn trong tương lai.

### Phân biệt Ubuntu và các flavor

Các flavor cung cấp trải nghiệm desktop và tập phần mềm riêng có thể có phạm vi hoặc thời hạn hỗ trợ khác với cách bạn đang hiểu về Ubuntu Desktop hoặc Ubuntu Server. Khi chọn ảnh cài đặt, phải đọc đúng tên sản phẩm và thông tin phát hành của nó; không chuyển nguyên một thời hạn từ sản phẩm này sang sản phẩm khác. [Các edition và flavor của Ubuntu](https://ubuntu.com/about/release-cycle).

## 6. Chọn LTS hay bản trung gian theo khả năng bảo trì

| Bối cảnh | Hướng đánh giá | Câu hỏi cần xác nhận |
|---|---|---|
| Máy chủ ứng dụng cần duy trì nhiều năm | Bắt đầu đánh giá LTS | Ứng dụng và các phụ thuộc hỗ trợ bản LTS nào? |
| Máy học theo module hiện tại | Chọn một bản LTS phù hợp làm chuẩn thực hành | Bản phát hành còn được hỗ trợ và đáp ứng môi trường học không? |
| Máy thử tính năng hoặc phần cứng mới | Có thể đánh giá bản trung gian | Tính năng cần thiết có thật sự yêu cầu bản đó không? |
| Máy làm việc ít có thời gian bảo trì | Ưu tiên nhịp nâng cấp mà người dùng có thể theo được | Ai cập nhật và khi nào nâng cấp trước khi hết hỗ trợ? |

Đây là cách định hướng quyết định, không phải quy tắc cấm một loại phát hành phục vụ một công việc nhất định. Người dùng có thể chấp nhận nhiều lần nâng cấp hơn để đổi lấy tính năng cần thiết, nhưng phải đưa chi phí đó vào kế hoạch.

Cũng không nên đổi toàn bộ hệ điều hành chỉ vì cần một công cụ mới trước khi khảo sát các cách cung cấp được hỗ trợ. Cần xác định công cụ, phiên bản và lý do cụ thể, rồi so sánh các phương án về khả năng tương thích và công sức duy trì.

## 7. Hiểu đường nâng cấp trước khi thực hiện

Đường nâng cấp LTS thông thường đi từ một LTS sang LTS kế tiếp theo thứ tự, không bỏ qua tùy ý nhiều dòng. Việc đề nghị nâng cấp LTS thường chờ point release đầu tiên của LTS đích. Trên Ubuntu Server và cloud image, tài liệu hướng dẫn dùng `do-release-upgrade`; cờ `-d` liên quan đến bản phát triển, không phải cách sửa chung khi chưa thấy bản nâng cấp. [Nâng cấp bản phát hành Ubuntu](https://ubuntu.com/server/docs/how-to/software/upgrade-your-release/).

Về mặt khái niệm:

```text
LTS-A ------> LTS-B ------> LTS-C

Nếu máy ở LTS-A:
- Không suy rằng có thể nâng cấp tại chỗ thẳng tới LTS-C.
- Cần xác minh từng đường được hỗ trợ.
- Có thể đánh giá phương án dựng hệ thống mới và di chuyển ứng dụng, dữ liệu.
```

Dựng máy mới là một phương án chuyển đổi khác với nâng cấp tại chỗ. Nó có thể giúp tách môi trường cũ và mới để kiểm thử, nhưng vẫn phải thiết kế việc chuyển dữ liệu, đồng bộ thay đổi và đưa lưu lượng sang hệ thống mới. Không có phương án nào tự giải quyết việc tương thích ứng dụng.

Bài này không yêu cầu bắt đầu nâng cấp. Mục tiêu là đọc đúng chu kỳ và lập kế hoạch; quy trình thao tác chi tiết cần một môi trường đã chuẩn bị và nội dung chuyên biệt về nâng cấp LTS.

## 8. Thực hành nhận diện và lập hồ sơ vòng đời

Thực hiện trên máy Ubuntu thực hành. Các thao tác dưới đây đọc thông tin; chúng không khởi động quá trình nâng cấp bản phát hành.

### Bước 1: Ghi nhận dòng Ubuntu và nhân

```bash
cat /etc/os-release
uname -r
```

Từ `/etc/os-release`, tìm thông tin phiên bản và tên mã nếu có. Ghi riêng kết quả `uname -r`; không ghép hai giá trị thành một số phiên bản duy nhất.

### Bước 2: Đọc chính sách thông báo nâng cấp nếu tệp tồn tại

```bash
cat /etc/update-manager/release-upgrades
```

Tệp thuộc môi trường công cụ quản lý nâng cấp và có thể không hiện diện trên mọi ảnh tối giản. Nếu có, đọc cả chú thích của tệp. Giá trị `Prompt` giúp định hướng loại bản phát hành mà công cụ tìm kiếm; nó không phải bằng chứng hệ thống đã chuyển sang bản đó.

Không sửa tệp trong bài thực hành này. Nếu nó không tồn tại, ghi nhận đặc điểm môi trường và đọc tài liệu của các công cụ đã cài trước khi quyết định cần làm gì tiếp theo.

### Bước 3: Ghi nhận cơ chế bảo trì bổ sung nếu có

Nếu máy có Pro client, có thể đọc trạng thái bằng:

```bash
pro status
```

Đọc riêng trạng thái khả dụng, trạng thái đã kích hoạt và phạm vi dịch vụ. Việc một tính năng xuất hiện trong danh sách không chứng minh máy đã có cập nhật tương ứng. Khi chia sẻ kết quả cho người khác, chỉ giữ những thông tin cần cho câu hỏi kỹ thuật.

### Bước 4: Đối chiếu bảng hỗ trợ chính thức

Mở bảng vòng đời Ubuntu, tìm đúng dòng phát hành và đọc mốc kết thúc cùng cột hỗ trợ tương ứng. Lưu ngày kiểm tra bên cạnh kết quả, vì một hồ sơ vận hành cần cho biết thông tin được xác minh khi nào.

Mẫu ghi nhận có thể là:

| Trường | Giá trị do người học điền |
|---|---|
| Bản phát hành và loại LTS / trung gian | ... |
| Mục đích của máy | ... |
| Mốc hỗ trợ đang áp dụng | ... |
| Nguồn xác minh và ngày kiểm tra | ... |
| Ứng dụng bắt buộc cùng điều kiện hỗ trợ | ... |
| Người hoặc nhóm phụ trách nâng cấp | ... |
| Thời điểm cần ra quyết định tiếp theo | ... |

Nếu chưa xác định phạm vi hỗ trợ cho một ứng dụng, ghi rõ “chưa xác minh” thay vì điền theo thời hạn của hệ điều hành.

## 9. Bài tập lập kế hoạch bằng dữ kiện giả định

### Đề bài

Đây là tình huống giả định để luyện lập kế hoạch, không phải lịch hỗ trợ của một bản Ubuntu cụ thể.

Một máy chủ đang sử dụng LTS-A. Giai đoạn bảo trì mà tổ chức đang áp dụng kết thúc vào **tháng 6 năm N+1**. Hiện tại là **tháng 6 năm N**. Tổ chức cần:

- Hai tháng kiểm tra ứng dụng trên môi trường đích.
- Một tháng chạy thử và hoàn thiện quy trình chuyển đổi.
- Một tháng dự phòng cho những vấn đề phát hiện khi kiểm thử.

Giả sử các khoảng thời gian này nối tiếp nhau và chưa tính công việc mua sắm hoặc thủ tục phê duyệt. Ứng dụng đã được xác nhận hỗ trợ LTS-B; tổ chức vẫn phải xác minh đường chuyển đổi của hệ điều hành.

Hãy trả lời:

1. Tổng thời gian chuẩn bị tối thiểu theo giả định là bao nhiêu tháng?
2. Nếu muốn kết thúc trước mốc tháng 6 năm N+1, muộn nhất cần bắt đầu vào khoảng tháng nào?
3. Cài một point release mới trong dòng LTS-A có làm lùi mốc kết thúc đã cho không?
4. Còn những thông tin nào phải xác minh trước khi chọn nâng cấp tại chỗ hoặc dựng máy mới?

### Tự đối chiếu

1. Tổng thời gian là `2 + 1 + 1 = 4 tháng`.
2. Lùi bốn tháng từ tháng 6 năm N+1 cho mốc bắt đầu khoảng tháng 2 năm N+1. Nếu yêu cầu hoàn thành trước hẳn đầu tháng 6, phải chốt ngày cụ thể và bố trí sớm hơn tương ứng. Đây là phép tính theo tháng, chưa phải lịch triển khai theo ngày.
3. Không. Point release vẫn thuộc cùng dòng; không tự kéo dài mốc hỗ trợ của dòng đó.
4. Cần xác minh đường nâng cấp được hỗ trợ, nguồn gói bên thứ ba, thời gian gián đoạn cho phép, cách kiểm thử, khả năng khôi phục dữ liệu và cách đưa hệ thống quay lại phục vụ nếu chuyển đổi không đạt yêu cầu.

Tình huống cho thấy quyết định nâng cấp phải có khoảng thời gian thực hiện, người phụ trách và điều kiện thành công. Chỉ ghi một ngày hết hỗ trợ vào tài liệu chưa tạo thành kế hoạch khả thi.

## 10. Những nhầm lẫn cần tránh

**“LTS nghĩa là để nguyên máy nhiều năm.”** LTS vẫn cần cập nhật và theo dõi những thành phần đang dùng.

**“Mỗi point release có thêm một vòng hỗ trợ mới.”** Mốc hỗ trợ gắn với dòng phát hành và chính sách áp dụng, không được tính lại từ ngày cài.

**“Cập nhật nhân tức là đổi bản Ubuntu.”** Nhân và bản phân phối là hai lớp khác nhau; cần kiểm tra riêng.

**“Bản trung gian là bản thử nghiệm.”** Bản trung gian chính thức khác với ảnh phát triển; yêu cầu nổi bật là theo nhịp nâng cấp ngắn hơn.

**“Có gia hạn bảo mật là khỏi cần lập kế hoạch chuyển đổi.”** Gia hạn có thể tạo thêm thời gian theo điều kiện sản phẩm, nhưng ứng dụng, phần cứng và nhu cầu công việc vẫn tiếp tục thay đổi.

**“Chưa thấy đề nghị nâng cấp thì cứ thêm cờ ép.”** Cần xác định lý do và đường được hỗ trợ; trạng thái chưa được đề nghị không phải căn cứ để bỏ qua kiểm tra.

Khi chọn Ubuntu để sử dụng, hãy ghi cả dòng phát hành, phạm vi bảo trì và lịch xem xét nâng cấp. Cách quản lý này nối lựa chọn bản phân phối với trách nhiệm vận hành thực tế trên máy trạm và máy chủ.