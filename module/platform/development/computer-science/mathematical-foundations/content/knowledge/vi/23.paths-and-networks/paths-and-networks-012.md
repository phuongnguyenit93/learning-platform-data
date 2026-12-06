# Phủ đỉnh, ghép cặp và các quan hệ cực tiểu–cực đại

Trong chương **Đường đi và mạng**, bài học này nghiên cứu hai cách chọn thành phần của đồ thị: chọn các cạnh không chung đầu mút để ghép cặp và chọn các đỉnh để phủ mọi cạnh. Bài toán ghép cặp tìm tập cạnh lớn nhất không đụng nhau; bài toán phủ đỉnh tìm tập đỉnh nhỏ nhất sao cho mọi cạnh có ít nhất một đầu mút được chọn. Hai bài toán có quan hệ cận dưới trong mọi đồ thị và có quan hệ bằng nhau đặc biệt trong đồ thị hai phía theo định lý König.

Bài học thuộc mô-đun `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Ghép cặp và phủ đỉnh là các mô hình cơ bản cho phân công công việc, ghép người với nhiệm vụ, phân bổ tài nguyên và xác định tập thành phần cần giám sát để bao quát mọi liên kết.

Sau bài học, người học có thể:

- Định nghĩa ghép cặp, ghép cặp cực đại, ghép cặp tối đại và ghép cặp hoàn hảo.
- Định nghĩa phủ đỉnh và số phủ đỉnh tối thiểu.
- Chứng minh kích thước ghép cặp không vượt kích thước phủ đỉnh.
- Phát biểu định lý Hall cho ghép cặp bão hòa một phía của đồ thị hai phía.
- Phát biểu và giải thích định lý König: ghép cặp cực đại và phủ đỉnh tối thiểu có cùng kích thước trong đồ thị hai phía.
- Dùng đường đi tăng cường để cải thiện ghép cặp.
- Tìm phủ đỉnh tối thiểu từ một ghép cặp cực đại trong đồ thị hai phía.
- Phân biệt các quan hệ cực tiểu–cực đại trong đồ thị hai phía và đồ thị tổng quát.
- Liên hệ ghép cặp, phủ đỉnh và phủ cạnh với bài toán phân công trong khoa học máy tính.

## 1. Đồ thị hai phía và bài toán ghép cặp

Một đồ thị đơn vô hướng `G=(V,E)` là **đồ thị hai phía** (*bipartite graph*) nếu tập đỉnh có thể chia thành hai tập rời nhau `L` và `R` sao cho mọi cạnh đều nối một đỉnh ở `L` với một đỉnh ở `R`:

\[
V=L\cup R,\qquad L\cap R=\varnothing,
\]

\[
E\subseteq\{\{u,v\}:u\in L,\ v\in R\}.
\]

Ví dụ, trong bài toán phân công, `L` có thể là tập nhân viên và `R` là tập công việc; cạnh `uv` biểu thị nhân viên `u` có thể đảm nhận công việc `v`.

Một **ghép cặp** (*matching*) là tập cạnh `M⊆E` sao cho không có hai cạnh nào trong `M` chung một đầu mút. Nói cách khác, mỗi đỉnh xuất hiện trong nhiều nhất một cạnh được chọn.

Với một ghép cặp `M`, các đỉnh nằm trên một cạnh thuộc `M` được gọi là các đỉnh **được ghép** (*matched*); các đỉnh còn lại là **chưa được ghép** (*unmatched*).

## 2. Các loại ghép cặp

### Ghép cặp cực đại

Một ghép cặp có **kích thước lớn nhất** (*maximum matching*) nếu không có ghép cặp nào khác trong đồ thị chứa nhiều cạnh hơn. Kích thước của một ghép cặp cực đại được ký hiệu:

\[
\nu(G)=\max\{|M|:M\text{ là ghép cặp của }G\}.
\]

### Ghép cặp tối đại

Một ghép cặp là **tối đại** (*maximal matching*) nếu không thể thêm bất kỳ cạnh nào vào nó mà vẫn giữ tính chất ghép cặp.

Hai khái niệm không giống nhau:

- **Cực đại về kích thước:** không có ghép cặp nào lớn hơn.
- **Tối đại theo phép bao hàm:** không thể thêm cạnh mới vào ghép cặp hiện tại.

Mọi ghép cặp cực đại đều tối đại, nhưng một ghép cặp tối đại có thể chưa cực đại.

### Ghép cặp hoàn hảo và bão hòa một phía

- **Ghép cặp hoàn hảo** (*perfect matching*) ghép mọi đỉnh của đồ thị. Vì mỗi cạnh ghép đúng hai đỉnh, đồ thị phải có số đỉnh chẵn.
- Một ghép cặp **bão hòa tập `L`** (*matching saturating `L`*) nếu mọi đỉnh của `L` đều được ghép; các đỉnh của `R` có thể còn dư.
- Nếu ghép cặp bão hòa cả `L` và `R`, nó là ghép cặp hoàn hảo.

Trong đồ thị hai phía, nếu `|L|=|R|`, một ghép cặp bão hòa `L` cũng là ghép cặp hoàn hảo vì khi đó mọi đỉnh phía `R` cũng phải được ghép.

Trong bài toán phân công, ghép cặp bão hòa tập nhân viên có nghĩa mỗi nhân viên được giao đúng một công việc, nhưng một số công việc có thể chưa được giao nếu số công việc nhiều hơn.

## 3. Ví dụ phân biệt tối đại và cực đại

Xét đồ thị đường đi có bốn đỉnh:

```mermaid
graph LR
    A((a)) --- B((b))
    B --- C((c))
    C --- D((d))
```

Tập cạnh `M₁={bc}` là một ghép cặp tối đại: hai cạnh `ab` và `cd` đều đụng vào `b` hoặc `c`, nên không thể thêm cạnh nào vào `M₁`.

Tuy nhiên, `M₁` không cực đại về kích thước vì:

\[
M_2=\{ab,cd\}
\]

là ghép cặp có hai cạnh. Do đó:

\[
|M_1|=1<2=|M_2|=\nu(P_4).
\]

Ví dụ này cho thấy việc không thể thêm cạnh vào một ghép cặp hiện tại chưa chứng minh nó có kích thước lớn nhất.

## 4. Phủ đỉnh

Một tập đỉnh `C⊆V` được gọi là **phủ đỉnh** (*vertex cover*) nếu mọi cạnh của đồ thị đều có ít nhất một đầu mút thuộc `C`:

\[
\forall\{u,v\}\in E,\quad u\in C\text{ hoặc }v\in C.
\]

Nói cách khác, sau khi chọn các đỉnh trong `C`, không còn cạnh nào có cả hai đầu mút đều nằm ngoài `C`.

Một phủ đỉnh có **kích thước nhỏ nhất** (*minimum vertex cover*) nếu không có phủ đỉnh nào chứa ít đỉnh hơn. Kích thước phủ đỉnh tối thiểu được ký hiệu:

\[
\tau(G)=\min\{|C|:C\text{ là phủ đỉnh của }G\}.
\]

Ví dụ, trong đồ thị `P₄` ở phần trước, tập `{b,c}` là phủ đỉnh vì cả ba cạnh `ab,bc,cd` đều chạm ít nhất một trong hai đỉnh `b,c`. Tập `{a,c}` cũng là phủ đỉnh. Không thể phủ ba cạnh bằng một đỉnh, nên `τ(P₄)=2`.

## 5. Cận cơ bản: ghép cặp không lớn hơn phủ đỉnh

Với mọi đồ thị hữu hạn `G`, ta luôn có:

\[
\boxed{\nu(G)\le\tau(G).}
\]

### Chứng minh

Lấy một ghép cặp bất kỳ `M` và một phủ đỉnh bất kỳ `C`.

Các cạnh trong `M` đôi một không chung đầu mút. Vì `C` phải chạm mọi cạnh, mỗi cạnh của `M` cần ít nhất một đầu mút được chọn vào `C`. Do các cạnh của `M` không chung đỉnh, một đỉnh trong `C` không thể đồng thời chạm hai cạnh khác nhau của `M`.

Vì vậy:

\[
|C|\ge|M|.
\]

Điều này đúng với mọi ghép cặp và mọi phủ đỉnh. Lấy ghép cặp lớn nhất và phủ đỉnh nhỏ nhất, ta được:

\[
\nu(G)\le\tau(G).
\]

Cận này đúng với cả đồ thị hai phía lẫn đồ thị tổng quát. Định lý König sẽ cho biết khi nào có thể đạt dấu bằng.

## 6. Đường đi tăng cường

Một **đường đi luân phiên** (*alternating path*) đối với ghép cặp `M` là đường đi mà các cạnh lần lượt không thuộc `M`, thuộc `M`, không thuộc `M`, thuộc `M`, ... hoặc bắt đầu bằng thứ tự ngược lại.

Một **đường đi tăng cường** (*augmenting path*) là đường đi luân phiên có hai đầu mút đều chưa được ghép. Khi đổi trạng thái các cạnh trên đường đi — đưa cạnh chưa thuộc `M` vào và loại cạnh đang thuộc `M` ra — ta thu được ghép cặp mới có nhiều hơn một cạnh.

Ví dụ, trên đường đi:

\[
u_1-v_1-u_2-v_2,
\]

giả sử cạnh `v₁u₂` thuộc `M`, còn `u₁v₁` và `u₂v₂` không thuộc `M`. Hai đầu `u₁` và `v₂` đều chưa được ghép. Sau khi đảo trạng thái cạnh trên đường đi, ta thêm hai cạnh và bỏ một cạnh, nên kích thước ghép cặp tăng 1.

```mermaid
flowchart LR
    A[u₁ chưa ghép] -->|không thuộc M| B[v₁]
    B -->|thuộc M| C[u₂]
    C -->|không thuộc M| D[v₂ chưa ghép]
```

### Bổ đề Berge

Một ghép cặp `M` là ghép cặp cực đại về kích thước khi và chỉ khi không tồn tại đường đi tăng cường đối với `M`.

- Nếu có đường đi tăng cường, đảo trạng thái cạnh trên đường đi sẽ làm kích thước ghép cặp tăng, nên `M` chưa cực đại.
- Ngược lại, nếu tồn tại một ghép cặp lớn hơn `M`, xét hiệu đối xứng của hai tập cạnh. Các thành phần của đồ thị con tạo bởi hiệu đối xứng là những đường đi hoặc chu trình luân phiên. Vì ghép cặp mới có nhiều cạnh hơn, phải có ít nhất một thành phần là đường đi luân phiên có nhiều cạnh mới hơn cạnh cũ; hai đầu mút của thành phần đó chưa được ghép trong `M`. Đó là đường đi tăng cường.

Bổ đề Berge tạo cơ sở cho các thuật toán tìm ghép cặp cực đại: liên tục tìm đường đi tăng cường và đảo trạng thái cho đến khi không còn đường nào.

## 7. Định lý Hall: khi nào ghép được toàn bộ một phía?

Cho đồ thị hai phía `G=(L∪R,E)`. Với tập con `S⊆L`, ký hiệu `N(S)` là tập các đỉnh ở phía `R` kề với ít nhất một đỉnh trong `S`:

\[
N(S)=\{v\in R:\exists u\in S,\ \{u,v\}\in E\}.
\]

**Định lý Hall** phát biểu rằng tồn tại một ghép cặp bão hòa toàn bộ `L` khi và chỉ khi:

\[
\boxed{|N(S)|\ge|S|\quad
\text{với mọi }S\subseteq L.}
\]

Điều kiện này nói rằng bất kỳ nhóm `S` gồm các đỉnh bên trái nào cũng phải có ít nhất từng ấy lựa chọn ở phía phải. Nếu một nhóm 4 nhân viên chỉ có thể làm 3 công việc khác nhau, không thể giao mỗi người một công việc riêng.

### Vì sao điều kiện là cần?

Giả sử có ghép cặp bão hòa `L`. Mỗi đỉnh trong `S` được ghép với một đỉnh khác nhau trong `N(S)`, vì các cạnh ghép cặp không chung đầu mút. Do đó:

\[
|N(S)|\ge|S|.
\]

Điều này đúng với mọi `S⊆L`.

### Ví dụ không thỏa điều kiện Hall

Cho `L={a,b,c}` và `R={1,2}` với các cạnh:

\[
E=\{a1,b1,c1,c2\}.
\]

Với `S={a,b}` ta có:

\[
N(S)=\{1\},\qquad |N(S)|=1<2=|S|.
\]

Vì vậy không thể ghép cặp bão hòa toàn bộ `L`. Hai đỉnh `a,b` cùng chỉ có một lựa chọn `1`, nên ít nhất một đỉnh phải không được ghép.

### Vì sao điều kiện Hall cũng là đủ?

Chiều đủ có thể chứng minh bằng quy nạp theo số đỉnh trong `L`. Giả sử điều kiện Hall đúng với mọi tập con của `L`.

- Nếu tồn tại tập con khác rỗng `S` và khác `L` sao cho `|N(S)|=|S|`, trước hết áp dụng quy nạp cho đồ thị con trên `S∪N(S)` để ghép bão hòa `S`. Sau đó xét đồ thị còn lại trên `L\S` và `R\N(S)`. Với mọi `T⊆L\S`, điều kiện Hall cho `S∪T` cho:

  \[
  |N(T)\setminus N(S)|
  =|N(S\cup T)|-|N(S)|
  \ge |S|+|T|-|S|=|T|.
  \]

  Vì vậy đồ thị còn lại vẫn thỏa điều kiện Hall; quy nạp ghép bão hòa `L\S`. Ghép hai phần lại ta được ghép bão hòa toàn bộ `L`.
- Nếu không có tập con khác rỗng và khác `L` đạt dấu bằng, thì mọi tập con khác rỗng thực sự `S⊂L` đều có `|N(S)|≥|S|+1`. Chọn một đỉnh `u∈L` và một láng giềng `v∈R` (láng giềng tồn tại theo điều kiện Hall). Ghép `u` với `v`, rồi xóa hai đỉnh này. Việc xóa `v` làm mất nhiều nhất một láng giềng của mỗi tập `T⊆L\{u}`; do trước đó `|N(T)|≥|T|+1`, đồ thị còn lại vẫn thỏa điều kiện Hall. Theo quy nạp, phần còn lại có ghép bão hòa `L\{u}`; thêm cạnh `uv` cho ta ghép bão hòa `L`.

Các trường hợp cơ sở có `|L|=0` hoặc `|L|=1` được kiểm tra trực tiếp. Như vậy điều kiện Hall là đủ.

### Ý nghĩa trong phân công

Nếu `L` là nhân viên, `R` là công việc và cạnh biểu thị khả năng đảm nhận, định lý Hall cho điều kiện chính xác để mọi nhân viên đều có thể nhận một công việc riêng biệt. Không đủ chỉ kiểm tra mỗi nhân viên có ít nhất một công việc phù hợp; phải kiểm tra mọi nhóm nhân viên.

## 8. Định lý König: quan hệ cực tiểu–cực đại

**Định lý König** phát biểu:

> Trong mọi đồ thị hai phía hữu hạn, kích thước ghép cặp cực đại bằng kích thước phủ đỉnh tối thiểu.

Viết bằng ký hiệu:

\[
\boxed{\nu(G)=\tau(G)\quad
\text{nếu }G\text{ là đồ thị hai phía}.}
\]

Ta đã biết `ν(G)≤τ(G)` với mọi đồ thị. Định lý König khẳng định rằng trong đồ thị hai phía, luôn tồn tại một phủ đỉnh có đúng `ν(G)` đỉnh. Vì vậy hai bài toán tối ưu tưởng như khác nhau có cùng giá trị tối ưu.

Đây là một quan hệ **min–max**: giá trị lớn nhất của một ghép cặp bằng giá trị nhỏ nhất của một phủ đỉnh.

## 9. Chứng minh định lý König bằng đường đi luân phiên

Cho `G=(L∪R,E)` là đồ thị hai phía và `M` là một ghép cặp cực đại. Ta sẽ xây dựng một phủ đỉnh có kích thước đúng bằng `|M|`.

### Bước 1: Tìm các đỉnh có thể đi tới bằng đường luân phiên

Bắt đầu từ tất cả đỉnh chưa được ghép ở phía `L`. Đi theo:

- Cạnh **không thuộc `M`** khi đi từ `L` sang `R`.
- Cạnh **thuộc `M`** khi đi từ `R` sang `L`.

Gọi `Z_L` và `Z_R` lần lượt là các đỉnh ở phía `L` và `R` có thể đến được theo cách này.

Vì `M` cực đại, không thể có đường đi tăng cường kết thúc ở một đỉnh chưa ghép thuộc `R`. Do đó mọi đỉnh trong `Z_R` đều được ghép.

### Bước 2: Xây dựng phủ đỉnh

Đặt:

\[
\boxed{C=(L\setminus Z_L)\cup Z_R.}
\]

Ta chọn:

- Những đỉnh bên trái không thể đi tới (`L\Z_L`).
- Những đỉnh bên phải có thể đi tới (`Z_R`).

### Bước 3: Chứng minh `C` phủ mọi cạnh

Xét cạnh bất kỳ `uv` với `u∈L`, `v∈R`.

- Nếu `u∉Z_L`, thì `u∈C`, nên cạnh đã được phủ.
- Nếu `u∈Z_L` và cạnh `uv` không thuộc `M`, quy tắc đi luân phiên cho phép đi từ `u` sang `v`; do đó `v∈Z_R⊆C`.
- Nếu `u∈Z_L` và cạnh `uv` thuộc `M`, thì `u` không thể là đỉnh bắt đầu chưa ghép. Nó được đi tới qua chính cạnh ghép với đỉnh ghép của nó ở `R`, nên `v∈Z_R⊆C`.

Trong mọi trường hợp, ít nhất một đầu mút của cạnh thuộc `C`. Vậy `C` là phủ đỉnh.

### Bước 4: Chứng minh kích thước phủ bằng kích thước ghép

Mọi đỉnh chưa ghép ở `L` đều là điểm bắt đầu nên thuộc `Z_L`. Vì vậy các đỉnh trong `L\Z_L` đều được ghép.

Mỗi đỉnh thuộc `Z_R` cũng được ghép; đỉnh ghép với nó ở phía `L` nằm trong `Z_L`. Ngược lại, mỗi đỉnh được ghép thuộc `Z_L` có đỉnh ghép tương ứng thuộc `Z_R`. Do các cạnh của `M` không chung đầu mút, ta có sự tương ứng một-một:

- Các cạnh ghép có đầu mút bên trái nằm ngoài `Z_L` tương ứng với các đỉnh `L\Z_L`.
- Các cạnh ghép có đầu mút bên phải nằm trong `Z_R` tương ứng với các đỉnh `Z_R`.

Vì thế:

\[
|M|=|L\setminus Z_L|+|Z_R|=|C|.
\]

Mặt khác, với mọi ghép cặp và phủ đỉnh ta đã có `ν(G)≤τ(G)`. Ta vừa xây dựng một phủ đỉnh `C` có `|C|=|M|=ν(G)`, nên:

\[
\nu(G)\le\tau(G)\le|C|=\nu(G).
\]

Suy ra:

\[
\boxed{\nu(G)=\tau(G).}
\]

Định lý König được chứng minh.

## 10. Ví dụ áp dụng định lý König

Xét đồ thị hai phía:

\[
L=\{a,b,c\},\qquad R=\{1,2\},
\]

với các cạnh:

\[
E=\{a1,b1,b2,c2\}.
\]

```mermaid
graph LR
    subgraph L[Phía L]
      A((a))
      B((b))
      C((c))
    end
    subgraph R[Phía R]
      X((1))
      Y((2))
    end
    A --- X
    B --- X
    B --- Y
    C --- Y
```

Một ghép cặp có kích thước 2 là:

\[
M=\{a1,c2\}.
\]

Không thể có ghép cặp lớn hơn vì phía `R` chỉ có 2 đỉnh. Do đó:

\[
\nu(G)=2.
\]

Tập đỉnh `C={1,2}` là phủ đỉnh: mọi cạnh đều có một đầu mút thuộc `C`. Vì `ν(G)≤τ(G)` và phủ này có 2 đỉnh, ta có:

\[
2=\nu(G)\le\tau(G)\le2.
\]

Vậy:

\[
\boxed{\tau(G)=\nu(G)=2.}
\]

Ví dụ này cho thấy một lời giải ghép cặp cực đại đồng thời cung cấp cận dưới cho phủ đỉnh, còn một phủ đỉnh có cùng kích thước xác nhận tính tối ưu của cả hai.

## 11. Tìm phủ đỉnh tối thiểu từ ghép cặp cực đại

Chứng minh König cũng cho một phương pháp xây dựng phủ đỉnh tối thiểu trong đồ thị hai phía:

1. Tìm một ghép cặp cực đại `M`.
2. Đánh dấu mọi đỉnh chưa ghép ở phía `L` là các điểm bắt đầu.
3. Tìm tất cả đỉnh đến được theo đường luân phiên: cạnh không ghép từ `L` sang `R`, cạnh ghép từ `R` sang `L`.
4. Thu được `Z_L` và `Z_R`.
5. Trả về:

\[
C=(L\setminus Z_L)\cup Z_R.
\]

Tập `C` là phủ đỉnh tối thiểu và có kích thước bằng ghép cặp cực đại.

Nếu ghép cặp đã bão hòa toàn bộ `L`, không có đỉnh bắt đầu chưa ghép ở `L`; khi đó `Z_L=Z_R=∅` và công thức trả về `C=L`, là một phủ đỉnh. Trong trường hợp này `|L|=|M|`, nên theo König phủ này cũng tối thiểu.

## 12. Thuật toán tìm ghép cặp cực đại

### Tìm đường đi tăng cường

Với đồ thị hai phía, có thể bắt đầu từ một ghép cặp rỗng và lần lượt tìm đường đi tăng cường. Mỗi lần tìm được đường đi, đảo trạng thái cạnh trên đường đi để tăng kích thước ghép cặp lên 1. Khi không còn đường tăng cường, bổ đề Berge bảo đảm ghép cặp hiện tại là cực đại về kích thước.

Một cách cài đặt cơ bản dùng DFS để thử tìm đường tăng cường từ từng đỉnh bên trái. Với biểu diễn danh sách kề, cách cài đặt này thường có cận thời gian `O(|V||E|)` trong trường hợp tổng quát của thuật toán DFS ghép cặp đơn giản.

### Hopcroft–Karp

Thuật toán **Hopcroft–Karp** tìm nhiều đường đi tăng cường ngắn nhất trong cùng một pha, nhờ đó cải thiện hiệu năng trên đồ thị hai phía:

\[
O(|E|\sqrt{|V|})
\]

cho thời gian chạy. Đây là thuật toán tiêu chuẩn cho ghép cặp cực đại trong đồ thị hai phía lớn.

Sau khi có ghép cặp cực đại, ta có thể dùng phép duyệt luân phiên ở phần trước để trích phủ đỉnh tối thiểu. Vì vậy trong đồ thị hai phía, một lần giải bài toán ghép cặp còn cung cấp lời giải cho bài toán phủ đỉnh.

## 13. Phủ độc lập và quan hệ `α(G)+τ(G)=|V|`

Một tập đỉnh `I⊆V` là **tập độc lập** (*independent set*) nếu không có cạnh nào nối hai đỉnh thuộc `I`.

Tập `C` là phủ đỉnh khi và chỉ khi phần bù `V\C` là tập độc lập:

\[
C\text{ là phủ đỉnh}
\quad\Longleftrightarrow\quad
V\setminus C\text{ là tập độc lập}.
\]

Gọi `α(G)` là kích thước tập độc lập lớn nhất. Vì lấy phần bù biến phủ đỉnh thành tập độc lập và ngược lại, ta có:

\[
\boxed{\alpha(G)+\tau(G)=|V|.}
\]

Đẳng thức này đúng với mọi đồ thị hữu hạn, không chỉ đồ thị hai phía.

Trong đồ thị hai phía, kết hợp với định lý König:

\[
\boxed{\alpha(G)+\nu(G)=|V|.}
\]

Do đó, nếu đã biết kích thước ghép cặp cực đại, ta cũng suy ra kích thước tập độc lập lớn nhất của đồ thị hai phía.

## 14. Phủ cạnh và quan hệ với ghép cặp

Một **phủ cạnh** (*edge cover*) là tập cạnh `F⊆E` sao cho mọi đỉnh đều là đầu mút của ít nhất một cạnh trong `F`. Khác với phủ đỉnh, phủ cạnh chọn cạnh để bao phủ tất cả đỉnh.

Số cạnh nhỏ nhất trong một phủ cạnh được ký hiệu `ρ(G)`. Nếu đồ thị có đỉnh cô lập thì không tồn tại phủ cạnh, vì không cạnh nào có thể phủ đỉnh cô lập đó.

Với đồ thị hữu hạn không có đỉnh cô lập, có quan hệ:

\[
\boxed{\rho(G)=|V|-\nu(G).}
\]

### Giải thích công thức

Lấy ghép cặp cực đại `M` có `ν(G)` cạnh. Nó phủ `2ν(G)` đỉnh. Mỗi đỉnh chưa được ghép có ít nhất một cạnh kề vì đồ thị không có đỉnh cô lập. Chọn một cạnh kề cho từng đỉnh chưa ghép. Không thể có cạnh nối hai đỉnh cùng chưa được ghép, vì khi đó ta có thể thêm cạnh ấy vào `M` và tăng kích thước ghép cặp. Do đó các cạnh bổ sung là phân biệt và cùng với `M` tạo thành phủ cạnh có:

\[
\nu(G)+(|V|-2\nu(G))=|V|-\nu(G)
\]

cạnh.

Ngược lại, xét một phủ cạnh tối thiểu. Trong đồ thị con gồm các cạnh của phủ, không thể có chu trình hoặc một đường đi có từ ba cạnh trở lên, vì có thể bỏ một cạnh ở giữa mà mọi đỉnh vẫn được phủ. Do đó mỗi thành phần của phủ tối thiểu là một ngôi sao (kể cả một cạnh đơn). Chọn một cạnh trong mỗi thành phần tạo thành một ghép cặp. Nếu phủ có `k` cạnh trên `n` đỉnh thì số thành phần là `n−k`; vì vậy `ν(G)≥n−k`, suy ra `k≥n−ν(G)`. Kết hợp hai chiều, ta có công thức.

## 15. Vì sao đẳng thức König đặc biệt với đồ thị hai phía?

Trong mọi đồ thị:

\[
\nu(G)\le\tau(G).
\]

Nhưng dấu bằng không đúng với mọi đồ thị tổng quát.

### Ví dụ: tam giác `K₃`

Trong tam giác, một ghép cặp chỉ có thể chứa một cạnh vì bất kỳ hai cạnh nào cũng chung một đỉnh. Do đó:

\[
\nu(K_3)=1.
\]

Để phủ cả ba cạnh, cần chọn ít nhất hai đỉnh. Vì vậy:

\[
\tau(K_3)=2.
\]

Suy ra:

\[
\nu(K_3)<\tau(K_3).
\]

Tam giác không phải đồ thị hai phía, nên không mâu thuẫn với định lý König.

### Phân biệt điều kiện áp dụng

- Định lý `ν(G)≤τ(G)` áp dụng cho mọi đồ thị hữu hạn.
- Định lý König `ν(G)=τ(G)` áp dụng cho đồ thị hai phía.
- Không được dùng định lý König cho đồ thị tổng quát nếu chưa xác nhận đồ thị là hai phía.

## 16. Định lý Hall và König giải quyết hai câu hỏi khác nhau

Hai định lý thường được dùng cùng nhau nhưng trả lời hai câu hỏi riêng:

| Định lý | Câu hỏi | Kết luận |
|---|---|---|
| Hall | Có ghép được mọi đỉnh phía `L` không? | Có ghép cặp bão hòa `L` khi và chỉ khi `|N(S)|≥|S|` với mọi `S⊆L` |
| König | Kích thước ghép cặp lớn nhất liên hệ thế nào với phủ đỉnh nhỏ nhất? | `ν(G)=τ(G)` trong đồ thị hai phía |

Hall là điều kiện tồn tại ghép cặp bão hòa một phía. König là quan hệ min–max giữa hai bài toán tối ưu. Một đồ thị có thể không có ghép cặp bão hòa `L` nhưng vẫn thỏa định lý König như mọi đồ thị hai phía.

Ví dụ đồ thị có `L={a,b,c}`, `R={1,2}` ở phần Hall không thể ghép bão hòa `L`, nhưng ghép cặp cực đại có kích thước 2 và phủ đỉnh tối thiểu cũng có kích thước 2.

## 17. Ứng dụng trong bài toán phân công

Giả sử có tập nhân viên `L` và tập công việc `R`. Một cạnh nối nhân viên với công việc nếu nhân viên có đủ kỹ năng để thực hiện công việc đó.

- Ghép cặp là một tập phân công mà mỗi nhân viên và mỗi công việc xuất hiện nhiều nhất một lần.
- Ghép cặp cực đại tìm số cặp phân công lớn nhất.
- Ghép cặp bão hòa `L` tìm cách giao một công việc riêng cho mọi nhân viên.
- Phủ đỉnh tối thiểu tìm số lượng nhân viên và công việc nhỏ nhất sao cho mỗi cặp khả thi (mỗi cạnh) có ít nhất một đầu mút thuộc tập đã chọn.

Nếu ghép cặp cực đại có kích thước `k`, định lý König bảo đảm có thể chọn đúng `k` đỉnh để phủ tất cả các cạnh trong đồ thị hai phía. Tập phủ này có thể gồm nhân viên, công việc hoặc kết hợp cả hai.

Trong vận hành, phủ đỉnh tối thiểu có thể diễn giải là tập đầu mối nhỏ nhất cần theo dõi để mỗi quan hệ khả thi đều chạm ít nhất một đầu mối được chọn. Ý nghĩa nghiệp vụ cụ thể phụ thuộc vào việc đỉnh và cạnh mô hình hóa điều gì.

## 18. Phủ đỉnh và bài toán tối ưu hóa

Phủ đỉnh tối thiểu có thể viết dưới dạng bài toán nguyên nhị phân. Với mỗi đỉnh `v`, đặt biến:

\[
x_v=\begin{cases}
1,&v\text{ được chọn vào phủ},\\
0,&v\text{ không được chọn}.
\end{cases}
\]

Ta cần tối thiểu hóa:

\[
\min\sum_{v\in V}x_v
\]

với các ràng buộc cho từng cạnh `{u,v}`:

\[
x_u+x_v\ge1,\qquad x_w\in\{0,1\}\text{ với mọi }w\in V.
\]

Mỗi ràng buộc bảo đảm cạnh tương ứng được phủ. Với đồ thị hai phía, định lý König bảo đảm giá trị tối ưu của phủ đỉnh bằng kích thước ghép cặp cực đại. Trong tối ưu tuyến tính, điều này gắn với tính nguyên của các bài toán ghép cặp và phủ đỉnh trên đồ thị hai phía.

Đối với đồ thị tổng quát, bài toán phủ đỉnh tối thiểu khó hơn về mặt tính toán; bài toán quyết định có phủ đỉnh kích thước không quá `k` là NP-đầy đủ. Vì vậy cấu trúc hai phía có giá trị thực tiễn lớn: nó cho phép giải chính xác hiệu quả bằng các thuật toán ghép cặp.

## 19. Những lỗi thường gặp

| Lỗi | Vì sao sai hoặc chưa đủ? | Cách khắc phục |
|---|---|---|
| Nhầm ghép cặp tối đại với cực đại | Không thể thêm cạnh chưa chắc đã có kích thước lớn nhất | Tìm đường tăng cường hoặc so sánh với cận trên |
| Cho phép hai cạnh ghép cặp chung đỉnh | Vi phạm định nghĩa ghép cặp | Kiểm tra mỗi đỉnh xuất hiện nhiều nhất một lần |
| Nhầm phủ đỉnh với phủ cạnh | Phủ đỉnh chọn đỉnh; phủ cạnh chọn cạnh | Xác định rõ đối tượng được chọn và đối tượng cần bao phủ |
| Nghĩ `ν(G)=τ(G)` đúng cho mọi đồ thị | Tam giác có `ν=1`, `τ=2` | Chỉ dùng định lý König khi đồ thị hai phía |
| Chỉ kiểm tra mỗi đỉnh bên trái có láng giềng | Điều kiện Hall phải đúng với mọi tập con `S` | Kiểm tra các nhóm con và kích thước `N(S)` |
| Dùng Hall để kết luận về phủ đỉnh tối thiểu | Hall xét ghép cặp bão hòa một phía | Dùng König cho quan hệ ghép cặp cực đại/phủ đỉnh tối thiểu |
| Xây phủ từ đường luân phiên sai chiều | Có thể bỏ sót cạnh không được phủ | Đi từ `L` sang `R` qua cạnh không ghép và từ `R` về `L` qua cạnh ghép |
| Áp dụng công thức phủ cạnh khi có đỉnh cô lập | Không tồn tại phủ cạnh bao phủ đỉnh cô lập | Kiểm tra đồ thị không có đỉnh cô lập trước |

## 20. Quy trình giải bài toán ghép cặp và phủ

Khi gặp bài toán phân công hoặc bao phủ trên đồ thị, hãy làm theo:

1. **Xác định đồ thị:** xác định tập đỉnh, tập cạnh và ý nghĩa của mỗi phía.
2. **Kiểm tra hai phía:** xác nhận mọi cạnh nối `L` với `R` nếu muốn dùng Hall hoặc König.
3. **Xác định mục tiêu ghép cặp:** cần số cặp lớn nhất, ghép mọi đỉnh một phía hay ghép hoàn hảo?
4. **Tìm ghép cặp:** dùng đường đi tăng cường; với đồ thị hai phía lớn có thể dùng Hopcroft–Karp.
5. **Kiểm tra cực đại:** xác nhận không còn đường đi tăng cường.
6. **Tìm phủ đỉnh:** dùng định lý König và tập đỉnh đạt được qua các đường luân phiên.
7. **Kiểm tra cận:** xác nhận phủ đỉnh chạm mọi cạnh và có kích thước bằng ghép cặp cực đại.
8. **Xem các quan hệ liên quan:** dùng Hall nếu cần kiểm tra ghép bão hòa một phía; dùng `α(G)+τ(G)=|V|` nếu cần tập độc lập; dùng `ρ(G)=|V|−ν(G)` nếu cần phủ cạnh và đồ thị không có đỉnh cô lập.
9. **Diễn giải:** chuyển kết quả toán học thành số lượng phân công, đầu mối hoặc tài nguyên cần thiết.

Trước khi kết luận, hãy tự hỏi:

- Đồ thị có thật sự là hai phía không?
- Ghép cặp hiện tại là tối đại hay đã cực đại về kích thước?
- Có đường đi tăng cường nào không?
- Tập đỉnh chọn ra có chạm mọi cạnh không?
- Định lý Hall đang được kiểm tra trên mọi tập con của phía cần bão hòa chưa?
- Quan hệ min–max đang dùng có đúng giả thiết của nó không?

## 21. Ghi nhớ

- Ghép cặp là tập cạnh đôi một không chung đầu mút; `ν(G)` là kích thước ghép cặp lớn nhất.
- Ghép cặp tối đại không thể thêm cạnh; ghép cặp cực đại có kích thước lớn nhất.
- Phủ đỉnh là tập đỉnh chạm mọi cạnh; `τ(G)` là kích thước phủ đỉnh nhỏ nhất.
- Với mọi đồ thị, `ν(G)≤τ(G)` vì mỗi cạnh của một ghép cặp cần một đỉnh phủ riêng.
- Đường đi tăng cường làm tăng kích thước ghép cặp; ghép cặp cực đại khi và chỉ khi không có đường đi tăng cường.
- Định lý Hall: ghép cặp bão hòa `L` tồn tại khi và chỉ khi `|N(S)|≥|S|` với mọi `S⊆L`.
- Định lý König: trong đồ thị hai phía, `ν(G)=τ(G)`.
- Từ ghép cặp cực đại có thể xây phủ đỉnh tối thiểu bằng `C=(L\Z_L)∪Z_R`.
- Với mọi đồ thị, `α(G)+τ(G)=|V|`; với đồ thị hai phía, kết hợp König cho `α(G)+ν(G)=|V|`.
- Nếu không có đỉnh cô lập, số phủ cạnh tối thiểu thỏa `ρ(G)=|V|−ν(G)`.
- Không áp dụng đẳng thức König cho đồ thị tổng quát; ví dụ `K₃` có `ν=1` và `τ=2`.
