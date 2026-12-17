# Quản lý phiên bản mã nguồn và tệp nhị phân

> Quản lý phiên bản cho game là giữ được một tập mã, dữ liệu, tài nguyên và thiết lập tương thích với nhau, để nhóm biết chính xác mình đang thử bản nào. Nguyên tắc cốt lõi là ghi nhận thay đổi theo một hành vi có thể kiểm tra, rồi xác minh cả lịch sử Git lẫn dữ liệu nhị phân mà bản chơi cần dùng; một commit tồn tại chưa chứng minh bản ấy có thể được dựng lại.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân loại mã nguồn, tài nguyên gốc, dữ liệu định danh, cache và sản phẩm build để quyết định thứ gì cần được quản lý phiên bản.
- Phân biệt thư mục làm việc, vùng chuẩn bị commit, commit và nơi lưu đối tượng Git LFS.
- Thiết kế `.gitignore` và `.gitattributes` cho một nguyên mẫu mà không loại nhầm tài nguyên cần thiết.
- Tổ chức một thay đổi mã hoặc hình ảnh thành gói nhất quán, đọc diff và kiểm tra trước khi bàn giao.
- Nhận diện tình huống thiếu nội dung LFS, xung đột nhị phân và thay đổi không thể hòa trộn tự động; lựa chọn hướng xử lý bảo toàn công sức của người khác.

## 1. Đơn vị cần lưu là một bản chơi có thể tái lập

Giả sử một lập trình viên đổi tên hành động từ `collect` sang `pick_up`, người làm hình ảnh thay atlas và người thiết kế sửa dữ liệu màn. Trên máy mỗi người, một phần thay đổi hoạt động. Nhưng một máy mới có thể nhận mã mới, dữ liệu cũ và thiếu atlas. Vấn đề không phải chỉ là ai quên nhấn lưu: nhóm chưa xác định **những đầu vào nào phải cùng xuất hiện để một phiên chơi đúng nghĩa**.

Một thay đổi có trách nhiệm cần trả lời được:

1. Thay đổi hành vi gì, và vì sao?
2. Những tệp nào phải đi cùng nhau?
3. Cần phiên bản công cụ, gói phụ thuộc hoặc bước import nào?
4. Kiểm tra nào chứng minh các tệp này tương thích?
5. Nếu kết quả không đạt, có thể quay lại một trạng thái đã biết bằng cách nào mà không xóa việc chưa lưu của người khác?

### 1.1. Phân loại theo vai trò, không chỉ theo đuôi tệp

| Nhóm | Ví dụ trong một dự án game | Hướng xử lý ban đầu |
| --- | --- | --- |
| Mã do nhóm viết | Script điều khiển, shader nguồn, test | Theo dõi bằng Git; đọc diff theo dòng khi định dạng phù hợp |
| Dữ liệu thiết kế | Cấu hình vật lý, thông số màn, bảng hội thoại | Theo dõi; kiểm tra schema và hành vi, không chỉ cú pháp |
| Tài nguyên gốc không dễ tái tạo | Tranh nhiều lớp, ghi âm, mô hình, texture được duyệt | Theo dõi bằng cơ chế phù hợp, thường cân nhắc Git LFS cho tệp lớn/nhị phân |
| Metadata có ý nghĩa | Định danh tài nguyên, thiết lập import cần chia sẻ, quan hệ scene | Đi cùng tài nguyên theo quy tắc engine; không bỏ qua chỉ vì được editor sinh ra |
| Dữ liệu tái tạo | Cache import, cache shader cục bộ, thư mục tạm | Thường loại khỏi Git; chứng minh có thể tái tạo từ đầu vào đã lưu |
| Đầu ra phân phối | Bản đóng gói để gửi tester, symbol gỡ lỗi tương ứng | Lưu trong kho artifact hoặc kênh phát hành phù hợp và liên kết về commit; không mặc định nhét vào kho nguồn |
| Dữ liệu cá nhân hoặc bí mật | Token, khóa ký, mật khẩu, log có thông tin riêng | Không đưa vào kho nguồn; dùng cơ chế cấu hình/bí mật riêng |

Không phải mọi tệp do máy tạo đều là cache. Nếu engine cần một tệp định danh để nối scene với script hoặc texture, việc tạo lại ngẫu nhiên tệp đó có thể làm đứt liên kết. Ngược lại, một ảnh PNG do bước build tạo ra hoàn toàn có thể là đầu ra tái tạo, chứ không phải tài nguyên gốc phải theo dõi riêng.

**Câu hỏi quyết định:** nếu chỉ còn một bản sao kho nguồn và các dịch vụ dữ liệu đã thống nhất, người khác có thể tạo đúng bản chạy không? Nếu không, hãy tìm đầu vào bị thiếu thay vì thêm tất cả thư mục vào Git.

### 1.2. Tái lập không có nghĩa mọi máy tạo tệp byte-giống nhau

Có hai mức thường bị gộp:

- **Tái lập chức năng:** mở dự án, import và chạy cùng luật trên cấu hình được hỗ trợ.
- **Build tái lập theo byte:** cùng đầu vào cho ra artifact giống hệt từng byte theo một quy trình kiểm soát chặt hơn.

Bài nhập môn này hướng tới mức thứ nhất và dấu vết đầu vào rõ ràng. Ghi commit, phiên bản engine và cách build là cần thiết nhưng chưa đủ để tuyên bố build hoàn toàn xác định. Thời gian đóng gói, toolchain, nền tảng và bước tải phụ thuộc đều có thể cần được kiểm soát thêm.

## 2. Git ghi một tập thay đổi đã chọn, không ghi mọi thứ đang mở

Trong quy trình Git cơ bản, cần tách ba nơi:

- **Working tree:** các tệp bạn đang sửa và những tệp chưa được theo dõi.
- **Index, thường gọi staging area:** nội dung đã chọn cho commit tiếp theo.
- **Commit:** một mốc lịch sử ghi lại snapshot đã chuẩn bị cùng thông tin liên kết tới lịch sử trước đó.

`git add` chọn nội dung tại thời điểm chạy lệnh. Nếu sau đó tiếp tục sửa tệp, commit tiếp theo không tự lấy phần sửa mới chỉ vì tệp từng được add. Vì vậy cần xem cả hai lớp diff. [Pro Git: Recording Changes](https://git-scm.com/book/en/v2/Git-Basics-Recording-Changes-to-the-Repository)

```bash
git status --short
git diff -- src/player.mjs
git diff --cached -- src/player.mjs
```

- `git diff` ở ví dụ này đối chiếu phần chưa stage với index.
- `git diff --cached` đối chiếu phần đã stage với commit hiện tại.
- Tệp mới chưa được theo dõi có thể hiện trong `status` nhưng chưa hiện như một diff thông thường của tệp đã theo dõi.

`status` sạch có nghĩa Git không thấy thay đổi thuộc phạm vi báo cáo thông thường; nó **không** chứng minh mọi tệp bị ignore đều vô hại, asset LFS đã tải đủ hoặc bản game đã được chơi thử. Ý nghĩa các dạng so sánh cần được đọc theo lệnh cụ thể, không đoán từ màu của giao diện. [Git: git-diff](https://git-scm.com/docs/git-diff)

### 2.1. Commit nhỏ phải nhỏ theo ý nghĩa

Một commit gồm ba tệp vẫn có thể là một đơn vị tốt:

- `src/pickup.mjs`: thay mã định danh tài nguyên.
- `assets/pickup.png`: ảnh tương ứng.
- `data/pickup.json`: pivot hoặc thông số liên quan.

Tách ba tệp thành ba commit theo chuyên môn có thể tạo hai mốc trung gian không chạy được. Ngược lại, sửa điều khiển, thay nhạc, đổi tên mọi thư mục và cập nhật toolchain trong một commit sẽ làm việc rà soát và hoàn tác khó hơn.

Hãy mô tả commit bằng **kết quả có thể quan sát**, chẳng hạn `Keep pickup icon and asset manifest in sync`, rồi ghi bằng chứng chạy thử trong phần bàn giao. Không lấy số lượng dòng ít làm tiêu chuẩn duy nhất.

### 2.2. Nhánh không phải bản sao dự phòng độc lập

Nhánh là tên giúp theo dõi một dòng phát triển. Hai người tạo hai nhánh không có nghĩa các thay đổi của họ chắc chắn hòa trộn được. Git có thể ghép văn bản nhưng không tự biết hai scene đã gắn cùng một đối tượng vào hai nơi hay một file cấu hình mới có còn đúng với ảnh cũ hay không.

Một nhịp làm việc đơn giản cho nhóm nhỏ:

1. Bắt đầu từ mốc chung đã biết chạy.
2. Tạo nhánh cho một lát hành vi hoặc một gói tài nguyên.
3. Thường xuyên đối chiếu thay đổi của nhóm bằng quy trình đã thống nhất.
4. Rà diff và chạy các ca có liên quan.
5. Tích hợp sau khi đủ điều kiện, rồi thử lại trên tập tệp đã tích hợp.

Không tự chạy lệnh xóa hoặc ghi đè để “làm sạch” trước khi biết phần thay đổi hiện tại thuộc ai. Công việc chưa commit cần được bảo toàn riêng trước bất kỳ thao tác đổi trạng thái tệp có tính thay thế nào.

## 3. Chính sách tệp cần được đặt trong dự án

### 3.1. `.gitignore` trả lời “không đưa tệp chưa theo dõi nào vào quy trình thông thường?”

Với một nguyên mẫu web đơn giản, nhóm có thể khởi đầu bằng:

```gitignore
/.cache/
/build/
/dist/
/node_modules/
*.log
.env
.env.*
!.env.example
```

Đây là ví dụ có phạm vi, không phải mẫu dùng cho mọi engine. Các đường dẫn bắt đầu bằng `/` trong tệp này gắn với vị trí gốc tương ứng của mẫu. Cần xem kết quả thực tế trước khi áp dụng cho một cây thư mục khác.

`.gitignore` không ngừng theo dõi một tệp đã có trong index/lịch sử, không mã hóa tệp và không thu hồi bí mật đã chia sẻ. Có thể truy nguyên mẫu ignore bằng:

```bash
git check-ignore -v -- .cache/import.db
```

Khi một đường dẫn đã được theo dõi, hãy dùng `git ls-files -- path/to/file` để xác định trạng thái, không suy ra từ `.gitignore`. Nếu phát hiện bí mật từng bị commit, cần xử lý việc lộ bí mật và quyền truy cập riêng; thêm một dòng ignore không giải quyết phần đã xảy ra. [Git: gitignore](https://git-scm.com/docs/gitignore)

Với Godot 4.1 trở lên, tài liệu chính thức phân biệt cache `.godot/` khỏi đầu vào dự án; các phiên bản cũ có quy tắc khác. Vì vậy nên lấy chính sách đúng **phiên bản engine**, thay vì sao chép một mẫu ignore không rõ nguồn. [Godot: Version control systems](https://docs.godotengine.org/en/stable/tutorials/best_practices/version_control_systems.html)

### 3.2. `.gitattributes` trả lời “Git xử lý nội dung theo cách nào?”

```gitattributes
* text=auto
*.mjs text eol=lf
*.json text eol=lf
*.md text eol=lf
```

Mục đích của ví dụ là thống nhất một số tệp văn bản thuộc dự án. Không ép chuyển dòng lên tệp nhị phân. Quy tắc cụ thể cho LFS được thêm riêng ở phần tiếp theo.

Hai tệp này có nhiệm vụ khác nhau:

| Câu hỏi | Tệp/chính sách phù hợp |
| --- | --- |
| Có để cache mới xuất hiện trong danh sách cần add không? | `.gitignore` |
| Văn bản có chuẩn hóa kết thúc dòng thế nào? | `.gitattributes` |
| Ảnh được lưu bằng LFS hay Git thông thường? | `.gitattributes` và cấu hình/filter LFS |
| Ai được sửa tranh gốc trong ca làm việc này? | Quy ước phối hợp, có thể thêm cơ chế lock đã hỗ trợ |
| Bản dựng nào được gửi cho tester? | Dấu vết commit, công cụ và artifact, không chỉ hai tệp trên |

Nếu nhóm quyết định đổi chuẩn dòng cho cả kho đang tồn tại, hãy làm ở một thay đổi riêng đã được thống nhất và kiểm tra lại. Đừng giấu việc chuẩn hóa hàng nghìn tệp trong commit sửa một cơ chế gameplay nhỏ. [Git: gitattributes](https://git-scm.com/docs/gitattributes)

### 3.3. Tránh chính sách theo kích thước đơn thuần

Quy tắc “trên một con số MB thì vào LFS” có thể là một điểm khởi đầu nội bộ, nhưng còn phải xét:

- Tệp thay đổi thường xuyên đến đâu?
- Có công cụ diff/merge phù hợp không?
- Có cần tải mọi phiên bản khi làm việc không?
- Là tệp nguồn không thể thay thế hay đầu ra sinh lại được?
- Máy build và máy cộng tác có truy cập được nội dung tương ứng không?

Không có ngưỡng dung lượng phổ quát trong bài này. Giới hạn nhà cung cấp, chi phí và khả năng của dịch vụ lưu trữ phải được kiểm tra tại nơi nhóm thực sự dùng.

## 4. Git LFS tách lịch sử tham chiếu khỏi nội dung lớn

### 4.1. Hai phần phải đi cùng nhau

Khi LFS xử lý một tài nguyên, lịch sử Git thường chứa một **pointer** nhỏ, còn byte tài nguyên được giữ trong kho đối tượng LFS. Pointer chỉ ra hash nội dung và kích thước; không chứa toàn bộ ảnh hoặc âm thanh. Khi checkout, bộ lọc có thể dùng đối tượng cục bộ hoặc tải nội dung cần thiết từ dịch vụ LFS đã cấu hình. [Git LFS: Specification](https://github.com/git-lfs/git-lfs/blob/main/docs/spec.md)

```mermaid
flowchart TD
    A["Sửa tài nguyên thật trong working tree"] --> B["Stage theo quy tắc gitattributes"]
    B --> C["Pointer được đưa vào snapshot Git"]
    B --> D["Nội dung vào kho đối tượng LFS cục bộ"]
    C --> E["Ghi commit có mã, dữ liệu và pointer"]
    D --> F["Đồng bộ nội dung tới nơi lưu LFS đã cấu hình"]
    E --> G["Máy nhận checkout đúng commit"]
    F --> H["Máy nhận có byte tài nguyên đúng hash"]
    G --> I["Kiểm tra dự án trên tập đầu vào nhất quán"]
    H --> I
```

Mũi tên đồng bộ trong sơ đồ mô tả một quy trình cộng tác đã được cấp quyền, không có nghĩa mỗi lần stage đều gửi tài nguyên lên mạng. Một bản sao local có đủ nội dung cũng chưa chứng minh đồng nghiệp đã tải được từ dịch vụ chung.

### 4.2. Thiết lập trước khi commit tài nguyên đầu tiên

Trong **kho mới đã xác định đúng**, một quy trình điển hình là:

```bash
git lfs install --local
git lfs track "assets/star.png"
git add .gitattributes
```

`--local` đặt cấu hình filter vào kho hiện tại thay vì cấu hình người dùng toàn cục. LFS cũng có phần tích hợp hook; nếu công cụ báo đã có hook cần xử lý, dừng để xem cách tích hợp, không dùng ép ghi đè theo thói quen. [Git LFS: git-lfs-install](https://github.com/git-lfs/git-lfs/blob/main/docs/man/git-lfs-install.adoc)

Sau `track`, vẫn phải add và commit tài nguyên. Chính sách `.gitattributes` phải được lưu cùng kho. Chạy `track` sau khi một tệp lớn đã đi vào nhiều commit không tự biến các commit cũ thành lịch sử LFS. Di chuyển lịch sử là công việc riêng có ảnh hưởng đến người dùng chung kho, không phải thao tác sửa nhanh trong bài nhập môn. [Git LFS: Getting Started](https://git-lfs.com/)

### 4.3. LFS không làm tệp nhị phân trở thành văn bản hòa trộn được

Hai phiên bản tranh nhiều lớp có thể được lưu và xác định riêng, nhưng Git không tự chọn được lớp nào của mỗi họa sĩ nên giữ. Với tài nguyên không merge được, cần chọn một hoặc phối hợp nhiều biện pháp:

- Chia tài nguyên theo phần có thể sở hữu độc lập.
- Thống nhất người giữ trách nhiệm trong một khoảng làm việc.
- Dùng lock khi dịch vụ và công cụ nhóm đã hỗ trợ, kiểm tra việc khóa thực sự có hiệu lực.
- Giữ cả hai bản riêng cho bước tổng hợp bằng công cụ tạo nội dung, không lặng lẽ bỏ một phía.

LFS lock là cơ chế trao đổi với máy chủ LFS, không phải phép khóa mặc định có sẵn trong mọi kho Git offline. Không giả định `git lfs track` đã tạo lock. [Git LFS: git-lfs-lock](https://github.com/git-lfs/git-lfs/blob/main/docs/man/git-lfs-lock.adoc)

### 4.4. Kiểm tra có phạm vi

Các lệnh sau có mục đích khác nhau:

```bash
git lfs ls-files
git check-attr filter diff merge text -- assets/star.png
git show HEAD:assets/star.png
git lfs fsck --dry-run
```

- Danh sách LFS giúp đối chiếu đường dẫn nào đang do LFS quản lý.
- `check-attr` giúp đọc thuộc tính áp vào đúng đường dẫn.
- `git show` vào đường dẫn LFS trong commit cho thấy pointer, không phải ảnh đã giải mã để xem.
- `fsck --dry-run` kiểm tra tính nhất quán theo phạm vi và cấu hình của công cụ, không di chuyển đối tượng hỏng sang thư mục cách ly. Nó không đánh giá ảnh có đẹp, đúng pivot hay còn giấy phép dùng hay không. [Git LFS: git-lfs-fsck](https://github.com/git-lfs/git-lfs/blob/main/docs/man/git-lfs-fsck.adoc)

Nếu nhận một tệp `.png` mà mở ra là vài dòng `version`, `oid`, `size`, đừng sửa vài dòng đó thành một ảnh mới. Trước hết xác định đó có phải pointer của đúng commit và máy nhận có thiếu bước lấy nội dung LFS không. Chỉ truy cập dịch vụ đã được nhóm cấu hình/cấp quyền; không tải “asset thay thế” ngẫu nhiên rồi coi là đã phục hồi bản cũ.

## 5. Phối hợp và phục hồi theo gói thay đổi

### 5.1. Gói bàn giao tối thiểu

Một yêu cầu tích hợp nên có:

| Mục | Ví dụ cụ thể |
| --- | --- |
| Ý định | Đổi dấu hiệu vật phẩm để phân biệt với vật cản |
| Phạm vi | Ảnh, manifest hash và một dòng mô tả; không đổi luật thu thập |
| Mốc nguồn | Commit gốc của nhánh và commit cần xem |
| Kiểm tra kỹ thuật | LFS có nội dung; manifest khớp; ca thu thập/kết thúc không đổi |
| Kiểm tra trình bày | Chụp cùng cảnh và xác nhận tương phản theo điều kiện thử |
| Hạn chế | Chưa thử trên máy cảm ứng hoặc chưa kiểm tra người mù màu |

Tên tệp mới không chứng minh tài nguyên mới tốt hơn. Với ảnh, âm hoặc mô hình, nhóm cần bằng chứng phù hợp với công dụng: nghe, nhìn, import và thử trong tình huống thực. Một diff pointer chỉ xác nhận dữ liệu đã khác.

### 5.2. Giải quyết xung đột không chỉ là xóa dấu đánh dấu

Với xung đột văn bản:

1. Giữ lại ý định của mỗi phía và trạng thái tệp hiện tại.
2. Đọc phần nền chung và hai thay đổi.
3. Quyết định nội dung kết hợp theo luật, schema và ranh giới trách nhiệm.
4. Chạy parser hoặc test phù hợp.
5. Mở dự án và thử hành vi liên quan sau tích hợp.

Một scene hoặc JSON có thể parse được nhưng vẫn tham chiếu tài nguyên sai. Không đánh dấu “đã giải quyết” chỉ vì editor hết gạch đỏ.

Với nhị phân, thường không có dấu xung đột bên trong ảnh. Cần kiểm tra bằng công cụ tạo nội dung, bảo toàn bản cần đối chiếu và thống nhất ai thực hiện bản tổng hợp. Chính sách lock hoặc phân chia trách nhiệm nhằm giảm xung đột, không thay thế việc nghiệm thu sau tích hợp.

### 5.3. Hoàn tác có thể tạo một thay đổi mới

Với commit đã được chia sẻ, một lựa chọn thường phù hợp là tạo commit đảo tác dụng bằng `git revert`, thay vì tự ý viết lại lịch sử chung. Revert cũng có thể xung đột nếu các thay đổi sau phụ thuộc vào phần bị đảo; phải kiểm tra lại. Nó không sửa các thay đổi chưa commit và không làm bí mật từng chia sẻ biến mất. [Git: git-revert](https://git-scm.com/docs/git-revert)

Trong dự án thật, không sao chép lệnh hoàn tác với một mã commit chưa được xác định. Hãy ghi rõ “phục hồi hành vi nào”, giữ phần chưa lưu an toàn rồi chọn cách thực hiện.

## 6. Ví dụ hoàn chỉnh: kho nguyên mẫu “Ngôi sao ba bước”

### 6.1. Câu hỏi và tiêu chí

Đây là phòng thực hành giả định, chạy **hoàn toàn local**, không thêm remote, không push và không khóa tài nguyên trên dịch vụ. Nó minh họa một snapshot gồm:

- Mã luật JavaScript.
- Dữ liệu màn JSON.
- PNG nhị phân dùng LFS.
- Hash dự kiến của tài nguyên trong dữ liệu màn.
- Quy tắc ignore và thuộc tính tệp.

Luật minh họa: nhân vật đi trên bốn ô `0..3`, bắt đầu ở 0, có ba bước hợp lệ; nhặt sao khi đến ô 1 và thắng khi đến ô 3 đã có sao. Đi ra ngoài bị từ chối và không mất bước. Nếu dùng hết bước mà chưa thắng thì thua; thắng ở đúng bước cuối được ưu tiên. Ảnh chỉ là một pixel màu dùng làm tài nguyên kiểm tra, không phải một bộ hình game hoàn chỉnh.

Sản phẩm đầu ra là một kho mới có hai phiên bản tài nguyên, hai mốc chơi thử và một commit hoàn tác. Chương trình kiểm tra byte và chạy lõi luật bằng dòng lệnh; chưa có renderer. Nó không xác nhận khả năng hiển thị trong engine hoặc giấy phép của các asset trong dự án khác.

### 6.2. Điều kiện chạy và vùng an toàn

Cần Git, Git LFS và Node.js có hỗ trợ ES module. Mở **Git Bash** trên Windows hoặc Bash trên Linux/macOS; đây không phải cú pháp PowerShell. Dùng một phiên shell thực hành riêng. Tệp ví dụ không tải package và không cần Internet khi ba công cụ đã được cài.

Kiểm tra công cụ trước:

```bash
git --version
git lfs version
node --version
```

Khối sau tạo thư mục tạm **mới**, in vị trí rồi chỉ làm việc tại đó. Không đổi `lab` thành đường dẫn dự án đang làm. Không chạy trên một kho đã có dữ liệu. Nếu một lệnh lỗi, dừng ở lỗi đó; không bỏ qua để tiếp tục commit.

```bash
set -eu
lab="$(mktemp -d "${TMPDIR:-/tmp}/game-vcs-lab.XXXXXX")"
cd "$lab"
printf 'LAB=%s\n' "$PWD"
git init -b main
# Danh tính minh họa, chỉ trong kho thực hành mới này.
git config --local user.name "Game VCS Lab"
git config --local user.email "game-vcs-lab@example.invalid"
git config --local commit.gpgsign false
git lfs install --local
mkdir -p src levels assets .cache

cat > .gitignore <<'IGNORE'
/.cache/
/build/
/dist/
/node_modules/
*.log
IGNORE

cat > .gitattributes <<'ATTR'
* text=auto
*.mjs text eol=lf
*.json text eol=lf
*.md text eol=lf
ATTR

git lfs track "assets/star.png"
printf 'temporary import cache\n' > .cache/import.db

node --input-type=module <<'ASSET'
import { writeFileSync } from 'node:fs';
const base64 = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP4f43hPwAHggLVDU4lgAAAAABJRU5ErkJggg==';
writeFileSync('assets/star.png', Buffer.from(base64, 'base64'));
ASSET

cat > levels/demo.json <<'LEVEL'
{
  "schema": 1,
  "length": 4,
  "steps": 3,
  "starAt": 1,
  "exitAt": 3,
  "assetSha256": "cd7050c3180a8a9e3af39206c85d332ef97be853fbe17dcdd3ada347cb568bcc"
}
LEVEL

cat > src/play.mjs <<'PROGRAM'
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import assert from 'node:assert/strict';

function validate(level) {
  assert.equal(level.schema, 1, 'Unsupported level schema');
  for (const key of ['length', 'steps', 'starAt', 'exitAt']) {
    assert.ok(Number.isSafeInteger(level[key]), `Invalid ${key}`);
  }
  assert.ok(level.length >= 2 && level.length <= 100);
  assert.ok(level.steps >= 1 && level.steps <= 100);
  assert.ok(level.starAt > 0 && level.starAt < level.length);
  assert.ok(level.exitAt > 0 && level.exitAt < level.length);
  assert.match(level.assetSha256, /^[0-9a-f]{64}$/);
}

function play(level, commands) {
  validate(level);
  let state = { x: 0, left: level.steps, hasStar: false, phase: 'playing' };
  const trace = [];
  for (const command of commands) {
    let reason;
    if (state.phase !== 'playing') reason = 'finished';
    else if (command !== 'left' && command !== 'right') reason = 'unknown';
    else {
      const nextX = state.x + (command === 'right' ? 1 : -1);
      if (nextX < 0 || nextX >= level.length) reason = 'outside';
      else {
        const left = state.left - 1;
        const hasStar = state.hasStar || nextX === level.starAt;
        const phase = nextX === level.exitAt && hasStar ? 'won'
          : left === 0 ? 'lost' : 'playing';
        state = { x: nextX, left, hasStar, phase };
        reason = 'accepted';
      }
    }
    trace.push({ command, reason, ...state });
  }
  return { state: { ...state }, trace };
}

const level = JSON.parse(readFileSync(new URL('../levels/demo.json', import.meta.url), 'utf8'));
validate(level);
const image = readFileSync(new URL('../assets/star.png', import.meta.url));
assert.ok(image.subarray(0, 8).equals(Buffer.from([137, 80, 78, 71, 13, 10, 26, 10])),
  'Expected PNG bytes, not an LFS pointer');
const sha = createHash('sha256').update(image).digest('hex');
assert.equal(sha, level.assetSha256, 'Asset and level belong to different snapshots');

const success = play(level, ['left', 'right', 'right', 'right', 'right']);
assert.deepEqual(success.state, { x: 3, left: 0, hasStar: true, phase: 'won' });
assert.equal(success.trace[0].reason, 'outside');
assert.equal(success.trace[0].left, 3);
assert.equal(success.trace.at(-1).reason, 'finished');
const failure = play(level, ['right', 'left', 'right']);
assert.equal(failure.state.phase, 'lost');
const unknown = play(level, ['jump']);
assert.equal(unknown.state.left, 3);
assert.equal(unknown.trace[0].reason, 'unknown');
console.log(JSON.stringify({ imageBytes: image.length, assetSha256: sha,
  final: success.state, checks: 'PASS' }, null, 2));
PROGRAM

node src/play.mjs
git status --short
git check-ignore -v -- .cache/import.db
git check-attr filter diff merge text -- assets/star.png

git add -- .gitignore .gitattributes src/play.mjs levels/demo.json assets/star.png
git diff --cached --stat
git diff --cached -- levels/demo.json .gitattributes
# Chi xem pointer trong index; khong ghi de PNG trong working tree.
git show :assets/star.png

git commit -m "Add reproducible three-step prototype with LFS asset"
git tag playtest-v1
git lfs ls-files
git lfs fsck --dry-run
git status --short
```

Ở lần đầu, chương trình phải báo `imageBytes: 70`, hash bắt đầu bằng `cd7050c3`, trạng thái thắng ở ô 3 với `left: 0` và `checks: "PASS"`. Git phải bỏ qua `.cache/import.db`. File đó vẫn có trên đĩa, nhưng không thuộc commit. Sau commit, `git show HEAD:assets/star.png` phải cho pointer có `size 70`, còn chương trình vẫn đọc 70 byte PNG trong working tree.

Điều quan trọng không phải mã commit cụ thể, vì thông tin commit giữa các lần thực hành có thể khác. Điều cần giữ là quan hệ: **mã luật + JSON + pointer + byte ảnh** tạo thành một tập đã được kiểm tra.

### 6.3. Đổi tài nguyên trên một nhánh và cập nhật dữ liệu liên quan

Tiếp tục trong đúng thư mục `LAB` vừa in, không chạy lại khối khởi tạo:

```bash
git switch -c art/blue-star

node --input-type=module <<'CHANGE'
import { readFileSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
const base64 = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGNgaPj/HwAEggJ/59habAAAAABJRU5ErkJggg==';
const image = Buffer.from(base64, 'base64');
writeFileSync('assets/star.png', image);
const level = JSON.parse(readFileSync('levels/demo.json', 'utf8'));
level.assetSha256 = createHash('sha256').update(image).digest('hex');
writeFileSync('levels/demo.json', JSON.stringify(level, null, 2) + '\n');
CHANGE

node src/play.mjs
git diff --stat
git diff -- levels/demo.json
git add -- assets/star.png levels/demo.json
git diff --cached -- assets/star.png levels/demo.json
git commit -m "Keep blue star asset and level fingerprint together"

git switch main
git merge --ff-only art/blue-star
git tag playtest-blue
node src/play.mjs
git lfs fsck --dry-run
git log --oneline --decorate --all -6
```

Lần này hash phải bắt đầu bằng `a3ddde27`, nhưng kết quả luật vẫn giống bản đầu. Cả ảnh và hash được commit cùng nhau. Nếu chỉ thay ảnh mà quên JSON, chương trình phải báo lỗi snapshot thay vì lặng lẽ cho qua.

`--ff-only` ở đây phù hợp vì phòng thực hành chỉ có một dòng thay đổi mới trên nhánh tính năng. Nếu lệnh không thể fast-forward trong tình huống khác, đó là tín hiệu phải xem lịch sử và quyết định cách tích hợp; không chuyển sang một lệnh cưỡng ép để đạt kết quả bề ngoài.

### 6.4. Thử một hoàn tác không viết lại lịch sử

Chỉ với kho thực hành này, nơi `HEAD` đúng là commit đổi ảnh vừa tạo và không có thay đổi chưa lưu:

```bash
git status --short
git revert --no-edit HEAD
node src/play.mjs
git lfs fsck --dry-run
git log --oneline --decorate --all -6
```

Một commit mới đảo đồng thời ảnh và hash. Chương trình lại báo hash của bản vàng `cd7050c3`, không phải lỗi lệch snapshot. Tag `playtest-blue` vẫn chỉ mốc xanh; `main` nay chỉ mốc hoàn tác. Không có lời hứa rằng đảo một commit bất kỳ trong dự án thật luôn đơn giản như thế: ví dụ đã cố tình dùng một thay đổi độc lập và chưa có phụ thuộc phía sau.

### 6.5. Vì sao chọn thiết kế này?

- **Ảnh chỉ một pixel:** giảm dữ liệu để người học nhìn rõ cơ chế pointer, không lẫn với công cụ vẽ hoặc render. Dùng LFS cho 70 byte là để trình diễn, không phải tối ưu dung lượng thực tế.
- **Hash trong JSON:** tạo một ràng buộc dễ kiểm tra giữa dữ liệu màn và tài nguyên. Đây là ràng buộc dạy học riêng, không phải yêu cầu mọi engine phải lưu thêm hash thủ công.
- **Ảnh và manifest cùng commit:** chứng minh thay đổi theo ý nghĩa khác với thay đổi theo loại tệp.
- **Kiểm tra thắng ở bước cuối:** giữ một ca gameplay đủ cụ thể để phát hiện mã hoặc cấu hình bị đổi ngoài phạm vi.
- **Không remote:** tách việc học snapshot và nội dung LFS khỏi xác thực, chi phí và gửi dữ liệu ra ngoài. Phòng thực hành không chứng minh dịch vụ chung đã nhận asset.

### 6.6. Ngoại lệ và giới hạn phải nhận ra

| Tình huống | Kết quả mong đợi | Cách xử lý |
| --- | --- | --- |
| Máy chưa có Git LFS | Lệnh kiểm tra công cụ thất bại | Cài theo hướng dẫn chính thức; chưa tạo commit asset trước khi thống nhất LFS |
| PNG trong working tree là pointer | Kiểm tra chữ ký PNG thất bại | Xem thiết lập và việc materialize nội dung LFS của đúng commit |
| Chỉ đổi PNG, chưa đổi JSON | Kiểm tra SHA-256 thất bại | Xem ý định thay đổi; cập nhật tập tệp nhất quán, không xóa kiểm tra để che lỗi |
| Chỉ đổi JSON sang hash khác | Cũng thất bại | Kiểm tra đang tham chiếu asset nào; không coi JSON parse thành công là đủ |
| Cache được add vì mẫu ignore sai | `status`/diff có đường dẫn ngoài dự kiến | Sửa chính sách có phạm vi và xem lại phần stage trước commit |
| `--ff-only` không đạt | Tích hợp dừng | Đọc lịch sử; giữ thay đổi của cả hai phía rồi chọn workflow phù hợp |
| LFS kiểm tra đúng nhưng hình bị sai màu | Kiểm tra lưu trữ có thể vẫn đạt | Kiểm tra nội dung bằng công cụ xem/engine; đây là loại nghiệm thu khác |

Hash kiểm tra byte chứ không chứng minh hình đẹp, âm thanh phù hợp hay tài nguyên được phép phân phối. Các ca test luật cũng không chứng minh ai đó thực sự thấy và hiểu vật phẩm trên màn hình.

## 7. Từ phòng thực hành tới kho của một nhóm game

### 7.1. Thiết lập ranh giới trước khi đưa dữ liệu lớn vào

Trước commit tài nguyên đầu tiên của dự án, hãy ghi một chính sách ngắn:

- Những thư mục chứa nguồn, bản xuất trung gian và artifact.
- Kiểu nào đi vào Git thường, kiểu nào đi vào LFS, và lý do.
- Metadata nào phải đi cùng asset.
- Cách xử lý tài nguyên không thể merge, ai được nhận lock và lúc nào trả lock.
- Toolchain/engine nào được dùng để kiểm tra import.
- Điều kiện trước khi gọi một mốc là có thể bàn giao.

Chính sách phải đủ cụ thể để một người mới biết mình cần commit tệp nào, không chỉ có khẩu hiệu “hãy dùng Git cẩn thận”.

### 7.2. Kiểm tra từ một môi trường nhận mới

Khi làm việc với một remote đã được cấp quyền, thử trên một bản nhận mới là bước quan trọng. Người nhận cần:

1. Biết commit hoặc tag được yêu cầu, không chỉ tên nhánh có thể đã tiến lên.
2. Có công cụ và phụ thuộc đúng điều kiện.
3. Có đủ byte asset LFS, không chỉ pointer.
4. Tái tạo cache/import từ nguồn đã theo dõi.
5. Chạy ca mẫu và các kiểm tra bổ sung đúng phạm vi.
6. Ghi lỗi nếu thiếu dữ liệu; không lấy cache riêng của người gửi để che thiếu đầu vào.

Không mặc định một ZIP từ giao diện dịch vụ có cùng cách materialize LFS với một bản clone chuẩn. Cần kiểm tra cơ chế cung cấp nội dung của chính dịch vụ và tệp thực sự được nhận. Tương tự, một Git bundle hay bản sao chỉ phần lịch sử Git không tự bảo đảm đã sao lưu mọi đối tượng LFS cần phục hồi.

### 7.3. Sao lưu và lưu lịch sử là hai bài toán liên quan

Git giúp theo dõi lịch sử; hệ thống sao lưu còn phải tính tới nơi lưu byte LFS, quyền truy cập và khả năng phục hồi. Có một ổ đĩa duy nhất chứa `.git` và `.git/lfs` không phải chiến lược phục hồi độc lập.

Với artifact phát hành, giữ liên kết tới nguồn và cấu hình build. Với tài nguyên mua/thuê, giữ điều kiện sử dụng theo chính sách của nhóm; có tệp trong Git không tự cấp quyền chia sẻ công khai.

## Lỗi thường gặp và cách sửa

| Cách làm sai hoặc biểu hiện | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Commit ngay sau khi sửa tiếp một tệp đã stage | Index vẫn giữ nội dung cũ; bản đã thử trong working tree khác snapshot gửi đi | Xem cả diff chưa stage và diff đã stage; chọn lại đúng phần cần đưa vào commit rồi kiểm tra tập đã chọn |
| Thêm mẫu ignore rồi cho rằng cache hoặc token đã biến mất khỏi lịch sử | Ignore chủ yếu tác động tới tệp chưa theo dõi; dữ liệu đã commit vẫn có thể được nhận | Kiểm tra trạng thái theo dõi và phạm vi chia sẻ; xử lý dữ liệu nhạy cảm theo quy trình riêng, không coi ignore là thu hồi |
| Chỉ giao pointer LFS rồi báo asset đã đủ | Pointer mô tả OID/kích thước, không mang byte ảnh; máy gửi có cache không chứng minh máy nhận có nội dung | Kiểm tra đúng mốc và thuộc tính, lấy đúng đối tượng qua dịch vụ được cấp quyền, rồi đối chiếu hash và chạy dự án |
| Dùng LFS như một công cụ tự merge tranh gốc | Lưu nhiều phiên bản không quyết định được lớp tranh nào phải giữ; dễ làm mất công sức một phía | Giữ hai bản cần đối chiếu, phối hợp người sở hữu và tổng hợp bằng công cụ nội dung; kiểm tra cả metadata sau tích hợp |
| Commit ảnh và pivot hoặc manifest ở hai mốc không tương thích | Snapshot trung gian có thể parse nhưng render sai hoặc không qua kiểm tra hash | Chọn tập tệp theo một thay đổi hành vi, bao gồm ảnh, thông số import và dữ liệu liên quan; chạy kiểm tra trên cả tập |
| Chạy hoàn tác trên workspace đang có chỉnh sửa chưa được bảo toàn | Thao tác có thể bị chặn hoặc làm việc phân biệt thay đổi cũ/mới khó hơn; ảnh và metadata có thể lệch | Ghi nhận phạm vi, bảo toàn thay đổi chưa commit bằng cách phù hợp, xác định đúng commit và phụ thuộc rồi mới thực hiện kế hoạch phục hồi |
| Dùng status sạch hoặc test luật PASS thay cho nghiệm thu toàn bộ | Các tệp bị ignore, dữ liệu LFS ở dịch vụ chung, hình ảnh và điều kiện sử dụng chưa được chứng minh | Kiểm tra riêng nguồn, byte tài nguyên, import/trình bày, hành vi và khả năng nhận từ môi trường khác; báo rõ phần chưa thử |

## Bài thực hành

### Bài 1. Chọn đúng tập theo dõi

Một nguyên mẫu có các tệp:

| Đường dẫn | Dữ kiện |
| --- | --- |
| `src/door.mjs` | Mã do nhóm viết |
| `levels/lab.json` | Dữ liệu màn do thiết kế sửa |
| `art/source/door.psd` | Tranh gốc nhiều lớp, không sinh lại được từ PNG |
| `assets/door.png` | Bản xuất đang được game dùng; nhóm chưa có quy trình xuất tự động |
| `.cache/door-preview.bin` | Xóa được và tái tạo từ nguồn |
| `assets/door.import-settings.json` | Pivot và cách cắt sprite cần giữ giữa các máy |
| `build/demo.zip` | Bản phân phối của buổi thử P03 |
| `.env` | Chứa token của một dịch vụ nội bộ |

Đề xuất Git thường/LFS/ignore/kho artifact hoặc cơ chế bí mật. Với lựa chọn cần thêm giả định, ghi rõ câu hỏi cần hỏi. Nêu hai quan hệ tệp phải kiểm tra cùng nhau.

### Bài 2. Đọc staging trước khi commit

Ở đầu bài, `HEAD` có `speed = 4` trong `src/player.mjs`. Bạn đổi thành 5, chạy `git add src/player.mjs`, rồi tiếp tục đổi thành 6. Không có tệp khác thay đổi.

1. `git diff` và `git diff --cached` đang nói về hai thay đổi nào?
2. Nếu commit ngay, snapshot ghi speed nào?
3. Nếu mục tiêu đúng là 6, cần chọn và kiểm tra lại phần nào trước commit?

Không yêu cầu xóa hoặc hoàn tác nội dung nào trong bài này.

### Bài 3. Chẩn đoán bàn giao thiếu asset

Nhóm bàn giao commit K19 gồm mã, dữ liệu JSON và pointer LFS trỏ tới một PNG. Máy gửi chạy tốt. Máy nhận mở `assets/item.png` thấy ba dòng pointer; chương trình kiểm tra chữ ký báo lỗi. Một người đề nghị “xóa assert rồi import lại”.

Lập chuỗi kiểm tra tối thiểu để phân biệt:

- Sai commit.
- Chưa có công cụ/filter LFS.
- Chưa có nội dung tương ứng trên máy nhận hoặc dịch vụ chung không cung cấp được.
- Byte ảnh thật đã có nhưng nội dung trình bày vẫn không đạt.

Đầu ra là bảng “bằng chứng cần xem → kết luận được phép → bước tiếp theo”, không phải danh sách lệnh cưỡng ép.

### Bài 4. Phục hồi một gói hình ảnh mà vẫn giữ thay đổi thiết kế

Trong game giả định “Cổng Mây”, hash hA và hB dưới đây là **ký hiệu của hai SHA-256 đã được nhóm ghi đầy đủ**, không phải chuỗi hash để chép vào chương trình. Một lần mở cửa hợp lệ trừ energy bằng openCost; nếu không đủ energy thì không đổi trạng thái.

| Mốc hoặc nơi giữ dữ liệu | Ảnh và pointer LFS | Dữ liệu màn |
| --- | --- | --- |
| R20, mốc đã nghiệm thu | Ảnh A, OID hA | iconHash=hA, pivot=[8,8], openCost=2 |
| R21, commit thay hình đã chia sẻ | Ảnh B, OID hB | iconHash=hB, pivot=[6,8], openCost=2 |
| Working tree của bạn, đang trên R21 | Ảnh B chưa sửa thêm | Chỉ openCost được thiết kế sửa thành 3, chưa stage hoặc commit |

Chơi thử cho thấy ảnh B không đạt; yêu cầu là quay lại ảnh A cùng pivot của A, **giữ openCost=3** và không viết lại lịch sử chung. Máy bạn hiện chỉ có byte B; dịch vụ LFS được nhóm cấp quyền lưu cả A và B. Không có thay đổi mã hay tệp khác.

Nộp: (a) trạng thái đích của ảnh, pointer và ba trường dữ liệu; (b) kế hoạch bảo toàn phần chưa commit trước khi phục hồi; (c) thứ tự lấy đủ đầu vào, kiểm tra và tích hợp một mốc sửa mới; (d) ít nhất bốn bằng chứng nghiệm thu, bao gồm ca energy=5 và hai lần yêu cầu mở hai cửa khác nhau. Không yêu cầu chạy lệnh trên kho thật. Không được xóa assert, ghi đè dữ liệu đang sửa hoặc giả định pointer tự có byte ảnh.

<details>
<summary>Gợi ý đối chiếu Bài thực hành 1–4</summary>

**Bài 1.** Một phương án hợp lý:

| Đường dẫn | Quyết định đề xuất và lý do |
| --- | --- |
| `src/door.mjs` | Git thường: mã văn bản cần diff/test |
| `levels/lab.json` | Git thường: dữ liệu thiết kế cần version và validation |
| `art/source/door.psd` | Cân nhắc LFS và quy trình sở hữu/lock: là nguồn nhị phân quan trọng, không merge văn bản |
| `assets/door.png` | Theo dõi ở cơ chế đã chọn, có thể LFS: hiện chưa có bước xuất tái lập nên vẫn là đầu vào cần bàn giao |
| `.cache/door-preview.bin` | Ignore nếu thử từ đầu xác nhận tái tạo đúng |
| `assets/door.import-settings.json` | Git thường và đi cùng ảnh: thông số này ảnh hưởng cách dùng tài nguyên |
| `build/demo.zip` | Kho artifact, gắn với P03, commit và điều kiện build; không mặc định đưa vào kho nguồn |
| `.env` | Cơ chế bí mật riêng, không commit token; có thể có tệp mẫu không chứa bí mật |

Cần hỏi kích thước/tần suất sửa và dịch vụ LFS của PSD/PNG, nhưng không được trì hoãn việc bảo toàn nguồn tranh. Hai quan hệ rõ nhất là ảnh với thiết lập import, và dữ liệu màn với tên/tài nguyên mà nó tham chiếu. Nếu sau này có công cụ xuất PNG xác định được, nhóm có thể đổi chính sách theo một thay đổi riêng; không tự bỏ tệp đang là đầu vào duy nhất.

**Bài 2.** Diff chưa stage là `5 → 6`; diff đã stage so với HEAD là `4 → 5`. Commit ngay sẽ ghi 5, vì index chứa nội dung đã chọn lúc add. Nếu mục tiêu là 6, chọn lại thay đổi hiện tại của tệp, xem diff đã stage thành `4 → 6`, rồi chạy ca liên quan. Không cần dùng lệnh xóa thay đổi để giải bài.

**Bài 3.** Một bảng xử lý:

| Bằng chứng | Kết luận được phép | Bước tiếp theo |
| --- | --- | --- |
| Mã commit đang checkout so với K19 và đường dẫn pointer | Có đang xem đúng snapshot được giao không | Chốt mốc đúng trước khi chẩn đoán nội dung |
| Phiên bản LFS, thuộc tính áp vào đường dẫn và cấu hình/filter của kho | Công cụ có được thiết lập để giải pointer không | Thiết lập theo chính sách của kho, không sửa pointer bằng tay |
| Kết quả lấy đối tượng đúng OID từ dịch vụ đã cấp quyền, lỗi truy cập/thiếu đối tượng và kiểm tra cục bộ | Máy nhận có thật sự có nội dung cần thiết hay chưa | Phối hợp người quản lý kho nếu nội dung chưa được cung cấp; không lấy một ảnh khác thế vào |
| Tệp PNG thực có chữ ký và hash khớp | Byte của snapshot đã đủ và đúng quan hệ kiểm tra | Import và xem trong ngữ cảnh game |
| Ảnh đúng byte nhưng sai pivot, bị che hoặc khó đọc | Vấn đề trình bày/thiết kế, không phải thiếu LFS | Tạo thay đổi nội dung có nghiệm thu phù hợp |

Xóa assert sẽ che dấu một điều kiện đầu vào đang sai, không hoàn thành bàn giao. Người nhận cũng không thể kết luận máy gửi đã đồng bộ LFS chỉ vì trên máy gửi đang có đối tượng cục bộ.

**Bài 4.** Trạng thái đích phải là một tập nhất quán:

| Thành phần | Giá trị đích và lý do |
| --- | --- |
| Byte ảnh và pointer | Ảnh A đúng OID hA; khôi phục cả đối tượng nhị phân, không đổi tên B thành A |
| iconHash | hA, khớp byte ảnh A |
| pivot | [8,8], thông số của A đã được nghiệm thu ở R20 |
| openCost | 3, bảo toàn ý định thiết kế chưa commit |
| Lịch sử | Giữ R21, thêm mốc phục hồi/sửa mới đã được rà soát; không tự viết lại lịch sử chung |

Trước hết xem phần chưa stage, phần đã stage và trạng thái tệp để xác nhận đúng phạm vi đã nêu. Bảo toàn bản thay đổi openCost=3 bằng cơ chế của nhóm, chẳng hạn một patch/bản sao đã đối chiếu hoặc nhánh/commit riêng, rồi kiểm tra có thể áp dụng lại; không chỉ ghi nhớ con số. Không chạy revert trực tiếp trên workspace bẩn và không lấy việc lệnh chưa chạy được làm lý do xóa chỉnh sửa.

Khi phần chưa commit đã an toàn, đối chiếu R20/R21 và phụ thuộc để lập thay đổi phục hồi tương ứng. Trong bài giả định này, R21 chỉ đổi hình và thông số của hình, nên có thể dùng một thay đổi đảo tác dụng đã rà soát rồi áp lại openCost=3, hoặc tạo một thay đổi sửa rõ ràng đạt cùng tập đích. Nếu file JSON xung đột, giải theo từng trường với ý nghĩa nêu ở bảng, không chọn cả file của một phía. Lấy byte A đúng OID từ dịch vụ LFS đã cấp quyền trước bước chạy. Xem lại diff đã stage để ảnh, hash và pivot đi cùng nhau; giữ thay đổi cost có dấu vết riêng hoặc cùng gói sửa đã được thống nhất. Chỉ tích hợp sau kiểm tra, không cưỡng ép đẩy lịch sử.

Các bằng chứng tối thiểu gồm:

1. **Bảo toàn công sức:** đối chiếu bản giữ và diff cuối xác nhận openCost vẫn là 3, không có tệp ngoài phạm vi bị sửa hoặc mất.
2. **Đúng tài nguyên:** pointer đích ghi hA/kích thước tương ứng, byte PNG thật có hash hA và được nhận ở môi trường kiểm tra; pointer hA với byte B là FAIL.
3. **Đúng quan hệ dữ liệu:** parser/schema đạt; iconHash=hA và pivot=[8,8]; mở đúng cảnh để xem vị trí ảnh sau import, vì hash không kiểm tra pivot bằng mắt.
4. **Đúng luật đang giữ:** bắt đầu energy=5, mở cửa thứ nhất hợp lệ thì còn 2; yêu cầu mở cửa khác với cost=3 bị từ chối và vẫn còn 2. Nếu còn 3 sau lần đầu hoặc bị trừ xuống âm ở lần sau thì không đạt.
5. **Bàn giao có thể nhận:** ghi mốc sửa, điều kiện công cụ và kết quả; từ môi trường nhận phù hợp kiểm tra nguồn, LFS và ca chạy. Máy sửa chạy tốt chưa tự chứng minh dịch vụ chung đã có đủ đối tượng.


</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng một tệp có thể vừa xuất hiện ở phần đã stage vừa còn thay đổi chưa stage?
2. Một PNG nằm trong Git LFS có tự được khóa và hòa trộn nội dung khi hai họa sĩ sửa đồng thời không? Vì sao?
3. Vì sao một bản sao chỉ có lịch sử Git hoặc một bundle chưa đủ chứng minh có thể phục hồi dự án dùng LFS?
4. Tệp nào do editor sinh ra cũng nên ignore có đúng không? Hãy nêu một tiêu chí phân biệt metadata cần giữ với cache.
5. Nếu hash byte ảnh và test luật đều đạt nhưng pivot bị sai, có thể gọi gói bàn giao là đã nghiệm thu không? Vì sao?
6. Tại sao revert một commit đã chia sẻ không đồng nghĩa với xóa commit đó, khôi phục mọi chỉnh sửa chưa commit hoặc thu hồi bí mật từng chia sẻ?

<details>
<summary>Gợi ý đối chiếu Câu hỏi tự kiểm tra 1–6</summary>

1. Index giữ nội dung đã chọn tại lần add, còn working tree có thể đã được sửa tiếp. Hai lớp diff có mốc so sánh khác nhau; phải xem cả hai để biết snapshot tiếp theo thật sự chứa gì.
2. Không. LFS lưu byte riêng và pointer trong Git; lock cần dịch vụ/cấu hình hỗ trợ và quy ước cộng tác. Ngay cả có lock, nội dung tranh vẫn cần công cụ và quyết định của người làm nội dung, không trở thành văn bản merge tự động.
3. Git có thể chỉ giữ pointer; các đối tượng LFS là một phần dữ liệu khác cần có đúng byte, quyền truy cập và khả năng lấy lại. Phải kiểm tra phạm vi bản sao và diễn tập nhận/khôi phục, không suy ra từ việc xem được commit.
4. Không. Metadata mang ID hoặc thiết lập import cần thiết để giữ liên kết và cách dùng asset có thể là đầu vào chuẩn; cache chỉ nên bỏ khi tái tạo được từ nguồn đã giữ. Việc “do máy tạo” không đủ để quyết định.
5. Chưa. Hash xác nhận byte, test luật xác nhận hành vi mà test đã bao phủ; cả hai không xác nhận cách ảnh được đặt và đọc trong cảnh. Cần kiểm tra import/trình bày với pivot đúng và báo rõ điều kiện đã thử.
6. Revert ghi thêm thay đổi đảo tác dụng của commit được chọn và vẫn có thể cần giải xung đột. Lịch sử cũ vẫn tồn tại; phần chưa commit cần được bảo vệ riêng và bí mật đã lộ cần xử lý quyền/thu hồi theo quy trình khác.

</details>

## Checklist nghiệm thu phiên bản mã và tài nguyên

- [ ] Ghi rõ hành vi thay đổi, mốc gốc và tập tệp dự kiến trước khi chuẩn bị commit.
- [ ] Phân loại nguồn, metadata, cache, artifact và bí mật theo vai trò thực tế.
- [ ] Kiểm tra cả thay đổi chưa stage và diff đã stage, không dựa vào một màu status.
- [ ] Đối chiếu quy tắc ignore với trạng thái theo dõi, không bỏ nhầm tài nguyên cần nhận.
- [ ] Kiểm tra thuộc tính văn bản và LFS trên đúng đường dẫn, không chuẩn hóa nhị phân như text.
- [ ] Xác nhận pointer, kích thước, hash và byte LFS của mốc cần kiểm tra tương ứng nhau.
- [ ] Giữ ảnh, metadata import và dữ liệu tham chiếu trong một tập snapshot nhất quán.
- [ ] Chạy ca gameplay chính, trường hợp biên và kiểm tra trình bày sau import với phạm vi được ghi rõ.
- [ ] Bảo toàn phần chưa commit và ý định hai phía trước khi tích hợp hoặc phục hồi.
- [ ] Kiểm tra khả năng nhận/tái tạo ở môi trường khác, không dùng cache người gửi làm bằng chứng đủ.
- [ ] Ghi hạn chế thử, điều kiện sử dụng tài nguyên và mốc artifact; không đưa bí mật vào gói nguồn.

## Ghi nhớ khi chốt một thay đổi

Một gói phiên bản dùng được cho game cần nối **ý định → tập tệp → snapshot → nội dung tài nguyên → bằng chứng chạy**. Diff văn bản, pointer LFS, ảnh xem trước và test gameplay trả lời những câu hỏi khác nhau; không dùng một loại bằng chứng thay tất cả các loại còn lại.

Trước khi commit, biết mình đang chọn nội dung nào. Trước khi tích hợp, biết phần nào có thể merge và phần nào cần người chịu trách nhiệm. Trước khi bàn giao, xác nhận người nhận có thể có đủ đầu vào của đúng mốc. Trước khi hoàn tác, xác định dữ liệu chưa lưu và phụ thuộc cần bảo vệ.

## Tài liệu tham khảo

- [Pro Git — Recording Changes to the Repository](https://git-scm.com/book/en/v2/Git-Basics-Recording-Changes-to-the-Repository): đối chiếu working tree, index và commit khi kiểm tra nội dung sắp ghi.
- [Git — gitignore](https://git-scm.com/docs/gitignore): tra phạm vi ignore, mẫu đường dẫn và sự khác biệt với tệp đã được theo dõi.
- [Git — gitattributes](https://git-scm.com/docs/gitattributes): tra thuộc tính text, kết thúc dòng và quy tắc xử lý theo đường dẫn.
- [Git LFS — Getting Started](https://git-lfs.com/): xem luồng cài đặt, track và lưu `.gitattributes`; lưu ý track không tự chuyển lịch sử cũ.
- [Git LFS — Specification](https://github.com/git-lfs/git-lfs/blob/main/docs/spec.md): đối chiếu pointer, hash, kích thước và quan hệ với byte tài nguyên.
- [Git LFS — git-lfs-install](https://github.com/git-lfs/git-lfs/blob/main/docs/man/git-lfs-install.adoc): tra phạm vi `--local` và cách xử lý tích hợp hook.
- [Git LFS — git-lfs-fsck](https://github.com/git-lfs/git-lfs/blob/main/docs/man/git-lfs-fsck.adoc): tra phạm vi kiểm tra và ý nghĩa `--dry-run`.
- [Git LFS — git-lfs-lock](https://github.com/git-lfs/git-lfs/blob/main/docs/man/git-lfs-lock.adoc): tra cơ chế khóa trên máy chủ LFS và điều kiện dùng trong cộng tác.
- [Godot Engine — Version control systems](https://docs.godotengine.org/en/stable/tutorials/best_practices/version_control_systems.html): tham khảo chính sách cache và dữ liệu phiên bản theo engine, không dùng mẫu của phiên bản khác một cách máy móc.
- [Git — git-revert](https://git-scm.com/docs/git-revert): tìm hiểu cách ghi commit đảo tác dụng và các trường hợp cần giải quyết xung đột.
